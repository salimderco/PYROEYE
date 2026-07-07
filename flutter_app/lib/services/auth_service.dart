import 'dart:convert';

import 'package:http/http.dart' as http;

import '../config.dart';

/// Holds the JWT + role and performs login. Token is attached to all API calls.
class AuthService {
  String? _token;
  String? _role;
  String? _username;

  String? get token => _token;
  String? get role => _role;
  String? get username => _username;
  bool get isLoggedIn => _token != null;

  bool get isAdmin => _role == 'admin';
  bool get canAcknowledge => _role == 'admin' || _role == 'operator';

  Map<String, String> authHeader() =>
      _token == null ? {} : {'Authorization': 'Bearer $_token'};

  Future<bool> login(String username, String password) async {
    final resp = await http
        .post(
          Uri.parse('${AppConfig.backendBaseUrl}/auth/login'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'username': username, 'password': password}),
        )
        .timeout(const Duration(seconds: 6));
    if (resp.statusCode != 200) return false;
    final j = jsonDecode(resp.body) as Map<String, dynamic>;
    _token = j['access_token'] as String?;
    _role = j['role'] as String?;
    _username = j['username'] as String?;
    return _token != null;
  }

  void logout() {
    _token = null;
    _role = null;
    _username = null;
  }
}

