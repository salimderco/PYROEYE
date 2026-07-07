import 'package:flutter/material.dart';
import '../config.dart';
import '../models/alert_event.dart';
import '../theme.dart';
import 'ui/app_badge.dart';
import 'ui/app_card.dart';

/// Single alert row — tappable white card: snapshot/icon, event type with
/// optional critical badge, camera + confidence metadata, and time.
class AlertTile extends StatelessWidget {
  final AlertEvent event;
  final VoidCallback? onTap;
  const AlertTile({super.key, required this.event, this.onTap});

  @override
  Widget build(BuildContext context) {
    final color = _color(event);
    return AppCard(
      onTap: onTap,
      padding: const EdgeInsets.all(AppSpacing.md),
      borderColor: event.isCritical ? color.withValues(alpha: 0.35) : null,
      color: event.isCritical
          ? color.withValues(alpha: 0.04)
          : AppTheme.surface,
      child: Row(
        children: [
          _leading(color),
          const SizedBox(width: AppSpacing.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Flexible(
                      child: Text(
                        _title(event),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                            fontWeight: FontWeight.w700,
                            fontSize: 14,
                            color: AppTheme.textPrimary),
                      ),
                    ),
                    if (event.isCritical) ...[
                      const SizedBox(width: 6),
                      AppBadge('CRITICAL', color: color),
                    ],
                  ],
                ),
                const SizedBox(height: 4),
                Row(
                  children: [
                    const Icon(Icons.videocam_outlined,
                        size: 13, color: AppTheme.textMuted),
                    const SizedBox(width: 3),
                    Text('Cam ${event.cameraId}',
                        style: const TextStyle(
                            color: AppTheme.textMuted, fontSize: 12)),
                    const SizedBox(width: 10),
                    const Icon(Icons.verified_outlined,
                        size: 13, color: AppTheme.textMuted),
                    const SizedBox(width: 3),
                    Text('${(event.confidence * 100).toStringAsFixed(0)}%',
                        style: const TextStyle(
                            color: AppTheme.textMuted, fontSize: 12)),
                    if (event.direction != null) ...[
                      const SizedBox(width: 8),
                      Text('· ${event.direction}',
                          style: const TextStyle(
                              color: AppTheme.textMuted, fontSize: 12)),
                    ],
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(width: AppSpacing.sm),
          Column(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text(
                _short(event.timestamp),
                style: const TextStyle(
                    color: AppTheme.textMuted,
                    fontSize: 11,
                    fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 6),
              if (event.acknowledged)
                const Icon(Icons.check_circle,
                    color: AppTheme.ok, size: 16)
              else
                Container(
                  width: 8,
                  height: 8,
                  decoration: BoxDecoration(
                      color: color, shape: BoxShape.circle),
                ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _leading(Color color) {
    if (event.snapshotId != null) {
      return ClipRRect(
        borderRadius: BorderRadius.circular(AppRadius.sm),
        child: Image.network(
          '${AppConfig.backendBaseUrl}/snapshots/${event.snapshotId}/image',
          width: 52,
          height: 52,
          fit: BoxFit.cover,
          errorBuilder: (_, __, ___) => _iconBox(color),
        ),
      );
    }
    return _iconBox(color);
  }

  Widget _iconBox(Color color) => Container(
        width: 52,
        height: 52,
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.10),
          borderRadius: BorderRadius.circular(AppRadius.sm),
        ),
        child: Icon(_icon(event), color: color, size: 24),
      );

  String _title(AlertEvent e) {
    final t = e.eventType.replaceAll('_', ' ');
    final name = t[0].toUpperCase() + t.substring(1).toLowerCase();
    return e.trackId != null ? '$name · #${e.trackId}' : name;
  }

  Color _color(AlertEvent e) {
    if (e.isFire) return AppTheme.fire;
    if (e.isSmoke) return AppTheme.smoke;
    if (e.isIntrusion) return AppTheme.danger;
    return e.isPerson ? AppTheme.warning : AppTheme.accent;
  }

  IconData _icon(AlertEvent e) {
    if (e.isFire) return Icons.local_fire_department;
    if (e.isSmoke) return Icons.cloud;
    if (e.isIntrusion) return Icons.report_gmailerrorred;
    return e.isPerson ? Icons.directions_walk : Icons.directions_car;
  }

  String _short(String iso) {
    try {
      final d = DateTime.parse(iso).toLocal();
      return '${d.hour.toString().padLeft(2, '0')}:${d.minute.toString().padLeft(2, '0')}';
    } catch (_) {
      return '';
    }
  }
}
