import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../config.dart';
import '../models/alert_event.dart';
import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/ui/ui.dart';

/// Event detail + acknowledgment workflow.
class EventDetailScreen extends StatelessWidget {
  final AlertEvent event;
  const EventDetailScreen({super.key, required this.event});

  Color get _color {
    if (event.isFire) return AppTheme.fire;
    if (event.isSmoke) return AppTheme.smoke;
    if (event.isIntrusion) return AppTheme.danger;
    return event.isPerson ? AppTheme.warning : AppTheme.accent;
  }

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final canAck = state.auth.canAcknowledge;
    final title = event.eventType.replaceAll('_', ' ');

    return AppScaffold(
      title: title[0] + title.substring(1).toLowerCase(),
      subtitle: 'Camera ${event.cameraId}',
      leading: const BackButton(),
      actions: [
        if (event.isCritical)
          Center(child: AppBadge('CRITICAL', color: _color, icon: Icons.priority_high)),
        const SizedBox(width: AppSpacing.sm),
      ],
      body: ListView(
        padding: const EdgeInsets.fromLTRB(AppSpacing.lg, AppSpacing.md, AppSpacing.lg, AppSpacing.xxl),
        children: [
          if (event.snapshotId != null)
            FadeIn(
              child: ClipRRect(
                borderRadius: BorderRadius.circular(AppRadius.lg),
                child: Image.network(
                  '${AppConfig.backendBaseUrl}/snapshots/${event.snapshotId}/image',
                  loadingBuilder: (_, child, p) => p == null
                      ? child
                      : Container(
                          height: 200, color: AppTheme.surface,
                          child: const LoadingView()),
                  errorBuilder: (_, __, ___) => Container(
                    height: 200,
                    decoration: BoxDecoration(color: AppTheme.surface, borderRadius: BorderRadius.circular(AppRadius.lg)),
                    child: const Center(child: Icon(Icons.broken_image_outlined, color: AppTheme.textMuted, size: 36)),
                  ),
                ),
              ),
            ),
          const SizedBox(height: AppSpacing.lg),
          AppCard(
            child: Column(
              children: [
                _row('Type', title, valueColor: _color),
                _row('Object', event.objectType),
                _row('Camera', '#${event.cameraId}'),
                _row('Track ID', event.trackId?.toString() ?? '—'),
                _row('Confidence', '${(event.confidence * 100).toStringAsFixed(1)}%'),
                if (event.direction != null) _row('Direction', event.direction!),
                _row('Time', _fmt(event.timestamp)),
                _row('Critical', event.isCritical ? 'Yes' : 'No'),
                _row('Acknowledged', event.acknowledged ? 'Yes' : 'No', last: !event.falsePositive),
                if (event.falsePositive) _row('False positive', 'Yes', last: true),
              ],
            ),
          ),
          if (canAck && event.id != null && !event.acknowledged) ...[
            const SizedBox(height: AppSpacing.lg),
            AppButton('Acknowledge',
                icon: Icons.check_circle_outline,
                expand: true,
                onPressed: () => state.acknowledge(event.id!, 'acknowledge').then((_) {
                      if (context.mounted) Navigator.pop(context);
                    })),
            const SizedBox(height: AppSpacing.sm),
            AppButton('Mark as false positive',
                icon: Icons.report_off_outlined,
                variant: AppButtonVariant.outline,
                expand: true,
                onPressed: () => state.acknowledge(event.id!, 'false_positive').then((_) {
                      if (context.mounted) Navigator.pop(context);
                    })),
          ] else if (event.acknowledged) ...[
            const SizedBox(height: AppSpacing.lg),
            AppCard(
              color: AppTheme.tint(AppTheme.ok, 0.08),
              borderColor: AppTheme.tint(AppTheme.ok, 0.4),
              child: const Row(
                children: [
                  Icon(Icons.check_circle, color: AppTheme.ok),
                  SizedBox(width: AppSpacing.md),
                  Text('This event has been acknowledged',
                      style: TextStyle(color: AppTheme.textSecondary, fontWeight: FontWeight.w600)),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _row(String k, String v, {Color? valueColor, bool last = false}) => Container(
        padding: const EdgeInsets.symmetric(vertical: AppSpacing.md),
        decoration: BoxDecoration(
          border: last ? null : const Border(bottom: BorderSide(color: AppTheme.border)),
        ),
        child: Row(
          children: [
            SizedBox(width: 120, child: Text(k, style: const TextStyle(color: AppTheme.textMuted, fontSize: 13))),
            Expanded(
              child: Text(v,
                  style: TextStyle(fontWeight: FontWeight.w600, color: valueColor ?? AppTheme.textPrimary)),
            ),
          ],
        ),
      );

  String _fmt(String iso) {
    try {
      final d = DateTime.parse(iso).toLocal();
      String two(int n) => n.toString().padLeft(2, '0');
      return '${d.year}-${two(d.month)}-${two(d.day)} ${two(d.hour)}:${two(d.minute)}:${two(d.second)}';
    } catch (_) {
      return iso;
    }
  }
}
