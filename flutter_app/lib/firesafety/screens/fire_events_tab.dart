import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../theme.dart';
import '../../widgets/ui/ui.dart';
import '../fire_safety_state.dart';
import '../models/fire_safety_event.dart';
import '../widgets/fire_event_tile.dart';

/// Fire & smoke alert history + live critical banner. Fed by the fire-detection
/// service (camera AI) and the sensor service (flame/gas/heat thresholds).
class FireEventsTab extends StatelessWidget {
  const FireEventsTab({super.key});

  @override
  Widget build(BuildContext context) {
    return Consumer<FireSafetyState>(
      builder: (context, state, _) {
        if (state.loading && state.events.isEmpty) {
          return const LoadingView(message: 'Loading fire-safety events…');
        }
        return RefreshIndicator(
          onRefresh: state.refresh,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(
                AppSpacing.lg, AppSpacing.lg, AppSpacing.lg, AppSpacing.xxl),
            children: [
              if (state.lastCritical != null)
                _CriticalBanner(event: state.lastCritical!),
              _SummaryGrid(summary: state.summary),
              const SizedBox(height: AppSpacing.xl),
              const SectionHeader(
                'Fire-Safety Log',
                subtitle: 'Most recent fire / smoke / flame / gas alerts',
                icon: Icons.history,
              ),
              if (state.events.isEmpty)
                const AppCard(
                  child: SizedBox(
                    height: 180,
                    child: EmptyView(
                      icon: Icons.verified_outlined,
                      title: 'All clear',
                      hint: 'No fire-safety alerts recorded. Detections will '
                          'appear here the moment they happen.',
                      color: AppTheme.ok,
                    ),
                  ),
                )
              else
                for (var i = 0; i < state.events.length; i++)
                  Padding(
                    padding: const EdgeInsets.only(bottom: AppSpacing.sm),
                    child: FireEventTile(
                      event: state.events[i],
                      onAck: state.events[i].acknowledged
                          ? null
                          : () => state.acknowledge(state.events[i].id),
                    ),
                  ),
            ],
          ),
        );
      },
    );
  }
}

class _CriticalBanner extends StatelessWidget {
  final FireSafetyEvent event;
  const _CriticalBanner({required this.event});

  @override
  Widget build(BuildContext context) {
    final color = event.isSmoke ? AppTheme.smoke : AppTheme.fire;
    final state = context.read<FireSafetyState>();
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.md),
      child: FadeIn(
        child: Container(
          padding: const EdgeInsets.all(AppSpacing.md),
          decoration: BoxDecoration(
            color: color.withValues(alpha: 0.08),
            borderRadius: BorderRadius.circular(AppRadius.lg),
            border: Border.all(color: color.withValues(alpha: 0.35)),
          ),
          child: Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                    color: color.withValues(alpha: 0.16), shape: BoxShape.circle),
                child: Icon(Icons.local_fire_department, color: color, size: 22),
              ),
              const SizedBox(width: AppSpacing.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Critical: ${event.kind} detected',
                        style: TextStyle(
                            color: color,
                            fontWeight: FontWeight.w800,
                            fontSize: 14)),
                    Text(
                      event.message.isNotEmpty
                          ? event.message
                          : 'Source: ${event.source}',
                      style: const TextStyle(
                          color: AppTheme.textMuted, fontSize: 12),
                    ),
                  ],
                ),
              ),
              IconButton(
                icon: const Icon(Icons.close, size: 18),
                color: AppTheme.textMuted,
                onPressed: state.clearCriticalBanner,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SummaryGrid extends StatelessWidget {
  final FireSafetySummary summary;
  const _SummaryGrid({required this.summary});

  @override
  Widget build(BuildContext context) {
    final cards = [
      StatCard(
          label: 'Fire today',
          value: '${summary.fireToday}',
          icon: Icons.local_fire_department,
          color: AppTheme.fire,
          highlight: summary.fireToday > 0),
      StatCard(
          label: 'Smoke today',
          value: '${summary.smokeToday}',
          icon: Icons.cloud,
          color: AppTheme.smoke,
          highlight: summary.smokeToday > 0),
      StatCard(
          label: 'Gas alarms',
          value: '${summary.gasToday}',
          icon: Icons.cloud_outlined,
          color: AppTheme.warning,
          highlight: summary.gasToday > 0),
      StatCard(
          label: 'Flame alarms',
          value: '${summary.flameToday}',
          icon: Icons.whatshot,
          color: AppTheme.fire,
          highlight: summary.flameToday > 0),
    ];
    return GridView.count(
      crossAxisCount: 2,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      mainAxisSpacing: AppSpacing.md,
      crossAxisSpacing: AppSpacing.md,
      childAspectRatio: 1.55,
      children: [
        for (var i = 0; i < cards.length; i++)
          FadeIn(delay: Duration(milliseconds: 40 * i), child: cards[i]),
      ],
    );
  }
}
