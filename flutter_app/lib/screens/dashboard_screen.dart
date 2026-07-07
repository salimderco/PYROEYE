import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/alert_event.dart';
import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/alert_tile.dart';
import '../widgets/brand/pyro_logo.dart';
import '../widgets/ui/ui.dart';
import 'about_screen.dart';
import 'event_detail_screen.dart';

/// Real-time overview. Everything updates live from MQTT — no polling. Slices
/// wrapped in `Selector` so only the pieces that actually changed rebuild.
class DashboardScreen extends StatelessWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return AppScaffold(
      title: 'Dashboard',
      subtitle: 'Live monitoring overview',
      leading: const Center(
        child: Padding(
          padding: EdgeInsets.only(left: AppSpacing.lg),
          child: PyroLogo(size: 28),
        ),
      ),
      actions: [
        Selector<AppState, bool>(
          selector: (_, s) => s.mqttConnected,
          builder: (_, live, __) => Center(
            child: AppBadge(
              live ? 'LIVE' : 'OFFLINE',
              color: live ? AppTheme.ok : AppTheme.danger,
              dot: true,
            ),
          ),
        ),
        IconButton(
          icon: const Icon(Icons.account_circle_outlined),
          tooltip: 'About & account',
          onPressed: () =>
              Navigator.of(context).push(appRoute(const AboutScreen())),
        ),
      ],
      body: ListView(
        padding: const EdgeInsets.fromLTRB(
            AppSpacing.lg, AppSpacing.lg, AppSpacing.lg, AppSpacing.xxl),
        children: const [
          _CriticalBannerSlice(),
          _ArmBannerSlice(),
          SizedBox(height: AppSpacing.lg),
          _StatGrid(),
          SizedBox(height: AppSpacing.xl),
          _Esp32Card(),
          SizedBox(height: AppSpacing.xl),
          _LiveActivity(),
        ],
      ),
    );
  }
}

// ---- Critical (fire/smoke) banner ----
class _CriticalBannerSlice extends StatelessWidget {
  const _CriticalBannerSlice();

  @override
  Widget build(BuildContext context) {
    return Selector<AppState, AlertEvent?>(
      selector: (_, s) => s.lastCritical,
      builder: (context, event, __) {
        if (event == null) return const SizedBox.shrink();
        final isFire = event.isFire;
        final color = isFire ? AppTheme.fire : AppTheme.smoke;
        final state = context.read<AppState>();
        return Padding(
          padding: const EdgeInsets.only(bottom: AppSpacing.md),
          child: FadeIn(
            child: Container(
              padding: const EdgeInsets.all(AppSpacing.md),
              decoration: BoxDecoration(
                color: color.withValues(alpha: 0.07),
                borderRadius: BorderRadius.circular(AppRadius.lg),
                border: Border.all(color: color.withValues(alpha: 0.30)),
              ),
              child: Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: color.withValues(alpha: 0.14),
                      shape: BoxShape.circle,
                    ),
                    child: Icon(
                      isFire ? Icons.local_fire_department : Icons.cloud,
                      color: color,
                      size: 22,
                    ),
                  ),
                  const SizedBox(width: AppSpacing.md),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          isFire ? 'Fire detected' : 'Smoke detected',
                          style: TextStyle(
                              color: color,
                              fontWeight: FontWeight.w800,
                              fontSize: 14),
                        ),
                        Text(
                          'Camera ${event.cameraId} · '
                          '${(event.confidence * 100).toStringAsFixed(0)}% confidence',
                          style: const TextStyle(
                              color: AppTheme.textMuted, fontSize: 12),
                        ),
                      ],
                    ),
                  ),
                  AppButton(
                    'View',
                    variant: AppButtonVariant.soft,
                    color: color,
                    onPressed: () => Navigator.of(context)
                        .push(appRoute(EventDetailScreen(event: event))),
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
      },
    );
  }
}

// ---- Arm/disarm banner ----
class _ArmBannerSlice extends StatelessWidget {
  const _ArmBannerSlice();

