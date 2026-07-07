import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/camera.dart';
import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/camera_card.dart';
import '../widgets/ui/ui.dart';
import 'camera_viewer_screen.dart';

/// Surveillance wall — 1/2/4/9/16 layout switcher.
class CameraGridScreen extends StatefulWidget {
  const CameraGridScreen({super.key});
  @override
  State<CameraGridScreen> createState() => _CameraGridScreenState();
}

class _CameraGridScreenState extends State<CameraGridScreen> {
  int _layout = 4; // 1, 2, 4, 9, 16

  int get _cols => switch (_layout) {
        1 => 1,
        2 => 1,
        4 => 2,
        9 => 3,
        _ => 4,
      };

  @override
  Widget build(BuildContext context) {
    return Consumer<AppState>(
      builder: (context, state, _) {
        final cams = state.cameraList.take(_layout).toList();
        return AppScaffold(
          title: 'Surveillance Wall',
          subtitle:
              '${state.camerasOnline} of ${state.cameras.length} online',
          actions: [
            PopupMenuButton<int>(
              icon: const Icon(Icons.grid_view_rounded),
              tooltip: 'Layout',
              onSelected: (v) => setState(() => _layout = v),
              itemBuilder: (_) => [
                for (final n in const [1, 2, 4, 9, 16])
                  PopupMenuItem(
                    value: n,
                    child: Row(
                      children: [
                        Icon(
                          n == _layout ? Icons.check : Icons.grid_view,
                          size: 16,
                          color: n == _layout
                              ? AppTheme.accent
                              : AppTheme.textMuted,
                        ),
                        const SizedBox(width: 10),
                        Text(
                          '$n ${n == 1 ? "Camera" : "Cameras"}',
                          style: TextStyle(
                            fontWeight: n == _layout
                                ? FontWeight.w700
                                : FontWeight.w400,
                            color: n == _layout
                                ? AppTheme.accent
                                : AppTheme.textPrimary,
                          ),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
          ],
          body: cams.isEmpty
              ? const EmptyView(
                  icon: Icons.videocam_off_outlined,
                  title: 'No cameras configured',
                  hint:
                      'Add a camera from the Cameras tab to start monitoring',
                )
              : Padding(
                  padding: const EdgeInsets.all(AppSpacing.md),
                  child: GridView.count(
                    crossAxisCount: _cols,
                    mainAxisSpacing: AppSpacing.md,
                    crossAxisSpacing: AppSpacing.md,
                    childAspectRatio: 1.3,
                    children: [
                      for (var i = 0; i < cams.length; i++)
                        FadeIn(
                          delay: Duration(milliseconds: 40 * i),
                          child: CameraCard(
                            camera: cams[i],
                            activeDetections: _activeFor(state, cams[i]),
                            livePreview: _layout <= 4,
                            onTap: () => Navigator.of(context).push(
                              appRoute(CameraViewerScreen(camera: cams[i])),
                            ),
                          ),
                        ),
                    ],
                  ),
                ),
        );
      },
    );
  }

  int _activeFor(AppState state, CameraModel cam) =>
      state.events.where((e) => e.cameraId == cam.id).take(20).length;
}
