import 'package:flutter/material.dart';
import '../../theme.dart';

enum AppButtonVariant { primary, soft, outline, ghost, danger }

/// One button to rule them all — variants, optional icon, loading spinner and
/// a gradient primary. Consistent CTA style across every screen.
class AppButton extends StatelessWidget {
  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final AppButtonVariant variant;
  final bool loading;
  final bool expand;
  final Color? color;

  const AppButton(
    this.label, {
    super.key,
    this.onPressed,
    this.icon,
    this.variant = AppButtonVariant.primary,
    this.loading = false,
    this.expand = false,
    this.color,
  });

  @override
  Widget build(BuildContext context) {
    final c = color ?? (variant == AppButtonVariant.danger ? AppTheme.danger : AppTheme.accent);
    final enabled = onPressed != null && !loading;

    final bool isPrimary =
        variant == AppButtonVariant.primary || variant == AppButtonVariant.danger;

    final Color fg = switch (variant) {
      AppButtonVariant.primary || AppButtonVariant.danger => Colors.white,
      AppButtonVariant.soft => c,
      AppButtonVariant.outline => AppTheme.textPrimary,
      AppButtonVariant.ghost => c,
    };

    final child = AnimatedSwitcher(
      duration: AppMotion.fast,
      child: loading
          ? SizedBox(
              key: const ValueKey('l'),
              width: 18,
              height: 18,
              child: CircularProgressIndicator(
                  strokeWidth: 2, valueColor: AlwaysStoppedAnimation(fg)),
            )
          : Row(
              key: const ValueKey('c'),
              mainAxisSize: MainAxisSize.min,
              children: [
                if (icon != null) ...[
                  Icon(icon, size: 18, color: fg),
                  const SizedBox(width: 8),
                ],
                Text(label,
                    style: TextStyle(
                        color: fg, fontWeight: FontWeight.w600, fontSize: 14)),
              ],
            ),
    );

    final radius = BorderRadius.circular(AppRadius.md);

    final BoxDecoration decoration = BoxDecoration(
      gradient: isPrimary && enabled
          ? (variant == AppButtonVariant.danger
              ? AppTheme.fireGradient
              : AppTheme.accentGradient)
          : null,
      color: switch (variant) {
        _ when isPrimary => enabled ? null : AppTheme.surfaceHi,
        AppButtonVariant.soft => AppTheme.tint(c, 0.10),
        AppButtonVariant.outline => Colors.transparent,
        AppButtonVariant.ghost => Colors.transparent,
        _ => null,
      },
      borderRadius: radius,
      border: variant == AppButtonVariant.outline
          ? Border.all(color: AppTheme.borderStrong)
          : null,
    );

    final button = Opacity(
      opacity: enabled ? 1 : 0.50,
      child: Material(
        color: Colors.transparent,
        borderRadius: radius,
        child: InkWell(
          onTap: enabled ? onPressed : null,
          borderRadius: radius,
          child: Ink(
            decoration: decoration,
            child: Container(
              height: 48,
              padding:
                  const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
              alignment: Alignment.center,
              child: child,
            ),
          ),
        ),
      ),
    );

    return expand ? SizedBox(width: double.infinity, child: button) : button;
  }
}
