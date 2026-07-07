import 'dart:async';

import 'package:flutter/foundation.dart';

import '../models/alert_event.dart';
import '../models/analytics.dart';
import '../models/camera.dart';
import '../models/detection.dart';
import '../services/api_service.dart';
import '../services/auth_service.dart';
import '../services/backend_ws_service.dart';
import '../services/mqtt_service.dart';

/// Single source of truth for the UI. Real-time updates arrive via MQTT and are
/// applied in-place with notifyListeners() — screens rebuild automatically with
/// NO polling and NO manual refresh (Priority 1).
class AppState extends ChangeNotifier {
  final AuthService auth;
  final ApiService api;
  final MqttService mqtt;
  final BackendWsService _backendWs;

  AppState(this.auth)
      : api = ApiService(auth),
        mqtt = MqttService(),
        _backendWs = BackendWsService();

  // ---- live state ----
  final List<AlertEvent> events = [];
  final Map<int, CameraModel> cameras = {};
  AnalyticsSummary analytics = AnalyticsSummary.empty();
  bool armed = true;
  bool mqttConnected = false;
  bool esp32Muted = false;
  final Map<String, bool> componentStatus = {};

  bool get esp32Online => componentStatus['esp32'] ?? false;

  // Live AI-overlay detections per camera (replaced each frame; self-clearing).
  final Map<int, DetectionFrame> liveDetections = {};
  // A separate notifier so high-frequency overlay updates don't rebuild the
  // whole widget tree — only the overlay listens to this.
  final ValueNotifier<int> detectionTick = ValueNotifier<int>(0);

  List<Detection> detectionsFor(int cameraId) {
    final f = liveDetections[cameraId];
    if (f == null || f.isStale) return const [];
    return f.detections;
  }

  // ---- live counters (today) ----
  int personCount = 0;
  int vehicleCount = 0;
  int intrusionCount = 0;
  int fireCount = 0;
  int smokeCount = 0;
  int criticalCount = 0;
  // Most recent unacknowledged critical event, for the dashboard banner.
  AlertEvent? lastCritical;

  bool _initialized = false;

  Future<void> initialize() async {
    if (_initialized) return;
    _initialized = true;
    // Load the data the dashboard needs (resilient: one failing endpoint must
    // not block the whole app).
    await _loadInitial();
    _wireMqtt();
    _wireBackendWs();
    // ROOT-CAUSE FIX: the real-time transports must connect in the BACKGROUND.
    // Previously `await mqtt.connect()` blocked here, and because login awaits
    // initialize() before navigating, a slow/unreachable broker froze the app on
    // the login screen after a successful auth. Both transports auto-reconnect,
    // so fire them and let the UI proceed immediately.
    unawaited(mqtt.connect());
    _backendWs.start();
  }

  void _wireBackendWs() {
    _backendWs.onAlert = (e) {
      // Deduplicate: skip if the same event id arrived via MQTT already.
      if (events.any((existing) => existing.id == e.id)) return;
      _onAlert(e);
    };
  }

  Future<void> _loadInitial() async {
    // Each fetch is isolated so a single failing/slow endpoint (or a malformed
    // payload) can never abort initialization and leave the app stuck.
    try {
      final cams = await api.getCameras();
      cameras
        ..clear()
        ..addEntries(cams.map((c) => MapEntry(c.id, c)));
    } catch (e) {
      debugPrint('[AppState] load cameras failed: $e');
    }
    try {
      events
        ..clear()
        ..addAll(await api.getEvents(limit: 50));
    } catch (e) {
      debugPrint('[AppState] load events failed: $e');
    }
    try {
      analytics = await api.getAnalytics();
      personCount = analytics.personsToday;
      vehicleCount = analytics.vehiclesToday;
      intrusionCount = analytics.alertsToday;
      fireCount = analytics.fireToday;
      smokeCount = analytics.smokeToday;
      criticalCount = analytics.criticalToday;
    } catch (e) {
      debugPrint('[AppState] load analytics failed: $e');
    }
    notifyListeners();
  }

