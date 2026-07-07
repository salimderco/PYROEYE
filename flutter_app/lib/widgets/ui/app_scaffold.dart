import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../../theme.dart';

/// Standard screen scaffold: clean light background with a bordered app bar
/// divider. Every screen's chrome is identical — title, optional subtitle,
/// action icons.
class AppScaffold extends StatelessWidget {
  final String title;
  final String? subtitle;
  final List<Widget>? actions;
  final Widget? leading;
  final Widget body;
  final Widget? floatingActionButton;
  final PreferredSizeWidget? bottom;
  final bool primary;

  const AppScaffold({
    super.key,
    required this.title,
    required this.body,
    this.subtitle,
    this.actions,
    this.leading,
    this.floatingActionButton,
    this.bottom,
    this.primary = true,
  });

  @override
  Widget build(BuildContext context) {
    // Keep status-bar icons dark on the light background.
    SystemChrome.setSystemUIOverlayStyle(SystemUiOverlayStyle.dark.copyWith(
      statusBarColor: Colors.transparent,
    ));

    return Scaffold(
      backgroundColor: AppTheme.bg,
      floatingActionButton: floatingActionButton,
      appBar: AppBar(
        backgroundColor: AppTheme.surface,
        elevation: 0,
        scrolledUnderElevation: 0,
        systemOverlayStyle: SystemUiOverlayStyle.dark,
        leading: leading,
        titleSpacing: leading == null ? AppSpacing.lg : 0,
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              title,
              style: const TextStyle(
                color: AppTheme.textPrimary,
                fontSize: 20,
                fontWeight: FontWeight.w700,
                letterSpacing: -0.3,
              ),
            ),
            if (subtitle != null)
              Text(
                subtitle!,
                style: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w400,
                  color: AppTheme.textMuted,
                ),
              ),
          ],
        ),
        actions: [
          if (actions != null) ...actions!,
          const SizedBox(width: AppSpacing.sm),
        ],
        bottom: bottom ?? const _BorderedBottom(),
      ),
      body: SafeArea(top: false, child: body),
    );
  }
}

/// A thin 1-px border at the bottom of the app bar — cleaner than elevation.
class _BorderedBottom extends StatelessWidget implements PreferredSizeWidget {
  const _BorderedBottom();

  @override
  Size get preferredSize => const Size.fromHeight(1);

  @override
  Widget build(BuildContext context) {
    return const Divider(height: 1, thickness: 1, color: AppTheme.border);
  }
}