  @override
  Widget build(BuildContext context) {
    return Selector<AppState, bool>(
      selector: (_, s) => s.armed,
      builder: (context, armed, __) {
        final color = armed ? AppTheme.ok : AppTheme.warning;
        return Container(
          padding: const EdgeInsets.all(AppSpacing.md),
          decoration: BoxDecoration(
            color: color.withValues(alpha: 0.06),
            borderRadius: BorderRadius.circular(AppRadius.lg),
            border: Border.all(color: color.withValues(alpha: 0.25)),
          ),
          child: Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: color.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(AppRadius.md),
                ),
                child: Icon(
                  armed ? Icons.shield : Icons.shield_outlined,
                  color: color,
                  size: 20,
                ),
              ),
              const SizedBox(width: AppSpacing.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      armed ? 'System Armed' : 'System Disarmed',
                      style: TextStyle(
                          color: color,
                          fontWeight: FontWeight.w700,
                          fontSize: 15),
                    ),
                    const Text(
                      'Alerts dispatch only while armed',
                      style:
                          TextStyle(color: AppTheme.textMuted, fontSize: 12),
                    ),
                  ],
                ),
              ),
              Switch(
                  value: armed,
                  onChanged: (_) => context.read<AppState>().toggleArmed()),
            ],
          ),
        );
      },
    );
  }
}

// ---- Stat grid ----
class _StatGrid extends StatelessWidget {
  const _StatGrid();

  @override
  Widget build(BuildContext context) {
    return Selector<AppState, (int, int, int, int, int, int, int)>(
      selector: (_, s) => (
        s.personCount,
        s.vehicleCount,
        s.fireCount,
        s.smokeCount,
        s.intrusionCount,
        s.camerasOnline,
        s.cameras.length,
      ),
      builder: (_, v, __) {
        final cards = [
          StatCard(
              label: 'Persons today',
              value: '${v.$1}',
              icon: Icons.directions_walk,
              color: AppTheme.warning),
          StatCard(
              label: 'Vehicles today',
              value: '${v.$2}',
              icon: Icons.directions_car,
              color: AppTheme.info),
          StatCard(
              label: 'Fire today',
              value: '${v.$3}',
              icon: Icons.local_fire_department,
              color: AppTheme.fire,
              highlight: v.$3 > 0),
          StatCard(
              label: 'Smoke today',
              value: '${v.$4}',
              icon: Icons.cloud,
              color: AppTheme.smoke,
              highlight: v.$4 > 0),
          StatCard(
              label: 'Alerts today',
              value: '${v.$5}',
              icon: Icons.warning_amber_rounded,
              color: AppTheme.danger),
          StatCard(
              label: 'Cameras online',
              value: '${v.$6}/${v.$7}',
              icon: Icons.videocam,
              color: AppTheme.ok),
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
              FadeIn(
                  delay: Duration(milliseconds: 40 * i), child: cards[i]),
          ],
        );
      },
    );
  }
}

// ---- ESP32 Alert Node control card ----
class _Esp32Card extends StatelessWidget {
  const _Esp32Card();