  void _wireMqtt() {
    mqtt.onConnectionChange = (c) {
      mqttConnected = c;
      notifyListeners();
    };
    mqtt.onAlert = _onAlert;
    mqtt.onCameraStatus = (id, online, fps) {
      final cam = cameras[id];
      if (cam != null) {
        cameras[id] = CameraModel(
          id: cam.id, name: cam.name, location: cam.location,
          rtspUrl: cam.rtspUrl, streamPath: cam.streamPath,
          enabled: cam.enabled, status: online ? 'online' : 'offline',
          fps: fps, webrtcUrl: cam.webrtcUrl, hlsUrl: cam.hlsUrl,
          rtspProxyUrl: cam.rtspProxyUrl, lastHeartbeat: cam.lastHeartbeat,
          fireDetectionEnabled: cam.fireDetectionEnabled,
          smokeDetectionEnabled: cam.smokeDetectionEnabled,
        );
        notifyListeners();
      }
    };
    mqtt.onSystemStatus = (component, online) {
      componentStatus[component] = online;
      notifyListeners();
    };
    mqtt.onDetections = (cameraId, dets) {
      liveDetections[cameraId] = DetectionFrame(cameraId, dets);
      // Bump the lightweight notifier only — overlay repaints, tree does not.
      detectionTick.value++;
    };
  }

  void _onAlert(AlertEvent e) {
    events.insert(0, e);
    if (events.length > 200) events.removeLast();
    // Live counters update instantly.
    if (e.isFire) {
      fireCount++;
    } else if (e.isSmoke) {
      smokeCount++;
    } else if (e.isPerson) {
      personCount++;
    } else {
      vehicleCount++;
    }
    if (e.isIntrusion) intrusionCount++;
    if (e.isCritical) {
      criticalCount++;
      lastCritical = e;
    }
    notifyListeners();
  }

  /// Dismiss the dashboard critical banner (does not acknowledge the event).
  void clearCriticalBanner() {
    lastCritical = null;
    notifyListeners();
  }

  // ---- actions ----
  Future<void> toggleMute() async {
    final next = !esp32Muted;
    if (await api.mute(next)) {
      esp32Muted = next;
      notifyListeners();
    }
  }

  Future<void> testAlert(String pattern) => api.testAlert(pattern);

  Future<void> toggleArmed() async {
    final next = !armed;
    if (await api.setArmed(next)) {
      armed = next;
      notifyListeners();
    }
  }

  Future<void> acknowledge(int eventId, String action, {String note = ''}) async {
    if (await api.acknowledge(eventId, action, note: note)) {
      final idx = events.indexWhere((e) => e.id == eventId);
      if (idx >= 0) {
        final e = events[idx];
        events[idx] = AlertEvent(
          id: e.id, eventType: e.eventType, objectType: e.objectType,
          confidence: e.confidence, cameraId: e.cameraId, trackId: e.trackId,
          zoneId: e.zoneId, lineId: e.lineId, direction: e.direction,
          timestamp: e.timestamp, boundingBox: e.boundingBox,
          acknowledged: true, falsePositive: action == 'false_positive',
          critical: e.critical, snapshotId: e.snapshotId,
        );
        notifyListeners();
      }
    }
  }

  Future<void> refreshAnalytics() async {
    analytics = await api.getAnalytics();
    notifyListeners();
  }

  /// Re-fetch the camera list (after add/edit/delete) and notify listeners.
  Future<void> reloadCameras() async {
    final cams = await api.getCameras();
    cameras
      ..clear()
      ..addEntries(cams.map((c) => MapEntry(c.id, c)));
    notifyListeners();
  }

  List<CameraModel> get cameraList =>
      cameras.values.toList()..sort((a, b) => a.id.compareTo(b.id));

  int get camerasOnline => cameras.values.where((c) => c.online).length;

  @override
  void dispose() {
    detectionTick.dispose();
    mqtt.dispose();
    _backendWs.dispose();
    super.dispose();
  }
}
