import 'package:flutter/material.dart';

import '../../theme.dart';

/// ============================================================================
/// PyroEye brand mark — the official logo, hand-painted as a dependency-free
/// [CustomPainter] from the brand identity system (PyroEye Logo.dc.html).
///
/// "An eye that never blinks fused with a flame — intelligence, vigilance and
/// safety in one geometric mark." Vector paths are reproduced exactly from the
/// brand SVG (240×240 viewBox) so it stays crisp at every size.
/// ============================================================================
enum PyroLogoStyle {
  /// Full colour: blue gradient eye + orange gradient flame (on light surfaces).
  color,

  /// White eye + orange flame — for dark / navy surfaces (app icon, splash).
  inverse,

  /// Single-colour positive (ink eye + ink flame, light highlight).
  mono,
}

class PyroLogo extends StatelessWidget {
  final double size;
  final PyroLogoStyle style;

  const PyroLogo({super.key, this.size = 48, this.style = PyroLogoStyle.color});

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(painter: _PyroLogoPainter(style)),
    );
  }
}

class _PyroLogoPainter extends CustomPainter {
  final PyroLogoStyle style;
  _PyroLogoPainter(this.style);

  // ---- exact brand geometry (240×240 viewBox) ----
  static final Path _eye = _parseEye();
  static final Path _flame = _parseFlame();
  static final Path _highlight = _parseHighlight();

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width / 240.0;
    canvas.scale(s, s);

    const rect = Rect.fromLTWH(0, 0, 240, 240);

    // ---- eye stroke ----
    final eyePaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 16
      ..strokeJoin = StrokeJoin.round
      ..strokeCap = StrokeCap.round;
    switch (style) {
      case PyroLogoStyle.color:
        eyePaint.shader = const LinearGradient(
          begin: Alignment(-0.75, -0.5),
          end: Alignment(0.75, 0.5),
          colors: [AppColors.azure, AppColors.royal],
        ).createShader(rect);
      case PyroLogoStyle.inverse:
        eyePaint.color = Colors.white.withValues(alpha: 0.92);
      case PyroLogoStyle.mono:
        eyePaint.color = AppColors.ink;
    }
    canvas.drawPath(_eye, eyePaint);

    // ---- flame ----
    final flamePaint = Paint()..style = PaintingStyle.fill;
    switch (style) {
      case PyroLogoStyle.color:
      case PyroLogoStyle.inverse:
        flamePaint.shader = const LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [AppColors.ember, AppColors.flame, AppColors.flameDeep],
          stops: [0.0, 0.5, 1.0],
        ).createShader(const Rect.fromLTWH(106, 82, 39, 68));
      case PyroLogoStyle.mono:
        flamePaint.color = AppColors.ink;
    }
    canvas.drawPath(_flame, flamePaint);

    // ---- inner highlight ----
    final hiPaint = Paint()
      ..style = PaintingStyle.fill
      ..color = style == PyroLogoStyle.mono
          ? Colors.white
          : const Color(0xFFFFF7ED).withValues(alpha: 0.88);
    canvas.drawPath(_highlight, hiPaint);
  }

  // M30 120 Q120 55 210 120 Q120 185 30 120 Z
  static Path _parseEye() => Path()
    ..moveTo(30, 120)
    ..quadraticBezierTo(120, 55, 210, 120)
    ..quadraticBezierTo(120, 185, 30, 120)
    ..close();

  // M120 82 C138 104 145 118 134 134 C128 145 120 150 120 150
  //         C120 150 112 145 106 134 C95 118 102 104 120 82 Z
  static Path _parseFlame() => Path()
    ..moveTo(120, 82)
    ..cubicTo(138, 104, 145, 118, 134, 134)
    ..cubicTo(128, 145, 120, 150, 120, 150)
    ..cubicTo(120, 150, 112, 145, 106, 134)
    ..cubicTo(95, 118, 102, 104, 120, 82)
    ..close();

  // M120 104 C128 116 131 124 125 133 C122 139 120 142 120 142
  //          C120 142 118 139 115 133 C109 124 112 116 120 104 Z
  static Path _parseHighlight() => Path()
    ..moveTo(120, 104)
    ..cubicTo(128, 116, 131, 124, 125, 133)
    ..cubicTo(122, 139, 120, 142, 120, 142)
    ..cubicTo(120, 142, 118, 139, 115, 133)
    ..cubicTo(109, 124, 112, 116, 120, 104)
    ..close();

  @override
  bool shouldRepaint(covariant _PyroLogoPainter old) => old.style != style;
}

/// Rounded app-icon tile: navy gradient background + inverse logo. Used on the
/// splash, login and About screens as the "brand badge".
class PyroBadge extends StatelessWidget {
  final double size;
  final double radius;
  const PyroBadge({super.key, this.size = 72, this.radius = 20});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [AppColors.royalLight, AppColors.royal],
        ),
        borderRadius: BorderRadius.circular(radius),
        boxShadow: [
          BoxShadow(
            color: AppColors.royal.withValues(alpha: 0.30),
            blurRadius: size * 0.28,
            offset: Offset(0, size * 0.12),
          ),
        ],
      ),
      child: Center(
        child: PyroLogo(size: size * 0.62, style: PyroLogoStyle.inverse),
      ),
    );
  }
}

/// The PyroEye wordmark: "Pyro" (royal blue) + "Eye" (flame), with optional
/// tagline. [onDark] flips the "Pyro" half to white for navy backgrounds.
class PyroWordmark extends StatelessWidget {
  final double fontSize;
  final bool tagline;
  final bool onDark;
  final MainAxisAlignment alignment;

  const PyroWordmark({
    super.key,
    this.fontSize = 28,
    this.tagline = false,
    this.onDark = false,
    this.alignment = MainAxisAlignment.start,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text.rich(
          TextSpan(children: [
            TextSpan(
              text: 'Pyro',
              style: TextStyle(
                color: onDark ? Colors.white : AppColors.royal,
              ),
            ),
            const TextSpan(
              text: 'Eye',
              style: TextStyle(color: AppColors.flame),
            ),
          ]),
          style: TextStyle(
            fontSize: fontSize,
            fontWeight: FontWeight.w800,
            letterSpacing: -fontSize * 0.03,
            height: 1.0,
          ),
        ),
        if (tagline) ...[
          SizedBox(height: fontSize * 0.18),
          Text(
            'VISION SAFETY AI',
            style: AppTheme.mono(
              fontSize: fontSize * 0.30,
              color: AppColors.muted,
            ).copyWith(letterSpacing: fontSize * 0.12),
          ),
        ],
      ],
    );
  }
}

/// Horizontal lockup: badge/mark + wordmark. The standard header brand unit.
class PyroLockup extends StatelessWidget {
  final double height;
  final bool tagline;
  final bool onDark;
  const PyroLockup({
    super.key,
    this.height = 36,
    this.tagline = false,
    this.onDark = false,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        PyroLogo(
          size: height,
          style: onDark ? PyroLogoStyle.inverse : PyroLogoStyle.color,
        ),
        SizedBox(width: height * 0.34),
        PyroWordmark(
          fontSize: height * 0.74,
          tagline: tagline,
          onDark: onDark,
        ),
      ],
    );
  }
}
