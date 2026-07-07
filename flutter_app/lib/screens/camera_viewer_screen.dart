import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/camera.dart';
import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/live_video_view.dart';

/// Full-screen camera viewer: live WebRTC/HLS video, AI detection overlay,
/// and a clean control bar.
class CameraViewerScreen extends StatefulWidget {
  final CameraModel camera;
  const CameraViewerScreen({super.key, required this.camera});
  @override
  State<CameraViewerScreen> createState() => _CameraViewerScreenState();
}

class _CameraViewerScreenState extends State<CameraViewerScreen> {
  bool _aiOverlay = true;
  bool _muted = true;
  bool _recording = false;
  double _zoom = 1.0;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.bg,
      appBar: AppBar(
        backgroundColor: AppTheme.surface,
        elevation: 0,
        scrolledUnderElevation: 0,
        leading: const BackButton(),
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(widget.camera.name,
                style: const TextStyle(
                    color: AppTheme.textPrimary,
                    fontSize: 16,
                    fontWeight: FontWeight.w700)),
            if (widget.camera.location.isNotEmpty)
              Text(widget.camera.location,
                  style: const TextStyle(
                      color: AppTheme.textMuted, fontSize: 11)),
          ],
        ),
        actions: [
          IconButton(
            icon: Icon(
              _aiOverlay ? Icons.auto_awesome : Icons.auto_awesome_outlined,
              color: _aiOverlay ? AppTheme.accent : AppTheme.textMuted,
            ),
            tooltip: 'Toggle AI overlay',
            onPressed: () => setState(() => _aiOverlay = !_aiOverlay),
          ),
        ],
        bottom: const PreferredSize(
          preferredSize: Size.fromHeight(1),
          child: Divider(height: 1, thickness: 1, color: AppTheme.border),
        ),
      ),
      body: Column(
        children: [
          // ---- Video + mode row ----
          Flexible(
            flex: 5,
            child: ClipRect(
              child: Transform.scale(
                scale: _zoom,
                child: LiveVideoView(
                  key: ValueKey('${widget.camera.id}_${_muted}_$_aiOverlay'),
                  camera: widget.camera,
                  aiOverlay: _aiOverlay,
                  muted: _muted,
                  showControls: true,
                ),
              ),
            ),
          ),
          _modeBar(),

          // ---- Detections panel ----
          Expanded(flex: 3, child: _overlayPanel()),

          // ---- Controls ----
          _controlBar(),
        ],
      ),
    );
  }

  Widget _modeBar() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md, vertical: 8),
      decoration: const BoxDecoration(
        color: AppTheme.surface,
        border: Border(
          top: BorderSide(color: AppTheme.border),
          bottom: BorderSide(color: AppTheme.border),
        ),
      ),
      child: Row(
        children: [
          Text('Raw vs AI mode',
              style: const TextStyle(
                  color: AppTheme.textMuted,
                  fontSize: 12,
                  fontWeight: FontWeight.w500)),
          const Spacer(),
          ToggleButtons(
            isSelected: [!_aiOverlay, _aiOverlay],
            onPressed: (i) => setState(() => _aiOverlay = i == 1),
            borderRadius: BorderRadius.circular(AppRadius.sm),
            selectedColor: AppTheme.accent,
            selectedBorderColor: AppTheme.accent,
            borderColor: AppTheme.border,
            color: AppTheme.textMuted,
            fillColor: AppTheme.tint(AppTheme.accent, 0.08),
            constraints:
                const BoxConstraints(minHeight: 32, minWidth: 56),
            children: const [
              Text('Raw', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
              Text('AI', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
            ],
          ),
        ],
      ),
    );
  }

  Widget _overlayPanel() {
    return Consumer<AppState>(
      builder: (context, state, _) {
        final dets = state.detectionsFor(widget.camera.id);
        if (!_aiOverlay) {
          return const Center(
            child: Text('Raw camera stream — AI overlay disabled',
                style: TextStyle(color: AppTheme.textMuted, fontSize: 13)),
          );
        }
        if (dets.isEmpty) {
          return const Center(
            child: Text('No active detections',
                style: TextStyle(color: AppTheme.textMuted, fontSize: 13)),
          );
        }
        return ListView.separated(
          padding: const EdgeInsets.all(AppSpacing.md),
          itemCount: dets.length,
          separatorBuilder: (_, __) =>
              const Divider(height: 1, color: AppTheme.border),
          itemBuilder: (_, i) {
            final d = dets[i];
            return Padding(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Row(
                children: [
                  Icon(
                    d.isPerson ? Icons.directions_walk : Icons.directions_car,
                    color: d.isPerson ? AppTheme.warning : AppTheme.accent,
                    size: 18,
                  ),
                  const SizedBox(width: 10),
                  Text(d.label,
                      style: const TextStyle(
                          fontWeight: FontWeight.w600,
                          color: AppTheme.textPrimary)),
                  const Spacer(),
                  Text(
                    '${(d.confidence * 100).toStringAsFixed(0)}%',
                    style: const TextStyle(
                        color: AppTheme.textMuted, fontSize: 12),
                  ),
                ],
              ),
            );
          },
        );
      },
    );
  }

  Widget _controlBar() {
    final state = context.read<AppState>();
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
      decoration: const BoxDecoration(
        color: AppTheme.surface,
        border: Border(top: BorderSide(color: AppTheme.border)),
      ),
      child: SafeArea(
        top: false,
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceAround,
          children: [
            _ctrl(
              _muted ? Icons.volume_off : Icons.volume_up,
              _muted ? 'Unmute' : 'Mute',
              () => setState(() => _muted = !_muted),
            ),
            _ctrl(Icons.photo_library_outlined, 'Snapshots', () {
              Navigator.of(context).push(MaterialPageRoute(
                  builder: (_) =>
                      _SnapshotsForCamera(cameraId: widget.camera.id)));
            }),
            _ctrl(
              _recording ? Icons.stop_circle_outlined : Icons.fiber_manual_record,
              _recording ? 'Stop' : 'Record',
              () async {
                if (!state.auth.canAcknowledge) return;
                final ok = await state.api.startRecording(widget.camera.id);
                if (!context.mounted) return;
                setState(() => _recording = ok);
                ScaffoldMessenger.of(context).showSnackBar(SnackBar(
                    content:
                        Text(ok ? 'Recording started' : 'Record failed')));
                if (ok) {
                  Future.delayed(const Duration(seconds: 20), () {
                    if (mounted) setState(() => _recording = false);
                  });
                }
              },
              color: _recording ? AppTheme.danger : null,
            ),
            _ctrl(Icons.zoom_in_rounded, 'Zoom ×${_zoom.toStringAsFixed(1)}',
                () => setState(() => _zoom = _zoom >= 3 ? 1 : _zoom + 0.5)),
            _ctrl(Icons.fullscreen_rounded, 'Full', _openFullscreen),
          ],
        ),
      ),
    );
  }

  Widget _ctrl(IconData icon, String label, VoidCallback onTap,
      {Color? color}) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(AppRadius.md),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon,
                color: color ?? AppTheme.textSecondary, size: 22),
            const SizedBox(height: 3),
            Text(
              label,
              style: TextStyle(
                  fontSize: 10,
                  color: color ?? AppTheme.textMuted,
                  fontWeight: FontWeight.w600),
            ),
          ],
        ),
      ),
    );
  }

  void _openFullscreen() {
    Navigator.of(context).push(MaterialPageRoute(
      builder: (_) => Scaffold(
        backgroundColor: Colors.black,
        body: Stack(
          children: [
            Center(
              child: LiveVideoView(
                camera: widget.camera,
                aiOverlay: _aiOverlay,
                muted: _muted,
                showControls: true,
              ),
            ),
            Positioned(
              top: 48,
              right: 16,
              child: IconButton(
                icon: const Icon(Icons.close, color: Colors.white),
                onPressed: () => Navigator.of(context).pop(),
              ),
            ),
          ],
        ),
      ),
    ));
  }
}

