import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/alert_event.dart';
import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/alert_tile.dart';
import '../widgets/ui/ui.dart';
import 'event_detail_screen.dart';

/// Event history with object-type filters.
class HistoryScreen extends StatefulWidget {
  const HistoryScreen({super.key});
  @override
  State<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen> {
  String _filter = 'all';

  static const _filters = [
    FilterOption('all', 'All'),
    FilterOption('person', 'People', icon: Icons.directions_walk, color: AppTheme.warning),
    FilterOption('vehicle', 'Vehicles', icon: Icons.directions_car, color: AppTheme.accent),
    FilterOption('intrusion', 'Intrusion', icon: Icons.report_gmailerrorred, color: AppTheme.danger),
    FilterOption('critical', 'Fire/Smoke', icon: Icons.local_fire_department, color: AppTheme.fire),
  ];

  bool _match(AlertEvent e) {
    switch (_filter) {
      case 'person':
        return e.isPerson;
      case 'vehicle':
        return !e.isPerson && !e.isCritical;
      case 'intrusion':
        return e.isIntrusion;
      case 'critical':
        return e.isCritical;
      default:
        return true;
    }
  }

  @override
  Widget build(BuildContext context) {
    return AppScaffold(
      title: 'History',
      subtitle: 'Detection event log',
      bottom: PreferredSize(
        preferredSize: const Size.fromHeight(54),
        child: FilterBar(
          options: _filters,
          selected: _filter,
          onSelected: (f) => setState(() => _filter = f),
        ),
      ),
      body: Consumer<AppState>(
        builder: (context, state, _) {
          final items = state.events.where(_match).toList();
          if (items.isEmpty) {
            return const EmptyView(
              icon: Icons.inbox_outlined,
              title: 'No events',
              hint: 'Nothing matches this filter yet',
            );
          }
          return ListView.builder(
            padding: const EdgeInsets.fromLTRB(AppSpacing.lg, AppSpacing.sm, AppSpacing.lg, AppSpacing.xxl),
            itemCount: items.length,
            itemBuilder: (_, i) => Padding(
              padding: const EdgeInsets.only(bottom: AppSpacing.sm),
              child: AlertTile(
                event: items[i],
                onTap: () => Navigator.of(context).push(appRoute(EventDetailScreen(event: items[i]))),
              ),
            ),
          );
        },
      ),
    );
  }
}
