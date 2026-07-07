import 'package:flutter/material.dart';

import '../../theme.dart';
import '../../widgets/ui/ui.dart';
import '../models/sensor.dart';

/// One environmental sensor: header (name + online badge) and a row of metric
/// tiles for whichever metrics the sensor reports (temp, humidity, gas, flame).
class SensorCard extends StatelessWidget {
  final SensorModel sensor;
  final VoidCallback? onTap;
  const SensorCard({super.key, required this.sensor, this.onTap});

  @override
  Widget build(BuildContext context) {
    final metrics = <Widget>[];
    if (sensor.hasTemperature) {
      metrics.add(_MetricTile(
        icon: Icons.thermostat,
        label: 'Temperature',
        value: '${sensor.temperature!.toStringAsFixed(1)}°C',
        color: _tempColor(sensor.temperature!),
      ));
    }
    if (sensor.hasHumidity) {
      metrics.add(_MetricTile(
        icon: Icons.water_drop_outlined,
        label: 'Humidity',
        value: '${sensor.humidity!.toStringAsFixed(0)}%',
        color: AppTheme.info,
      ));
    }
    if (sensor.hasGas) {
      metrics.add(_MetricTile(
        icon: Icons.cloud_outlined,
        label: 'Gas',
        value: '${sensor.gas!.toStringAsFixed(0)} ppm',
        color: sensor.gas! >= 600 ? AppTheme.danger : AppTheme.warning,
      ));
    }
    if (sensor.hasFlame) {
      metrics.add(_MetricTile(
        icon: Icons.local_fire_department_outlined,
        label: 'Flame',
        value: sensor.flame! ? 'DETECTED' : 'Clear',
        color: sensor.flame! ? AppTheme.fire : AppTheme.ok,
      ));
    }
    if (metrics.isEmpty) {
      metrics.add(const _MetricTile(
        icon: Icons.sensors_off,
        label: 'No readings yet',
        value: '—',
        color: AppTheme.textMuted,
      ));
    }

    return AppCard(
      onTap: onTap,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: AppTheme.tint(AppTheme.accent, 0.12),
                  borderRadius: BorderRadius.circular(AppRadius.sm),
                ),
                child: const Icon(Icons.memory, size: 18, color: AppTheme.accent),
              ),
              const SizedBox(width: AppSpacing.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(sensor.name,
                        style: const TextStyle(
                            fontSize: 15,
                            fontWeight: FontWeight.w700,
                            color: AppTheme.textPrimary)),
                    Text(
                      sensor.location.isEmpty
                          ? sensor.sensorUid
                          : '${sensor.location} · ${sensor.sensorUid}',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                          fontSize: 12, color: AppTheme.textMuted),
                    ),
                  ],
                ),
              ),
              AppBadge.status(sensor.online),
            ],
          ),
          const SizedBox(height: AppSpacing.md),
          Wrap(spacing: AppSpacing.sm, runSpacing: AppSpacing.sm, children: metrics),
        ],
      ),
    );
  }

  static Color _tempColor(double t) {
    if (t >= 55) return AppTheme.danger;
    if (t >= 45) return AppTheme.warning;
    return AppTheme.ok;
  }
}

class _MetricTile extends StatelessWidget {
  final IconData icon;
  final String label;
  final String value;
  final Color color;
  const _MetricTile({
    required this.icon,
    required this.label,
    required this.value,
    required this.color,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 120,
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.06),
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: color.withValues(alpha: 0.22)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(icon, size: 14, color: color),
              const SizedBox(width: 6),
              Expanded(
                child: Text(label,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                        fontSize: 11, color: AppTheme.textMuted)),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(value,
              style: TextStyle(
                  fontSize: 18, fontWeight: FontWeight.w800, color: color)),
        ],
      ),
    );
  }
}
