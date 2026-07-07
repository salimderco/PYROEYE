import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../theme.dart';
import '../../widgets/brand/pyro_logo.dart';
import '../../widgets/ui/ui.dart';
import '../fire_safety_state.dart';
import 'environment_tab.dart';
import 'fire_events_tab.dart';

/// Top-level entry for the Fire Safety section. Two isolated tabs:
///   - Environment   (live sensors: temp/humidity/gas/flame + health)
///   - Fire & Smoke  (fire/smoke/flame/gas alert log + ack)
/// Initializes the FireSafetyState lazily the first time it is shown, so the
/// subsystem is only active once the operator opens it.
class FireSafetyShell extends StatefulWidget {
  const FireSafetyShell({super.key});

  @override
  State<FireSafetyShell> createState() => _FireSafetyShellState();
}

class _FireSafetyShellState extends State<FireSafetyShell> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<FireSafetyState>().initialize();
    });
  }

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 2,
      child: AppScaffold(
        title: 'Fire Safety',
        subtitle: 'Detection & environmental monitoring',
        leading: const Center(
          child: Padding(
            padding: EdgeInsets.only(left: AppSpacing.lg),
            child: PyroLogo(size: 28),
          ),
        ),
        actions: [
          Selector<FireSafetyState, bool>(
            selector: (_, s) => s.wsConnected,
            builder: (_, live, __) => Center(
              child: AppBadge(
                live ? 'LIVE' : 'OFFLINE',
                color: live ? AppTheme.ok : AppTheme.danger,
                dot: true,
              ),
            ),
          ),
          IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh',
            onPressed: () => context.read<FireSafetyState>().refresh(),
          ),
        ],
        bottom: const TabBar(
          tabs: [
            Tab(text: 'Environment', icon: Icon(Icons.eco_outlined, size: 20)),
            Tab(text: 'Fire & Smoke', icon: Icon(Icons.local_fire_department_outlined, size: 20)),
          ],
        ),
        body: const TabBarView(
          children: [
            EnvironmentTab(),
            FireEventsTab(),
          ],
        ),
      ),
    );
  }
}
