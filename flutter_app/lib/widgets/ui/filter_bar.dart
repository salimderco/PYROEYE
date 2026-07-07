import 'package:flutter/material.dart';
import '../../theme.dart';

class FilterOption {
  final String value;
  final String label;
  final IconData? icon;
  final Color? color;
  const FilterOption(this.value, this.label, {this.icon, this.color});
}

/// Horizontal scrollable filter chips with a single selection. Replaces the raw
/// `ChoiceChip` rows for a cleaner, consistent look.
class FilterBar extends StatelessWidget {
  final List<FilterOption> options;
  final String selected;
  final ValueChanged<String> onSelected;
  final EdgeInsetsGeometry padding;

  const FilterBar({
    super.key,
    required this.options,
    required this.selected,
    required this.onSelected,
    this.padding = const EdgeInsets.symmetric(horizontal: AppSpacing.lg, vertical: AppSpacing.sm),
  });

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      padding: padding,
      child: Row(
        children: [
          for (final o in options) ...[
            _Chip(
              option: o,
              selected: selected == o.value,
              onTap: () => onSelected(o.value),
            ),
            const SizedBox(width: 8),
          ],
        ],
      ),
    );
  }
}

class _Chip extends StatelessWidget {
  final FilterOption option;
  final bool selected;
  final VoidCallback onTap;
  const _Chip({required this.option, required this.selected, required this.onTap});

  @override
  Widget build(BuildContext context) {
    final accent = option.color ?? AppTheme.accent;
    return Material(
      color: Colors.transparent,
      borderRadius: BorderRadius.circular(AppRadius.pill),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(AppRadius.pill),
        child: AnimatedContainer(
          duration: AppMotion.fast,
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
          decoration: BoxDecoration(
            color: selected ? AppTheme.tint(accent, 0.18) : AppTheme.surfaceAlt,
            borderRadius: BorderRadius.circular(AppRadius.pill),
            border: Border.all(color: selected ? AppTheme.tint(accent, 0.55) : AppTheme.border),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (option.icon != null) ...[
                Icon(option.icon, size: 15, color: selected ? accent : AppTheme.textMuted),
                const SizedBox(width: 6),
              ],
              Text(option.label,
                  style: TextStyle(
                    color: selected ? AppTheme.textPrimary : AppTheme.textMuted,
                    fontWeight: FontWeight.w600,
                    fontSize: 13,
                  )),
            ],
          ),
        ),
      ),
    );
  }
}
