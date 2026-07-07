import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/brand/pyro_logo.dart';
import '../widgets/ui/ui.dart';
import 'login_screen.dart';

/// About / settings — brand identity, account, system status, and sign-out.
class AboutScreen extends StatelessWidget {
  const AboutScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    final auth = state.auth;

    return AppScaffold(
      title: 'About',
      subtitle: 'Platform & account',
      leading: const BackButton(),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(
            AppSpacing.lg, AppSpacing.lg, AppSpacing.lg, AppSpacing.xxl),
        children: [
          // ---- Brand hero ----
          FadeIn(
            child: Container(
              padding: const EdgeInsets.all(AppSpacing.xl),
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [AppColors.royalLight, AppColors.royal, Color(0xFF0E2266)],
                ),
                borderRadius: BorderRadius.circular(AppRadius.xl),
                boxShadow: AppTheme.shadowMd(),
              ),
              child: Column(
                children: [
                  const PyroLogo(size: 72, style: PyroLogoStyle.inverse),
                  const SizedBox(height: AppSpacing.lg),
                  const PyroWordmark(
                      fontSize: 34,
                      tagline: true,
                      onDark: true,
                      alignment: MainAxisAlignment.center),
                  const SizedBox(height: AppSpacing.md),
                  Text(
                    'AI-powered fire & smoke detection. An eye that never blinks '
                    'fused with a flame — intelligence, vigilance and safety in '
                    'one platform.',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                        color: Colors.white.withValues(alpha: 0.82),
                        fontSize: 13,
                        height: 1.6),
                  ),
                  const SizedBox(height: AppSpacing.lg),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
                    decoration: BoxDecoration(
                      color: Colors.white.withValues(alpha: 0.12),
                      borderRadius: BorderRadius.circular(AppRadius.pill),
                    ),
                    child: Text('VERSION 2.0.0',
                        style: AppTheme.mono(
                            fontSize: 11,
                            color: Colors.white,
                            letterSpacing: 1.6)),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: AppSpacing.xl),

          // ---- Account ----
          const SectionHeader('Account', icon: Icons.person_outline),
          AppCard(
            padding: EdgeInsets.zero,
            child: Column(
              children: [
                _InfoRow(
                    icon: Icons.badge_outlined,
                    label: 'Signed in as',
                    value: auth.username ?? '—'),
                const Divider(height: 1, color: AppTheme.border),
                _InfoRow(
                    icon: Icons.shield_outlined,
                    label: 'Role',
                    value: (auth.role ?? 'unknown').toUpperCase(),
                    valueColor: AppTheme.accent),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.xl),

          // ---- System status ----
          const SectionHeader('System', icon: Icons.dns_outlined),
          AppCard(
            padding: EdgeInsets.zero,
            child: Column(
              children: [
                _InfoRow(
                  icon: Icons.bolt_outlined,
                  label: 'Realtime feed',
                  value: state.mqttConnected ? 'Connected' : 'Offline',
                  valueColor: state.mqttConnected ? AppTheme.ok : AppTheme.danger,
                ),
                const Divider(height: 1, color: AppTheme.border),
                _InfoRow(
                  icon: Icons.videocam_outlined,
                  label: 'Cameras online',
                  value: '${state.camerasOnline} / ${state.cameras.length}',
                ),
                const Divider(height: 1, color: AppTheme.border),
                _InfoRow(
                  icon: state.armed ? Icons.lock_outline : Icons.lock_open_outlined,
                  label: 'System',
                  value: state.armed ? 'Armed' : 'Disarmed',
                  valueColor: state.armed ? AppTheme.ok : AppTheme.warning,
                ),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.xl),

          // ---- Brand palette ----
          const SectionHeader('Brand palette', icon: Icons.palette_outlined),
          AppCard(
            child: Row(
              children: const [
                _Swatch(color: AppColors.royal, name: 'Royal', hex: '#16308C'),
                _Swatch(color: AppColors.azure, name: 'Azure', hex: '#2B5BD7'),
                _Swatch(color: AppColors.flame, name: 'Flame', hex: '#F97316'),
                _Swatch(color: AppColors.ember, name: 'Ember', hex: '#FBBF24'),
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.xl),

          // ---- Sign out ----
          AppButton(
            'Sign out',
            icon: Icons.logout_rounded,
            variant: AppButtonVariant.outline,
            expand: true,
            onPressed: () {
              auth.logout();
              Navigator.of(context).pushAndRemoveUntil(
                  appRoute(const LoginScreen()), (r) => false);
            },
          ),
          const SizedBox(height: AppSpacing.lg),
          Center(
            child: Text('© 2026 PyroEye · Vision Safety AI',
                style: AppTheme.mono(fontSize: 10, letterSpacing: 1.4)),
          ),
        ],
      ),
    );
  }
}

class _InfoRow extends StatelessWidget {
  final IconData icon;
  final String label;
  final String value;
  final Color? valueColor;
  const _InfoRow({
    required this.icon,
    required this.label,
    required this.value,
    this.valueColor,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg, vertical: AppSpacing.md),
      child: Row(
        children: [
          Icon(icon, size: 18, color: AppTheme.textMuted),
          const SizedBox(width: AppSpacing.md),
          Text(label,
              style: const TextStyle(
                  color: AppTheme.textSecondary, fontSize: 14)),
          const Spacer(),
          Text(value,
              style: TextStyle(
                  fontWeight: FontWeight.w700,
                  fontSize: 14,
                  color: valueColor ?? AppTheme.textPrimary)),
        ],
      ),
    );
  }
}

class _Swatch extends StatelessWidget {
  final Color color;
  final String name;
  final String hex;
  const _Swatch({required this.color, required this.name, required this.hex});

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Column(
        children: [
          Container(
            height: 48,
            decoration: BoxDecoration(
              color: color,
              borderRadius: BorderRadius.circular(AppRadius.sm),
              border: Border.all(color: AppTheme.border),
            ),
          ),
          const SizedBox(height: 6),
          Text(name,
              style: const TextStyle(
                  fontSize: 11, fontWeight: FontWeight.w700)),
          Text(hex, style: AppTheme.mono(fontSize: 9, letterSpacing: 0.5)),
        ],
      ),
    );
  }
}
