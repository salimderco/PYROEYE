import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../theme.dart';
import '../../widgets/ui/ui.dart';
import '../fire_safety_state.dart';
import '../models/sensor.dart';
import '../widgets/sensor_card.dart';

/// Detail view for one sensor: live card + recent history sparklines
/// (temperature / humidity / gas), drawn dependency-free with a CustomPainter.
class SensorDetailScreen extends StatefulWidget {
  final String sensorUid;
  const SensorDetailScreen({super.key, required this.sensorUid});

  @override
  State<SensorDetailScreen> createState() => _SensorDetailScreenState();
}

class _SensorDetailScreenState extends State<SensorDetailScreen> {
  late Future<List<SensorReadingPoint>> _future;

  @override
  void initState() {
    super.initState();
    _future = context.read<FireSafetyState>().api.getHistory(widget.sensorUid);
  }

  void _reload() {
    setState(() {
      _future = context.read<FireSafetyState>().api.getHistory(widget.sensorUid);
    });
  }

  @override
  Widget build(BuildContext context) {
    final sensor = context.select<FireSafetyState, SensorModel?>(
        (s) => s.sensors[widget.sensorUid]);
    return AppScaffold(
      title: sensor?.name ?? widget.sensorUid,
      subtitle: 'Sensor detail',
      actions: [
        IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh',
            onPressed: _reload),
      ],
      body: ListView(
        padding: const EdgeInsets.fromLTRB(
            AppSpacing.lg, AppSpacing.lg, AppSpacing.lg, AppSpacing.xxl),
        children: [
          if (sensor != null) SensorCard(sensor: sensor),
          const SizedBox(height: AppSpacing.xl),
          const SectionHeader('History', subtitle: 'Recent readings', icon: Icons.show_chart),
          FutureBuilder<List<SensorReadingPoint>>(
            future: _future,
            builder: (context, snap) {
              if (snap.connectionState != ConnectionState.done) {
                return const SizedBox(height: 160, child: LoadingView());
              }
              final pts = snap.data ?? const [];
              if (pts.isEmpty) {
                return const AppCard(
                  child: SizedBox(
                    height: 140,
                    child: EmptyView(
                      icon: Icons.show_chart,
                      title: 'No history yet',
                      hint: 'Readings accumulate as the sensor reports.',
                    ),
                  ),
                );
              }
              return Column(
                children: [
                  _Spark(
                    title: 'Temperature',
                    unit: '°C',
                    color: AppTheme.fire,
                    values: pts.map((p) => p.temperature).toList(),
                  ),
                  _Spark(
                    title: 'Humidity',
                    unit: '%',
                    color: AppTheme.info,
                    values: pts.map((p) => p.humidity).toList(),
                  ),
                  _Spark(
                    title: 'Gas',
                    unit: 'ppm',
                    color: AppTheme.warning,
                    values: pts.map((p) => p.gas).toList(),
                  ),
                ],
              );
            },
          ),
        ],
      ),
    );
  }
}

/// A labelled sparkline. Hidden entirely if the metric has no data.
class _Spark extends StatelessWidget {
  final String title;
  final String unit;
  final Color color;
  final List<double?> values;
  const _Spark({
    required this.title,
    required this.unit,
    required this.color,
    required this.values,
  });

  @override
  Widget build(BuildContext context) {
    final data = values.whereType<double>().toList();
    if (data.length < 2) return const SizedBox.shrink();
    final last = data.last;
    final min = data.reduce((a, b) => a < b ? a : b);
    final max = data.reduce((a, b) => a > b ? a : b);
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.md),
      child: AppCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Text(title,
                    style: const TextStyle(
                        fontSize: 14, fontWeight: FontWeight.w700)),
                const Spacer(),
                Text('${last.toStringAsFixed(1)}$unit',
                    style: TextStyle(
                        fontSize: 16, fontWeight: FontWeight.w800, color: color)),
              ],
            ),
            const SizedBox(height: AppSpacing.sm),
            SizedBox(
              height: 64,
              width: double.infinity,
              child: CustomPaint(painter: _SparkPainter(data, color)),
            ),
            const SizedBox(height: 4),
            Text('min ${min.toStringAsFixed(1)} · max ${max.toStringAsFixed(1)} $unit',
                style: const TextStyle(fontSize: 11, color: AppTheme.textMuted)),
          ],
        ),
      ),
    );
  }
}

class _SparkPainter extends CustomPainter {
  final List<double> data;
  final Color color;
  _SparkPainter(this.data, this.color);

  @override
  void paint(Canvas canvas, Size size) {
    final min = data.reduce((a, b) => a < b ? a : b);
    final max = data.reduce((a, b) => a > b ? a : b);
    final span = (max - min).abs() < 1e-6 ? 1.0 : (max - min);
    final dx = size.width / (data.length - 1);

    final path = Path();
    for (var i = 0; i < data.length; i++) {
      final x = dx * i;
      final y = size.height - ((data[i] - min) / span) * size.height;
      if (i == 0) {
        path.moveTo(x, y);
      } else {
        path.lineTo(x, y);
      }
    }
    final fill = Path.from(path)
      ..lineTo(size.width, size.height)
      ..lineTo(0, size.height)
      ..close();
    canvas.drawPath(
      fill,
      Paint()..color = color.withValues(alpha: 0.10),
    );
    canvas.drawPath(
      path,
      Paint()
        ..color = color
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );
  }

  @override
  bool shouldRepaint(covariant _SparkPainter old) => old.data != data;
}
