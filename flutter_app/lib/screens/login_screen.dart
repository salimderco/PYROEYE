import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';

import '../config.dart';
import '../state/app_state.dart';
import '../theme.dart';
import '../widgets/brand/pyro_logo.dart';
import '../widgets/ui/ui.dart';
import 'home_shell.dart';
import 'server_settings_screen.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});
  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _user = TextEditingController(text: 'admin');
  final _pass = TextEditingController(text: 'admin');
  bool _loading = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    SystemChrome.setSystemUIOverlayStyle(SystemUiOverlayStyle.dark.copyWith(
      statusBarColor: Colors.transparent,
    ));
  }

  Future<void> _submit() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final state = context.read<AppState>();
    bool ok;
    try {
      ok = await state.auth.login(_user.text.trim(), _pass.text);
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = 'Cannot reach server. Check Server settings.';
      });
      return;
    }
    if (!mounted) return;
    if (ok) {
      // Initialization loads dashboard data + starts background realtime; it must
      // never block reaching the dashboard, so guard it and navigate regardless.
      try {
        await state.initialize();
      } catch (e) {
        debugPrint('[login] initialize after auth failed: $e');
      }
      if (!mounted) return;
      Navigator.of(context).pushReplacement(appRoute(const HomeShell()));
    } else {
      setState(() {
        _loading = false;
        _error = 'Invalid credentials. Please try again.';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.bg,
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(
              horizontal: AppSpacing.xl, vertical: AppSpacing.xxl),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 400),
            child: FadeIn(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  // ---- Brand badge + wordmark ----
                  const PyroBadge(size: 76, radius: 22),
                  const SizedBox(height: AppSpacing.lg),
                  const PyroWordmark(
                    fontSize: 32,
                    tagline: true,
                    alignment: MainAxisAlignment.center,
                  ),
                  const SizedBox(height: AppSpacing.xl),

                  // ---- Login card ----
                  Container(
                    decoration: BoxDecoration(
                      color: AppTheme.surface,
                      borderRadius: BorderRadius.circular(AppRadius.xl),
                      border: Border.all(color: AppTheme.border),
                      boxShadow: AppTheme.shadowMd(),
                    ),
                    padding: const EdgeInsets.all(AppSpacing.xl),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('Welcome back',
                            style: Theme.of(context).textTheme.titleLarge),
                        const SizedBox(height: 4),
                        const Text('Sign in to your monitoring console',
                            style: TextStyle(
                                color: AppTheme.textMuted, fontSize: 13)),
                        const SizedBox(height: AppSpacing.lg),

                        _Label('Username'),
                        const SizedBox(height: 6),
                        TextField(
                          controller: _user,
                          textInputAction: TextInputAction.next,
                          decoration: const InputDecoration(
                            hintText: 'Enter username',
                            prefixIcon: Icon(Icons.person_outline, size: 20),
                          ),
                        ),
                        const SizedBox(height: AppSpacing.md),

                        _Label('Password'),
                        const SizedBox(height: 6),
                        TextField(
                          controller: _pass,
                          obscureText: true,
                          textInputAction: TextInputAction.done,
                          onSubmitted: (_) => _submit(),
                          decoration: const InputDecoration(
                            hintText: 'Enter password',
                            prefixIcon: Icon(Icons.lock_outline, size: 20),
                          ),
                        ),

                        AnimatedSize(
                          duration: AppMotion.fast,
                          child: _error == null
                              ? const SizedBox(width: double.infinity, height: AppSpacing.md)
                              : Padding(
                                  padding: const EdgeInsets.only(
                                      top: AppSpacing.md, bottom: AppSpacing.xs),
                                  child: Container(
                                    padding: const EdgeInsets.symmetric(
                                        horizontal: AppSpacing.md, vertical: 10),
                                    decoration: BoxDecoration(
                                      color: AppTheme.tint(AppTheme.danger, 0.08),
                                      borderRadius: BorderRadius.circular(AppRadius.sm),
                                      border: Border.all(
                                          color: AppTheme.tint(AppTheme.danger, 0.3)),
                                    ),
                                    child: Row(
                                      children: [
                                        const Icon(Icons.error_outline,
                                            color: AppTheme.danger, size: 16),
                                        const SizedBox(width: 8),
                                        Expanded(
                                          child: Text(_error!,
                                              style: const TextStyle(
                                                  color: AppTheme.danger,
                                                  fontSize: 13)),
                                        ),
                                      ],
                                    ),
                                  ),
                                ),
                        ),

                        const SizedBox(height: AppSpacing.md),
                        AppButton('Sign In',
                            icon: Icons.login_rounded,
                            expand: true,
                            loading: _loading,
                            onPressed: _submit),
                      ],
                    ),
                  ),

                  const SizedBox(height: AppSpacing.xl),
                  Text('PYROEYE PLATFORM · v2.0',
                      style: AppTheme.mono(fontSize: 10, letterSpacing: 1.8)),
                  const SizedBox(height: AppSpacing.sm),
                  TextButton.icon(
                    onPressed: () async {
                      await Navigator.of(context).push(MaterialPageRoute(
                          builder: (_) => const ServerSettingsScreen()));
                      if (mounted) setState(() {});
                    },
                    icon: const Icon(Icons.dns_outlined, size: 16),
                    label: Text(
                      AppConfig.serverHost.isEmpty
                          ? 'Configure server'
                          : 'Server: ${AppConfig.serverHost}',
                      style: AppTheme.mono(fontSize: 11),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _Label extends StatelessWidget {
  final String text;
  const _Label(this.text);
  @override
  Widget build(BuildContext context) => Text(text,
      style: const TextStyle(
          fontSize: 13, fontWeight: FontWeight.w600, color: AppTheme.textSecondary));
}
