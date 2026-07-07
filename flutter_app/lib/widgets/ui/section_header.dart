import 'package:flutter/material.dart';
import '../../theme.dart';

/// Consistent section title used to break screens into scannable groups.
/// Optional [accent] bar, [subtitle] and a trailing [action] (e.g. "See all").
class SectionHeader extends StatelessWidget {
  final String title;
  final String? subtitle;
  final Widget? action;
  final Color accent;
  final IconData? icon;

  const SectionHeader(
    this.title, {
    super.key,
    this.subtitle,
    this.action,
    this.accent = AppTheme.accent,
    this.icon,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.md),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 18, color: accent),
            const SizedBox(width: 8),
          ] else
            Container(
              width: 4, height: 18,
              margin: const EdgeInsets.only(right: 10),
              decoration: BoxDecoration(color: accent, borderRadius: BorderRadius.circular(2)),
            ),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title,
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: AppTheme.textPrimary)),
                if (subtitle != null)
                  Padding(
                    padding: const EdgeInsets.only(top: 2),
                    child: Text(subtitle!,
                        style: const TextStyle(fontSize: 12, color: AppTheme.textMuted)),
                  ),
              ],
            ),
          ),
          if (action != null) action!,
        ],
      ),
    );
  }
}
