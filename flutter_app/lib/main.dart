import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'config.dart';
import 'firesafety/fire_safety_state.dart';
import 'services/auth_service.dart';
import 'state/app_state.dart';
import 'screens/splash_screen.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // Load the single server configuration (in-app override -> build define -> web
  // host) before anything reads a URL.
  await ServerConfig.instance.load();
  runApp(const PyroEyeApp());
}

class PyroEyeApp extends StatefulWidget {
  const PyroEyeApp({super.key});

  @override
  State<PyroEyeApp> createState() => _PyroEyeAppState();
}

class _PyroEyeAppState extends State<PyroEyeApp> {
  // One shared AuthService so the core app and the Fire Safety subsystem use the
  // same JWT after login.
  final AuthService _auth = AuthService();

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => AppState(_auth)),
        // Isolated Fire Safety state — separate provider, separate WebSocket.
        ChangeNotifierProvider(create: (_) => FireSafetyState(_auth)),
      ],
      child: MaterialApp(
        title: 'PyroEye · Vision Safety AI',
        debugShowCheckedModeBanner: false,
        theme: AppTheme.build(),
        home: const SplashScreen(),
      ),
    );
  }
}
