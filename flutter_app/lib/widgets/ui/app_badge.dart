import 'package:flutter/material.dart';
import '../../theme.dart';

/// A small semantic pill. Used for statuses, tags and severity markers so all
/// chips/badges look identical everywhere.
class AppBadge extends StatelessWidget {
  final String label;
  final Color color;
  final IconData? icon;
  final bool dot;
  final bool filled;

  const AppBadge(
    this.label, {
    super.key,
    this.color = AppTheme.accent,
    this.icon,
    this.dot = false,
    this.filled = false,
  });

  /// Online/offline indicator.
  factory AppBadge.status(bool online, {String? label}) => AppBadge(
        label ?? (online ? 'ONLINE' : 'OFFLINE'),
        color: online ? AppTheme.ok : AppTheme.danger,
        dot: true,
      );

  @override
  Widget build(BuildContext context) {
    final fg = filled ? Colors.white : color;
    return Container(
      padding: EdgeInsets.symmetric(horizontal: dot ? 10 : 8, vertical: 4),
      decoration: BoxDecoration(
        color: filled ? color : AppTheme.tint(color, 0.16),
        borderRadius: BorderRadius.circular(AppRadius.pill),
        border: filled ? null : Border.all(color: AppTheme.tint(color, 0.45)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (dot) ...[
            Container(width: 7, height: 7, decoration: BoxDecoration(color: fg, shape: BoxShape.circle)),
            const SizedBox(width: 6),
          ] else if (icon != null) ...[
            Icon(icon, size: 12, color: fg),
            const SizedBox(width: 4),
          ],
          Text(label,
              style: TextStyle(color: fg, fontSize: 11, fontWeight: FontWeight.w700, letterSpacing: 0.3)),
        ],
      ),
    );
  }
}
