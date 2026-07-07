import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../theme.dart';
import '../widgets/brand/pyro_logo.dart';
import 'login_screen.dart';

/// Branded launch screen — PyroEye badge + wordmark on a navy gradient, with a
/// gentle reveal animation, then routes to login.
class SplashScreen extends StatefulWidget {
  const SplashScreen({super.key});
  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen>
    with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1100),
  )..forward();

  late final Animation<double> _fade =
      CurvedAnimation(parent: _c, curve: const Interval(0.0, 0.6, curve: Curves.easeOut));
  late final Animation<double> _scale =
      Tween(begin: 0.86, end: 1.0).animate(
          CurvedAnimation(parent: _c, curve: const Interval(0.0, 0.7, curve: Curves.easeOutBack)));
  late final Animation<double> _textFade =
      CurvedAnimation(parent: _c, curve: const Interval(0.4, 1.0, curve: Curves.easeOut));

  @override
  void initState() {
    super.initState();
    SystemChrome.setSystemUIOverlayStyle(SystemUiOverlayStyle.light.copyWith(
      statusBarColor: Colors.transparent,
    ));
    Future.delayed(const Duration(milliseconds: 1900), () {
      if (!mounted) return;
      Navigator.of(context).pushReplacement(_fadeRoute(const LoginScreen()));
    });
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [AppColors.royalLight, AppColors.royal, Color(0xFF0E2266)],
            stops: [0.0, 0.55, 1.0],
          ),
        ),
        child: Stack(
          children: [
            // soft flame glow behind the mark
            Center(
              child: FadeTransition(
                opacity: _fade,
                child: Container(
                  width: 280,
                  height: 280,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: RadialGradient(
                      colors: [
                        AppColors.flame.withValues(alpha: 0.22),
                        AppColors.flame.withValues(alpha: 0.0),
                      ],
                    ),
                  ),
                ),
              ),
            ),
            Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  FadeTransition(
                    opacity: _fade,
                    child: ScaleTransition(
                      scale: _scale,
                      child: const PyroLogo(size: 104, style: PyroLogoStyle.inverse),
                    ),
                  ),
                  const SizedBox(height: AppSpacing.xl),
                  FadeTransition(
                    opacity: _textFade,
                    child: const PyroWordmark(
                      fontSize: 38,
                      tagline: true,
                      onDark: true,
                      alignment: MainAxisAlignment.center,
                    ),
                  ),
                ],
              ),
            ),
            // footer
            Align(
              alignment: Alignment.bottomCenter,
              child: Padding(
                padding: const EdgeInsets.only(bottom: 44),
                child: FadeTransition(
                  opacity: _textFade,
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      SizedBox(
                        width: 26, height: 26,
                        child: CircularProgressIndicator(
                          strokeWidth: 2.2,
                          valueColor: AlwaysStoppedAnimation(Colors.white.withValues(alpha: 0.7)),
                        ),
                      ),
                      const SizedBox(height: AppSpacing.lg),
                      Text('AI FIRE & SMOKE DETECTION',
                          style: AppTheme.mono(
                              fontSize: 10,
                              color: Colors.white.withValues(alpha: 0.6),
                              letterSpacing: 2.2)),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

Route<T> _fadeRoute<T>(Widget page) => PageRouteBuilder<T>(
      transitionDuration: AppMotion.slow,
      pageBuilder: (_, __, ___) => page,
      transitionsBuilder: (_, a, __, child) =>
          FadeTransition(opacity: a, child: child),
    );
