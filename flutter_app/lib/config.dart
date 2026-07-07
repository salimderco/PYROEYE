import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// ============================================================================
///  ONE configuration system for the PyroEye backend/streaming server.
///
///  There is exactly ONE thing to set — the server host (and optionally TLS +
///  ports). It resolves in this priority order:
///
///    1. In-app Settings (persisted)      → change server with NO rebuild
///    2. --dart-define at build time      → bake an environment into a build
///    3. Web: the host that served the app → "just works" when hosted together
///    4. Empty (prompt the user to set it)
///
///  Build examples (one define is all it takes):
///    Development : flutter run   --dart-define=SERVER_HOST=192.168.1.5
///    LAN         : flutter build apk --dart-define=SERVER_HOST=192.168.1.5
///    Remote      : --dart-define=SERVER_HOST=cam.example.com
///    Cloud (TLS) : --dart-define=SERVER_HOST=cam.example.com --dart-define=SECURE=true
///
///  No localhost/127.0.0.1 or IPs are hardcoded anywhere else — every URL in the
///  app is derived from [ServerConfig].
/// ============================================================================
class ServerConfig extends ChangeNotifier {
  ServerConfig._();
  static final ServerConfig instance = ServerConfig._();

  // Build-time defaults (used until/unless overridden in-app).
  static const String _envHost = String.fromEnvironment('SERVER_HOST', defaultValue: '');
  static const bool _envSecure = bool.fromEnvironment('SECURE', defaultValue: false);
  static const int _envBackendPort = int.fromEnvironment('BACKEND_PORT', defaultValue: 8000);
  static const int _envMqttPort = int.fromEnvironment('MQTT_PORT', defaultValue: 1883);
  static const int _envWebrtcPort = int.fromEnvironment('WEBRTC_PORT', defaultValue: 8889);
  static const int _envHlsPort = int.fromEnvironment('HLS_PORT', defaultValue: 8888);

  static const _kHost = 'cfg_host';
  static const _kSecure = 'cfg_secure';
  static const _kBackendPort = 'cfg_backend_port';
  static const _kMqttPort = 'cfg_mqtt_port';
  static const _kWebrtcPort = 'cfg_webrtc_port';
  static const _kHlsPort = 'cfg_hls_port';

  String host = _resolveDefaultHost();
  bool secure = _envSecure;
  int backendPort = _envBackendPort;
  int mqttPort = _envMqttPort;
  int webrtcPort = _envWebrtcPort;
  int hlsPort = _envHlsPort;

  bool get isConfigured => host.trim().isNotEmpty;

  static String _resolveDefaultHost() {
    if (_envHost.isNotEmpty) return _envHost;
    if (kIsWeb && Uri.base.host.isNotEmpty) return Uri.base.host; // host serving the app
    return ''; // must be set (build define or in-app) — nothing hardcoded
  }

  /// Load the persisted override (call once at startup, before runApp).
  Future<void> load() async {
    try {
      final p = await SharedPreferences.getInstance();
      host = p.getString(_kHost) ?? host;
      secure = p.getBool(_kSecure) ?? secure;
      backendPort = p.getInt(_kBackendPort) ?? backendPort;
      mqttPort = p.getInt(_kMqttPort) ?? mqttPort;
      webrtcPort = p.getInt(_kWebrtcPort) ?? webrtcPort;
      hlsPort = p.getInt(_kHlsPort) ?? hlsPort;
    } catch (_) {
      // SharedPreferences unavailable (e.g. very early) — keep build-time defaults.
    }
  }

  /// Persist a new configuration. REST calls pick it up immediately; long-lived
  /// WebSocket/MQTT connections apply on their next (re)connect.
  Future<void> update({
    String? host,
    bool? secure,
    int? backendPort,
    int? mqttPort,
    int? webrtcPort,
    int? hlsPort,
  }) async {
    if (host != null) this.host = host.trim();
    if (secure != null) this.secure = secure;
    if (backendPort != null) this.backendPort = backendPort;
    if (mqttPort != null) this.mqttPort = mqttPort;
    if (webrtcPort != null) this.webrtcPort = webrtcPort;
    if (hlsPort != null) this.hlsPort = hlsPort;
    try {
      final p = await SharedPreferences.getInstance();
      await p.setString(_kHost, this.host);
      await p.setBool(_kSecure, this.secure);
      await p.setInt(_kBackendPort, this.backendPort);
      await p.setInt(_kMqttPort, this.mqttPort);
      await p.setInt(_kWebrtcPort, this.webrtcPort);
      await p.setInt(_kHlsPort, this.hlsPort);
    } catch (_) {/* best effort */}
    notifyListeners();
  }

  String get httpScheme => secure ? 'https' : 'http';
  String get wsScheme => secure ? 'wss' : 'ws';
}

/// Thin, backward-compatible facade over [ServerConfig]. Existing call sites keep
/// using `AppConfig.backendBaseUrl` etc.; the values are now derived from the one
/// configuration instead of being hardcoded.
class AppConfig {
  static ServerConfig get _c => ServerConfig.instance;

  static String get serverHost => _c.host;
  static bool get isConfigured => _c.isConfigured;

  static String get backendBaseUrl =>
      '${_c.httpScheme}://${_c.host}:${_c.backendPort}';
  static String get wsUrl =>
      '${_c.wsScheme}://${_c.host}:${_c.backendPort}/ws/events';
  static String get firesafetyWsUrl =>
      '${_c.wsScheme}://${_c.host}:${_c.backendPort}/ws/firesafety';

  static String get mqttHost => _c.host;
  static int get mqttPort => _c.mqttPort;
  static const String mqttUsername = '';
  static const String mqttPassword = '';

  // MediaMTX (streaming).
  static String get mediamtxHost => _c.host;
  static int get webrtcPort => _c.webrtcPort;
  static int get hlsPort => _c.hlsPort;
  // Streaming URLs are also derivable centrally (WHEP + HLS playlist).
  static String webrtcWhepUrl(String path) =>
      '${_c.httpScheme}://${_c.host}:${_c.webrtcPort}/$path/whep';
  static String hlsPlaylistUrl(String path) =>
      '${_c.httpScheme}://${_c.host}:${_c.hlsPort}/$path/index.m3u8';

  // ---- Static (environment-independent) settings ----
  static const List<String> alertTopics = [
    'alert/person',
    'alert/vehicle',
    'alert/intrusion',
    'alert/fire',
    'alert/smoke',
  ];
  static const String cameraStatusTopicWildcard = 'camera/status/#';
  static const String systemStatusTopic = 'system/status';
  static const String detectionsTopicWildcard = 'detections/+';

  // Prefer WebRTC (low latency); falls back to HLS automatically.
  static const bool preferWebrtc = true;
  // How long a detection overlay stays before it's considered stale (ms).
  static const int detectionTtlMs = 1500;
}
