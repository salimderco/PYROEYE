import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/detection.dart';
import '../state/app_state.dart';
import '../theme.dart';

/// Paints live AI bounding boxes + labels over the video (Priority 2).
///
/// Listens to AppState.detectionTick (a lightweight ValueNotifier) so it
/// repaints at the detection feed rate without rebuilding the video widget.
/// Boxes are normalized (0..1) and scaled to the painter size, so they line up
/// with whatever resolution the video renders at.
class DetectionOverlay extends StatelessWidget {
  final int cameraId;
  const DetectionOverlay({super.key, required this.cameraId});

  @override
  Widget build(BuildContext context) {
    final state = context.read<AppState>();
    return IgnorePointer(
      child: ValueListenableBuilder<int>(
        valueListenable: state.detectionTick,
        builder: (context, _, __) {
          final dets = state.detectionsFor(cameraId);
          return CustomPaint(
            painter: _BoxPainter(dets),
            size: Size.infinite,
          );
        },
      ),
    );
  }
}

class _BoxPainter extends CustomPainter {
  final List<Detection> dets;
  _BoxPainter(this.dets);

  Color _colorFor(Detection d) {
    if (d.isFire) return AppTheme.fire;
    if (d.isSmoke) return AppTheme.smoke;
    return d.isPerson ? AppTheme.warning : AppTheme.accent;
  }

  @override
  void paint(Canvas canvas, Size size) {
    for (final d in dets) {
      final rect = Rect.fromLTRB(
        d.l * size.width,
        d.t * size.height,
        d.r * size.width,
        d.b * size.height,
      );
      final color = _colorFor(d);
      // Critical detections (fire/smoke) get a heavier stroke to stand out.
      final boxPaint = Paint()
        ..color = color
        ..style = PaintingStyle.stroke
        ..strokeWidth = d.isCritical ? 3.5 : 2.0;
      canvas.drawRect(rect, boxPaint);

      // Label chip.
      final tp = TextPainter(
        text: TextSpan(
          text: d.label,
          style: const TextStyle(
              color: Colors.white, fontSize: 11, fontWeight: FontWeight.w600),
        ),
        textDirection: TextDirection.ltr,
      )..layout();

      final labelH = tp.height + 4;
      final labelW = tp.width + 8;
      final ly = (rect.top - labelH).clamp(0.0, size.height);
      final bg = Paint()..color = color.withValues(alpha: 0.85);
      canvas.drawRect(Rect.fromLTWH(rect.left, ly, labelW, labelH), bg);
      tp.paint(canvas, Offset(rect.left + 4, ly + 2));
    }
  }

  @override
  bool shouldRepaint(covariant _BoxPainter old) => true;
}
