import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:video_player/video_player.dart';

import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/ui/ui.dart';

/// Recordings browser + playback. Lists clips from /recordings and plays the
/// selected mp4 via the backend's /recordings/{id}/clip endpoint.
class RecordingsScreen extends StatefulWidget {
  const RecordingsScreen({super.key});
  @override
  State<RecordingsScreen> createState() => _RecordingsScreenState();
}

class _RecordingsScreenState extends State<RecordingsScreen> {
  late Future<List<Map<String, dynamic>>> _future;

  @override
  void initState() {
    super.initState();
    _future = context.read<AppState>().api.getRecordings();
  }

  void _reload() {
    setState(() => _future = context.read<AppState>().api.getRecordings());
  }

  @override
  Widget build(BuildContext context) {
    final state = context.read<AppState>();
    return AppScaffold(
      title: 'Recordings',
      subtitle: 'Saved clips & event captures',
      actions: [
        IconButton(onPressed: _reload, icon: const Icon(Icons.refresh), tooltip: 'Refresh'),
      ],
      body: FutureBuilder<List<Map<String, dynamic>>>(
        future: _future,
        builder: (context, snap) {
          if (snap.connectionState == ConnectionState.waiting) {
            return const LoadingView(message: 'Loading recordings…');
          }
          if (snap.hasError) {
            return ErrorView(message: 'Could not load recordings', onRetry: _reload);
          }
          final items = snap.data ?? [];
          if (items.isEmpty) {
            return const EmptyView(
              icon: Icons.movie_outlined,
              title: 'No recordings yet',
              hint: 'Event clips and manual recordings will appear here',
            );
          }
          return ListView.builder(
            padding: const EdgeInsets.fromLTRB(AppSpacing.lg, AppSpacing.sm, AppSpacing.lg, AppSpacing.xxl),
            itemCount: items.length,
            itemBuilder: (_, i) {
              final r = items[i];
              final id = (r['id'] as num).toInt();
              final dur = (r['duration_s'] as num?)?.toStringAsFixed(0) ?? '?';
              return Padding(
                padding: const EdgeInsets.only(bottom: AppSpacing.sm),
                child: AppCard(
                  padding: const EdgeInsets.all(AppSpacing.md),
                  onTap: () => Navigator.of(context).push(appRoute(_PlaybackScreen(
                    url: state.api.recordingUrl(id),
                    headers: state.auth.authHeader(),
                    title: 'Camera ${r['camera_id']}',
                  ))),
                  child: Row(
                    children: [
                      Container(
                        width: 46, height: 46,
                        decoration: BoxDecoration(
                          color: AppTheme.tint(AppTheme.accent, 0.16),
                          borderRadius: BorderRadius.circular(AppRadius.sm),
                        ),
                        child: const Icon(Icons.play_arrow_rounded, color: AppTheme.accent, size: 26),
                      ),
                      const SizedBox(width: AppSpacing.md),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Camera ${r['camera_id']}',
                                style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                            const SizedBox(height: 2),
                            Text('${r['start_time']}',
                                maxLines: 1, overflow: TextOverflow.ellipsis,
                                style: const TextStyle(color: AppTheme.textMuted, fontSize: 12)),
                          ],
                        ),
                      ),
                      AppBadge('${r['mode']}', color: AppTheme.info),
                      const SizedBox(width: 8),
                      Text('${dur}s', style: const TextStyle(color: AppTheme.textMuted, fontSize: 12)),
                    ],
                  ),
                ),
              );
            },
          );
        },
      ),
    );
  }
}

class _PlaybackScreen extends StatefulWidget {
  final String url;
  final Map<String, String> headers;
  final String title;
  const _PlaybackScreen({required this.url, required this.headers, required this.title});
  @override
  State<_PlaybackScreen> createState() => _PlaybackScreenState();
}

class _PlaybackScreenState extends State<_PlaybackScreen> {
  VideoPlayerController? _vp;
  double _speed = 1.0;
  bool _ready = false;
  bool _failed = false;

  @override
  void initState() {
    super.initState();
    _init();
  }

  Future<void> _init() async {
    final vp = VideoPlayerController.networkUrl(Uri.parse(widget.url), httpHeaders: widget.headers);
    _vp = vp;
    try {
      await vp.initialize();
      await vp.play();
      vp.addListener(() => setState(() {}));
      if (mounted) setState(() => _ready = true);
    } catch (_) {
      if (mounted) setState(() => _failed = true);
    }
  }

  @override
  void dispose() {
    _vp?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final vp = _vp;
    return AppScaffold(
      title: widget.title,
      subtitle: 'Recording playback',
      leading: const BackButton(),
      body: Center(
        child: _failed
            ? const ErrorView(message: 'This clip could not be played')
            : !(_ready && vp != null)
                ? const LoadingView(message: 'Buffering…')
                : Padding(
                    padding: const EdgeInsets.all(AppSpacing.lg),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        ClipRRect(
                          borderRadius: BorderRadius.circular(AppRadius.lg),
                          child: AspectRatio(aspectRatio: vp.value.aspectRatio, child: VideoPlayer(vp)),
                        ),
                        const SizedBox(height: AppSpacing.md),
                        VideoProgressIndicator(vp, allowScrubbing: true,
                            colors: const VideoProgressColors(playedColor: AppTheme.accent, backgroundColor: AppTheme.surfaceHi)),
                        const SizedBox(height: AppSpacing.sm),
                        AppCard(
                          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.sm, vertical: 4),
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                            children: [
                              IconButton(
                                icon: const Icon(Icons.replay_10),
                                onPressed: () => vp.seekTo(vp.value.position - const Duration(seconds: 10)),
                              ),
                              IconButton(
                                iconSize: 36,
                                color: AppTheme.accent,
                                icon: Icon(vp.value.isPlaying ? Icons.pause_circle_filled : Icons.play_circle_fill),
                                onPressed: () => setState(() => vp.value.isPlaying ? vp.pause() : vp.play()),
                              ),
                              IconButton(
                                icon: const Icon(Icons.forward_10),
                                onPressed: () => vp.seekTo(vp.value.position + const Duration(seconds: 10)),
                              ),
                              DropdownButton<double>(
                                value: _speed,
                                underline: const SizedBox.shrink(),
                                items: const [0.5, 1.0, 1.5, 2.0]
                                    .map((s) => DropdownMenuItem(value: s, child: Text('${s}x')))
                                    .toList(),
                                onChanged: (s) {
                                  if (s == null) return;
                                  setState(() => _speed = s);
                                  vp.setPlaybackSpeed(s);
                                },
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
      ),
    );
  }
}
