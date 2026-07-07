import 'package:flutter/material.dart';

import '../../theme.dart';
import '../../widgets/ui/ui.dart';
import '../models/fire_safety_event.dart';

/// A single fire-safety event row: kind icon, message, source/time, ack control.
class FireEventTile extends StatelessWidget {
  final FireSafetyEvent event;
  final VoidCallback? onAck;
  const FireEventTile({super.key, required this.event, this.onAck});

  @override
  Widget build(BuildContext context) {
    final meta = _meta(event.kind);
    final color = event.isCritical ? meta.color : AppTheme.warning;
    return AppCard(
      padding: const EdgeInsets.all(AppSpacing.md),
      borderColor: event.acknowledged
          ? AppTheme.border
          : color.withValues(alpha: 0.30),
      child: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: color.withValues(alpha: 0.12),
              shape: BoxShape.circle,
            ),
            child: Icon(meta.icon, color: color, size: 20),
          ),
          const SizedBox(width: AppSpacing.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text(meta.title,
                        style: TextStyle(
                            color: color,
                            fontWeight: FontWeight.w800,
                            fontSize: 14)),
                    const SizedBox(width: 8),
                    AppBadge(
                      event.severity.toUpperCase(),
                      color: event.isCritical ? AppTheme.danger : AppTheme.warning,
                    ),
                  ],
                ),
                const SizedBox(height: 2),
                Text(
                  event.message.isNotEmpty
                      ? event.message
                      : '${event.kind} via ${event.source}',
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                      fontSize: 12, color: AppTheme.textSecondary),
                ),
                const SizedBox(height: 2),
                Text(
                  _subtitle(event),
                  style: const TextStyle(fontSize: 11, color: AppTheme.textMuted),
                ),
              ],
            ),
          ),
          if (event.acknowledged)
            const Padding(
              padding: EdgeInsets.only(left: 6),
              child: Icon(Icons.check_circle, color: AppTheme.ok, size: 20),
            )
          else if (onAck != null)
            AppButton('Ack',
                variant: AppButtonVariant.soft, color: color, onPressed: onAck),
        ],
      ),
    );
  }

  static String _subtitle(FireSafetyEvent e) {
    final parts = <String>[];
    if (e.cameraId != null) parts.add('Camera ${e.cameraId}');
    if (e.sensorUid != null) parts.add(e.sensorUid!);
    parts.add(e.source);
    final t = e.timestamp.length >= 19
        ? e.timestamp.substring(11, 19)
        : e.timestamp;
    if (t.isNotEmpty) parts.add(t);
    return parts.join(' · ');
  }

  static _KindMeta _meta(String kind) {
    switch (kind) {
      case 'fire':
        return const _KindMeta('Fire detected', Icons.local_fire_department, AppTheme.fire);
      case 'smoke':
        return const _KindMeta('Smoke detected', Icons.cloud, AppTheme.smoke);
      case 'flame':
        return const _KindMeta('Flame sensor', Icons.whatshot, AppTheme.fire);
      case 'gas':
        return const _KindMeta('Gas alarm', Icons.cloud_outlined, AppTheme.warning);
      case 'heat':
        return const _KindMeta('Over-temperature', Icons.thermostat, AppTheme.danger);
      default:
        return const _KindMeta('Fire-safety alert', Icons.warning_amber_rounded, AppTheme.danger);
    }
  }
}

class _KindMeta {
  final String title;
  final IconData icon;
  final Color color;
  const _KindMeta(this.title, this.icon, this.color);
}