  @override
  Widget build(BuildContext context) {
    return Selector<AppState, (bool, bool)>(
      selector: (_, s) => (s.esp32Online, s.esp32Muted),
      builder: (context, v, __) {
        final online = v.$1;
        final muted = v.$2;
        final state = context.read<AppState>();
        final statusColor = online ? AppTheme.ok : AppTheme.textMuted;

        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SectionHeader(
              'Alert Node',
              subtitle: 'ESP32 hardware buzzer & LEDs',
              icon: Icons.sensors,
            ),
            AppCard(
              child: Column(
                children: [
                  // ---- Status + mute row ----
                  Row(
                    children: [
                      Container(
                        width: 8,
                        height: 8,
                        decoration: BoxDecoration(
                          color: statusColor,
                          shape: BoxShape.circle,
                        ),
                      ),
                      const SizedBox(width: 8),
                      Text(
                        online ? 'ESP32 online' : 'ESP32 offline',
                        style: TextStyle(
                          color: statusColor,
                          fontWeight: FontWeight.w600,
                          fontSize: 13,
                        ),
                      ),
                      const Spacer(),
                      Text('Mute alerts',
                          style: const TextStyle(
                              color: AppTheme.textMuted, fontSize: 13)),
                      const SizedBox(width: 8),
                      Switch(
                        value: muted,
                        onChanged: online
                            ? (_) => state.toggleMute()
                            : null,
                        activeThumbColor: AppTheme.warning,
                        activeTrackColor: AppTheme.warning.withValues(alpha: 0.35),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.md),
                  const Divider(height: 1, color: AppTheme.border),
                  const SizedBox(height: AppSpacing.md),
                  // ---- Test buttons ----
                  Row(
                    children: [
                      Text('Test',
                          style: AppTheme.mono(
                              fontSize: 10,
                              letterSpacing: 1.4,
                              color: AppTheme.textMuted)),
                      const SizedBox(width: AppSpacing.md),
                      Expanded(
                        child: Wrap(
                          spacing: 8,
                          runSpacing: 8,
                          children: [
                            _TestBtn('Person', Icons.directions_walk,
                                AppTheme.warning, () => state.testAlert('person'), online),
                            _TestBtn('Vehicle', Icons.directions_car,
                                AppTheme.info, () => state.testAlert('vehicle'), online),
                            _TestBtn('Siren', Icons.warning_amber_rounded,
                                AppTheme.danger, () => state.testAlert('siren'), online),
                            _TestBtn('Fire', Icons.local_fire_department,
                                AppTheme.fire, () => state.testAlert('fire'), online),
                          ],
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ],
        );
      },
    );
  }
}

class _TestBtn extends StatelessWidget {
  final String label;
  final IconData icon;
  final Color color;
  final VoidCallback onTap;
  final bool enabled;
  const _TestBtn(this.label, this.icon, this.color, this.onTap, this.enabled);

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: enabled ? onTap : null,
      borderRadius: BorderRadius.circular(AppRadius.sm),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        decoration: BoxDecoration(
          color: enabled
              ? color.withValues(alpha: 0.08)
              : AppTheme.border.withValues(alpha: 0.3),
          borderRadius: BorderRadius.circular(AppRadius.sm),
          border: Border.all(
            color: enabled ? color.withValues(alpha: 0.28) : AppTheme.border,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 13,
                color: enabled ? color : AppTheme.textMuted),
            const SizedBox(width: 5),
            Text(label,
                style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: enabled ? color : AppTheme.textMuted)),
          ],
        ),
      ),
    );
  }
}

// ---- Live activity feed ----
class _LiveActivity extends StatelessWidget {
  const _LiveActivity();

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SectionHeader(
          'Live Activity',
          subtitle: 'Most recent detections',
        ),
        Selector<AppState, (int, int?)>(
          selector: (_, s) =>
              (s.events.length, s.events.isEmpty ? null : s.events.first.id),
          builder: (context, _, __) {
            final events = context.read<AppState>().events;
            if (events.isEmpty) {
              return AppCard(
                color: AppTheme.surface,
                child: const SizedBox(
                  height: 140,
                  child: EmptyView(
                    icon: Icons.notifications_none_rounded,
                    title: 'No events yet',
                    hint: 'Detections appear here in real time',
                  ),
                ),
              );
            }
            final shown = events.take(15).toList();
            return Column(
              children: [
                for (var i = 0; i < shown.length; i++)
                  Padding(
                    padding: const EdgeInsets.only(bottom: AppSpacing.sm),
                    child: AlertTile(
                      event: shown[i],
                      onTap: () => Navigator.of(context).push(
                          appRoute(EventDetailScreen(event: shown[i]))),
                    ),
                  ),
              ],
            );
          },
        ),
      ],
    );
  }
}