/// Snapshot gallery for a single camera.
class _SnapshotsForCamera extends StatelessWidget {
  final int cameraId;
  const _SnapshotsForCamera({required this.cameraId});

  @override
  Widget build(BuildContext context) {
    final state = context.read<AppState>();
    return Scaffold(
      backgroundColor: AppTheme.bg,
      appBar: AppBar(
        backgroundColor: AppTheme.surface,
        title: Text('Snapshots · Cam $cameraId'),
        bottom: const PreferredSize(
          preferredSize: Size.fromHeight(1),
          child: Divider(height: 1, color: AppTheme.border),
        ),
      ),
      body: FutureBuilder(
        future: state.api.getSnapshots(limit: 100),
        builder: (context, snap) {
          if (!snap.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final items = (snap.data as List)
              .where((s) =>
                  (s['camera_id'] as num?)?.toInt() == cameraId)
              .toList();
          if (items.isEmpty) {
            return const Center(
              child: Text('No snapshots yet',
                  style: TextStyle(color: AppTheme.textMuted)),
            );
          }
          return GridView.count(
            crossAxisCount: 2,
            padding: const EdgeInsets.all(AppSpacing.md),
            mainAxisSpacing: AppSpacing.md,
            crossAxisSpacing: AppSpacing.md,
            children: items.map((s) {
              final id = (s['id'] as num).toInt();
              return ClipRRect(
                borderRadius:
                    BorderRadius.circular(AppRadius.md),
                child: Image.network(
                  state.api.snapshotUrl(id),
                  headers: state.auth.authHeader(),
                  fit: BoxFit.cover,
                  errorBuilder: (_, __, ___) => Container(
                    color: AppTheme.surfaceHi,
                    child: const Icon(Icons.broken_image,
                        color: AppTheme.textMuted),
                  ),
                ),
              );
            }).toList(),
          );
        },
      ),
    );
  }
}
