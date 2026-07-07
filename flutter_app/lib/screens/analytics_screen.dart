import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/ui/ui.dart';

/// Analytics dashboard — today's summary with trend charts.
class AnalyticsScreen extends StatefulWidget {
  const AnalyticsScreen({super.key});
  @override
  State<AnalyticsScreen> createState() => _AnalyticsScreenState();
}

class _AnalyticsScreenState extends State<AnalyticsScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<AppState>().refreshAnalytics();
    });
  }

  @override
  Widget build(BuildContext context) {
    return Consumer<AppState>(
      builder: (context, state, _) {
        final a = state.analytics;
        final stats = <Widget>[
          StatCard(
              label: 'Total detections',
              value: '${a.detectionsToday}',
              icon: Icons.sensors,
              color: AppTheme.accent),
          StatCard(
              label: 'Persons',
              value: '${a.personsToday}',
              icon: Icons.directions_walk,
              color: AppTheme.warning),
          StatCard(
              label: 'Vehicles',
              value: '${a.vehiclesToday}',
              icon: Icons.directions_car,
              color: AppTheme.info),
          StatCard(
              label: 'Fire alerts',
              value: '${a.fireToday}',
              icon: Icons.local_fire_department,
              color: AppTheme.fire,
              highlight: a.fireToday > 0),
          StatCard(
              label: 'Smoke alerts',
              value: '${a.smokeToday}',
              icon: Icons.cloud,
              color: AppTheme.smoke,
              highlight: a.smokeToday > 0),
          StatCard(
              label: 'Critical',
              value: '${a.criticalToday}',
              icon: Icons.priority_high_rounded,
              color: AppTheme.danger,
              highlight: a.criticalToday > 0),
          StatCard(
              label: 'Avg FPS',
              value: a.avgFps.toStringAsFixed(1),
              icon: Icons.speed,
              color: AppTheme.ok),
          StatCard(
              label: 'Cameras online',
              value: '${a.camerasOnline}/${a.camerasTotal}',
              icon: Icons.videocam,
              color: AppTheme.ok),
        ];

        return AppScaffold(
          title: 'Analytics',
          subtitle: "Today's activity summary",
          actions: [
            IconButton(
              icon: const Icon(Icons.refresh_rounded),
              tooltip: 'Refresh',
              onPressed: state.refreshAnalytics,
            ),
          ],
          body: RefreshIndicator(
            onRefresh: state.refreshAnalytics,
            child: ListView(
              padding: const EdgeInsets.fromLTRB(
                  AppSpacing.lg, AppSpacing.lg, AppSpacing.lg, AppSpacing.xxl),
              children: [
                // ---- Stat grid ----
                GridView.count(
                  crossAxisCount: 2,
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  mainAxisSpacing: AppSpacing.md,
                  crossAxisSpacing: AppSpacing.md,
                  childAspectRatio: 1.55,
                  children: [
                    for (var i = 0; i < stats.length; i++)
                      FadeIn(
                          delay: Duration(milliseconds: 30 * i),
                          child: stats[i]),
                  ],
                ),
                const SizedBox(height: AppSpacing.xl),

                // ---- Hourly detections chart ----
                AppCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const SectionHeader(
                        'Detections by hour',
                        subtitle: 'Last 24 hours',
                        icon: Icons.show_chart,
                      ),
                      const SizedBox(height: AppSpacing.md),
                      SizedBox(
                        height: 200,
                        child: _TrendChart(
                          a.trend.map((t) => t.count).toList(),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: AppSpacing.lg),

                // ---- Critical events chart ----
                AppCard(
                  borderColor: AppTheme.fire.withValues(alpha: 0.25),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const SectionHeader(
                        'Critical events by hour',
                        subtitle: 'Fire & smoke',
                        accent: AppTheme.fire,
                        icon: Icons.local_fire_department,
                      ),
                      const SizedBox(height: AppSpacing.md),
                      SizedBox(
                        height: 160,
                        child: _TrendChart(
                          a.criticalTrend.map((t) => t.count).toList(),
                          color: AppTheme.fire,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }
}

class _TrendChart extends StatelessWidget {
  final List<int> counts;
  final Color color;
  const _TrendChart(this.counts, {this.color = AppTheme.accent});

  @override
  Widget build(BuildContext context) {
    final data = counts.isEmpty ? List.filled(24, 0) : counts;
    final maxY =
        (data.isEmpty ? 1 : data.reduce((a, b) => a > b ? a : b)).toDouble();

    return BarChart(
      BarChartData(
        maxY: maxY <= 0 ? 1 : maxY * 1.25,
        gridData: FlGridData(
          show: true,
          drawVerticalLine: false,
          getDrawingHorizontalLine: (_) =>
              const FlLine(color: AppTheme.border, strokeWidth: 1),
        ),
        borderData: FlBorderData(show: false),
        barTouchData: BarTouchData(
          touchTooltipData: BarTouchTooltipData(
            getTooltipColor: (_) => AppTheme.textPrimary,
            getTooltipItem: (g, _, rod, __) => BarTooltipItem(
              '${rod.toY.toInt()}',
              const TextStyle(
                  color: Colors.white,
                  fontWeight: FontWeight.w700,
                  fontSize: 12),
            ),
          ),
        ),
        titlesData: FlTitlesData(
          leftTitles:
              const AxisTitles(sideTitles: SideTitles(showTitles: false)),
          topTitles:
              const AxisTitles(sideTitles: SideTitles(showTitles: false)),
          rightTitles:
              const AxisTitles(sideTitles: SideTitles(showTitles: false)),
          bottomTitles: AxisTitles(
            sideTitles: SideTitles(
              showTitles: true,
              interval: 6,
              getTitlesWidget: (v, _) => Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Text(
                  '${v.toInt()}h',
                  style: const TextStyle(
                      color: AppTheme.textMuted,
                      fontSize: 10,
                      fontWeight: FontWeight.w500),
                ),
              ),
            ),
          ),
        ),
        barGroups: [
          for (int h = 0; h < data.length; h++)
            BarChartGroupData(x: h, barRods: [
              BarChartRodData(
                toY: data[h].toDouble(),
                gradient: LinearGradient(
                  begin: Alignment.bottomCenter,
                  end: Alignment.topCenter,
                  colors: [
                    color.withValues(alpha: 0.4),
                    color,
                  ],
                ),
                width: 8,
                borderRadius:
                    const BorderRadius.vertical(top: Radius.circular(4)),
              ),
            ]),
        ],
      ),
    );
  }
}
