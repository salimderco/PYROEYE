import 'package:flutter/material.dart';

import '../models/camera.dart';
import '../theme.dart';
import 'live_video_view.dart';
import 'ui/app_badge.dart';

/// Camera tile for the surveillance wall: live preview (or placeholder),
/// detection counter, FPS, and a clean name/status footer.
class CameraCard extends StatelessWidget {
  final CameraModel camera;
  final int activeDetections;
  final VoidCallback? onTap;
  final bool livePreview;

  const CameraCard({
    super.key,
    required this.camera,
    this.activeDetections = 0,
    this.onTap,
    this.livePreview = false,
  });

  @override
  Widget build(BuildContext context) {
    final isOnline = camera.online;
    return GestureDetector(
      onTap: onTap,
      child: Container(
        clipBehavior: Clip.antiAlias,
        decoration: BoxDecoration(
          color: AppTheme.surface,
          borderRadius: BorderRadius.circular(AppRadius.lg),
          border: Border.all(
            color: isOnline
                ? AppTheme.ok.withValues(alpha: 0.3)
                : AppTheme.border,
          ),
          boxShadow: AppTheme.shadow(),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // ---- Video area ---- (always dark — it's a video feed)
            Expanded(
              child: Container(
                color: const Color(0xFF111827),
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    if (livePreview && isOnline)
                      RepaintBoundary(
                        child: LiveVideoView(
                            camera: camera, aiOverlay: true, muted: true),
                      )
                    else
                      _placeholder(),

                    // Top gradient for badge legibility
                    const Positioned(
                      top: 0,
                      left: 0,
                      right: 0,
                      height: 48,
                      child: DecoratedBox(
                        decoration: BoxDecoration(
                          gradient: LinearGradient(
                            begin: Alignment.topCenter,
                            end: Alignment.bottomCenter,
                            colors: [Colors.black45, Colors.transparent],
                          ),
                        ),
                      ),
                    ),

                    // LIVE / OFF badge
                    Positioned(
                      top: 8,
                      left: 8,
                      child: AppBadge(
                        isOnline ? 'LIVE' : 'OFF',
                        color: isOnline ? AppTheme.ok : AppTheme.danger,
                        dot: true,
                      ),
                    ),

                    // Detection counter
                    if (activeDetections > 0)
                      Positioned(
                        top: 8,
                        right: 8,
                        child: AppBadge(
                          '$activeDetections',
                          color: AppTheme.danger,
                          filled: true,
                          icon: Icons.crop_free,
                        ),
                      ),

                    // FPS counter
                    Positioned(
                      bottom: 8,
                      left: 10,
                      child: Text(
                        '${camera.fps.toStringAsFixed(1)} fps',
                        style: const TextStyle(
                            color: Colors.white70,
                            fontSize: 10.5,
                            fontWeight: FontWeight.w600),
                      ),
                    ),
                  ],
                ),
              ),
            ),

            // ---- Footer ---- (light background)
            Padding(
              padding: const EdgeInsets.symmetric(
                  horizontal: AppSpacing.md, vertical: 10),
              child: Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          camera.name,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                              fontWeight: FontWeight.w700,
                              fontSize: 13,
                              color: AppTheme.textPrimary),
                        ),
                        if (camera.location.isNotEmpty)
                          Text(
                            camera.location,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                                color: AppTheme.textMuted, fontSize: 11),
                          ),
                      ],
                    ),
                  ),
                  // Fire/smoke indicators
                  if (camera.fireDetectionEnabled)
                    const Icon(Icons.local_fire_department,
                        size: 14, color: AppTheme.fire),
                  if (camera.smokeDetectionEnabled)
                    Padding(
                      padding: const EdgeInsets.only(left: 3),
                      child: const Icon(Icons.cloud,
                          size: 14, color: AppTheme.smoke),
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _placeholder() => Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              camera.online ? Icons.videocam : Icons.videocam_off,
              color: camera.online ? Colors.white38 : Colors.red[300],
              size: 32,
            ),
            const SizedBox(height: 6),
            Text(
              camera.online ? 'Tap to view' : 'Offline',
              style: const TextStyle(color: Colors.white54, fontSize: 11),
            ),
          ],
        ),
      );
}
