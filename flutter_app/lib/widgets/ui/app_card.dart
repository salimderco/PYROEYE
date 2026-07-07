import 'package:flutter/material.dart';
import '../../theme.dart';

/// The single surface primitive used across the app. White card with subtle
/// border and optional tap feedback. Consistent radius, padding, shadow.
class AppCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  final VoidCallback? onTap;
  final Color? color;
  final Gradient? gradient;
  final Color? borderColor;
  final bool elevated;
  final double radius;

  const AppCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(AppSpacing.lg),
    this.onTap,
    this.color,
    this.gradient,
    this.borderColor,
    this.elevated = false,
    this.radius = AppRadius.lg,
  });

  @override
  Widget build(BuildContext context) {
    final br = BorderRadius.circular(radius);
    final content = AnimatedContainer(
      duration: AppMotion.fast,
      padding: padding,
      decoration: BoxDecoration(
        color: gradient == null ? (color ?? AppTheme.surface) : null,
        gradient: gradient,
        borderRadius: br,
        border: Border.all(color: borderColor ?? AppTheme.border),
        boxShadow: elevated ? AppTheme.shadowMd() : AppTheme.shadow(),
      ),
      child: child,
    );

    if (onTap == null) return content;
    return Material(
      color: Colors.transparent,
      borderRadius: br,
      child: InkWell(
        onTap: onTap,
        borderRadius: br,
        splashColor: AppTheme.accent.withValues(alpha: 0.05),
        highlightColor: AppTheme.accent.withValues(alpha: 0.03),
        child: content,
      ),
    );
  }
}
