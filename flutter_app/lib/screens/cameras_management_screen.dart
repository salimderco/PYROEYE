import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/camera.dart';
import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/ui/ui.dart';

/// Camera management — add / edit / delete cameras and toggle per-camera
/// fire/smoke detection. No code changes needed to add a new camera.
class CamerasManagementScreen extends StatelessWidget {
  const CamerasManagementScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Consumer<AppState>(
      builder: (context, state, _) {
        final isAdmin = state.auth.isAdmin;
        final cams = state.cameraList;
        return AppScaffold(
          title: 'Cameras',
          subtitle: '${cams.length} configured · ${state.camerasOnline} online',
          floatingActionButton: isAdmin
              ? FloatingActionButton.extended(
                  onPressed: () => _editDialog(context, state, null),
                  icon: const Icon(Icons.add),
                  label: const Text('Add camera'),
                )
              : null,
          body: cams.isEmpty
              ? EmptyView(
                  icon: Icons.videocam_off_outlined,
                  title: 'No cameras yet',
                  hint: isAdmin
                      ? 'Tap "Add camera" to register your first stream'
                      : 'Ask an admin to add a camera',
                )
              : ListView.builder(
                  padding: const EdgeInsets.fromLTRB(
                      AppSpacing.lg, AppSpacing.lg, AppSpacing.lg, 100),
                  itemCount: cams.length,
                  itemBuilder: (_, i) {
                    final c = cams[i];
                    return Padding(
                      padding: const EdgeInsets.only(bottom: AppSpacing.sm),
                      child: AppCard(
                        padding: const EdgeInsets.all(AppSpacing.md),
                        onTap: isAdmin
                            ? () => _editDialog(context, state, c)
                            : null,
                        child: Row(
                          children: [
                            // Status icon
                            Container(
                              width: 44,
                              height: 44,
                              decoration: BoxDecoration(
                                color: (c.online ? AppTheme.ok : AppTheme.danger)
                                    .withValues(alpha: 0.10),
                                borderRadius:
                                    BorderRadius.circular(AppRadius.sm),
                              ),
                              child: Icon(
                                c.online
                                    ? Icons.videocam
                                    : Icons.videocam_off,
                                color: c.online
                                    ? AppTheme.ok
                                    : AppTheme.danger,
                                size: 22,
                              ),
                            ),
                            const SizedBox(width: AppSpacing.md),

                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    children: [
                                      Flexible(
                                        child: Text(
                                          c.name,
                                          maxLines: 1,
                                          overflow: TextOverflow.ellipsis,
                                          style: const TextStyle(
                                              fontWeight: FontWeight.w700,
                                              fontSize: 14,
                                              color: AppTheme.textPrimary),
                                        ),
                                      ),
                                      if (c.fireDetectionEnabled) ...[
                                        const SizedBox(width: 6),
                                        const Icon(
                                            Icons.local_fire_department,
                                            size: 14,
                                            color: AppTheme.fire),
                                      ],
                                      if (c.smokeDetectionEnabled) ...[
                                        const SizedBox(width: 3),
                                        const Icon(Icons.cloud,
                                            size: 14,
                                            color: AppTheme.smoke),
                                      ],
                                    ],
                                  ),
                                  const SizedBox(height: 2),
                                  Text(
                                    c.location.isEmpty ? c.rtspUrl : c.location,
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                    style: const TextStyle(
                                        color: AppTheme.textMuted,
                                        fontSize: 12),
                                  ),
                                ],
                              ),
                            ),
                            const SizedBox(width: AppSpacing.sm),
                            AppBadge.status(c.online),
                            if (isAdmin)
                              IconButton(
                                icon: const Icon(Icons.delete_outline,
                                    size: 20),
                                color: AppTheme.danger,
                                onPressed: () =>
                                    _confirmDelete(context, state, c),
                              ),
                          ],
                        ),
                      ),
                    );
                  },
                ),
        );
      },
    );
  }

  Future<void> _editDialog(
      BuildContext context, AppState state, CameraModel? cam) async {
    final name = TextEditingController(text: cam?.name ?? '');
    final loc = TextEditingController(text: cam?.location ?? '');
    final rtsp = TextEditingController(text: cam?.rtspUrl ?? 'rtsp://');
    final path = TextEditingController(text: cam?.streamPath ?? '');
    bool fireEnabled = cam?.fireDetectionEnabled ?? true;
    bool smokeEnabled = cam?.smokeDetectionEnabled ?? true;

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setLocal) => AlertDialog(
          title: Text(cam == null ? 'Add Camera' : 'Edit Camera'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextField(
                    controller: name,
                    decoration: const InputDecoration(labelText: 'Name')),
                const SizedBox(height: AppSpacing.md),
                TextField(
                    controller: loc,
                    decoration:
                        const InputDecoration(labelText: 'Location')),
                const SizedBox(height: AppSpacing.md),
                TextField(
                    controller: rtsp,
                    decoration: const InputDecoration(
                        labelText: 'RTSP URL',
                        hintText: 'rtsp://user:pass@host:port')),
                const SizedBox(height: AppSpacing.md),
                TextField(
                    controller: path,
                    decoration: const InputDecoration(
                        labelText: 'Stream path',
                        hintText: 'e.g. cam3 (leave blank for auto)')),
                const SizedBox(height: AppSpacing.sm),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  secondary: const Icon(Icons.local_fire_department,
                      color: AppTheme.fire),
                  title: const Text('Fire detection',
                      style: TextStyle(
                          fontSize: 14,
                          fontWeight: FontWeight.w600,
                          color: AppTheme.textPrimary)),
                  value: fireEnabled,
                  onChanged: (v) => setLocal(() => fireEnabled = v),
                ),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  secondary:
                      const Icon(Icons.cloud, color: AppTheme.smoke),
                  title: const Text('Smoke detection',
                      style: TextStyle(
                          fontSize: 14,
                          fontWeight: FontWeight.w600,
                          color: AppTheme.textPrimary)),
                  value: smokeEnabled,
                  onChanged: (v) => setLocal(() => smokeEnabled = v),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
                onPressed: () => Navigator.pop(ctx, false),
                child: const Text('Cancel')),
            FilledButton(
                onPressed: () => Navigator.pop(ctx, true),
                child: const Text('Save')),
          ],
        ),
      ),
    );
    if (ok != true) return;

    final body = {
      'name': name.text.trim(),
      'location': loc.text.trim(),
      'rtsp_url': rtsp.text.trim(),
      'stream_path': path.text.trim(),
      'enabled': true,
      'fire_detection_enabled': fireEnabled,
      'smoke_detection_enabled': smokeEnabled,
    };
    final success = cam == null
        ? await state.api.createCamera(body)
        : await state.api.updateCamera(cam.id, body);
    if (success) await state.reloadCameras();
  }

  Future<void> _confirmDelete(
      BuildContext context, AppState state, CameraModel cam) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Delete camera?'),
        content: Text('Remove "${cam.name}"? This cannot be undone.'),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text('Cancel')),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: AppTheme.danger),
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (ok == true && await state.api.deleteCamera(cam.id)) {
      await state.reloadCameras();
    }
  }
}
