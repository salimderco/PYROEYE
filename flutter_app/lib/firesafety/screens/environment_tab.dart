import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../theme.dart';
import '../../widgets/ui/ui.dart';
import '../fire_safety_state.dart';
import '../widgets/sensor_card.dart';
import 'sensor_detail_screen.dart';

/// Live environmental monitoring: every sensor's latest temp/humidity/gas/flame
/// plus online/offline health. Updates in real time via /ws/firesafety.
class EnvironmentTab extends StatelessWidget {
  const EnvironmentTab({super.key});

  @override
  Widget build(BuildContext context) {
    return Consumer<FireSafetyState>(
      builder: (context, state, _) {
        if (state.loading && state.sensors.isEmpty) {
          return const LoadingView(message: 'Loading sensors…');
        }
        final sensors = state.sensorList;
        return RefreshIndicator(
          onRefresh: state.refresh,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(
                AppSpacing.lg, AppSpacing.lg, AppSpacing.lg, AppSpacing.xxl),
            children: [
              _HealthStrip(
                total: sensors.length,
                online: state.sensorsOnline,
              ),
              const SizedBox(height: AppSpacing.lg),
              if (sensors.isEmpty)
                const AppCard(
                  child: SizedBox(
                    height: 220,
                    child: EmptyView(
                      icon: Icons.sensors_off,
                      title: 'No sensors reporting',
                      hint: 'Start the Environmental Sensor service and power an '
                          'ESP node. Readings appear here automatically.',
                    ),
                  ),
                )
              else
                for (var i = 0; i < sensors.length; i++)
                  Padding(
                    padding: const EdgeInsets.only(bottom: AppSpacing.md),
                    child: FadeIn(
                      delay: Duration(milliseconds: 40 * i),
                      child: SensorCard(
                        sensor: sensors[i],
                        onTap: () => Navigator.of(context).push(
                          appRoute(SensorDetailScreen(sensorUid: sensors[i].sensorUid)),
                        ),
                      ),
                    ),
                  ),
            ],
          ),
        );
      },
    );
  }
}

class _HealthStrip extends StatelessWidget {
  final int total;
  final int online;
  const _HealthStrip({required this.total, required this.online});

  @override
  Widget build(BuildContext context) {
    final offline = total - online;
    return Row(
      children: [
        Expanded(
          child: StatCard(
            label: 'Sensors online',
            value: '$online/$total',
            icon: Icons.sensors,
            color: AppTheme.ok,
          ),
        ),
        const SizedBox(width: AppSpacing.md),
        Expanded(
          child: StatCard(
            label: 'Offline',
            value: '$offline',
            icon: Icons.sensors_off,
            color: offline > 0 ? AppTheme.danger : AppTheme.textMuted,
            highlight: offline > 0,
          ),
        ),
      ],
    );
  }
}
