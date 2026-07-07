import 'package:flutter/foundation.dart';

import '../services/auth_service.dart';
import 'fire_safety_api.dart';
import 'fire_safety_ws.dart';
import 'models/fire_safety_event.dart';
import 'models/sensor.dart';

/// Isolated state for the Fire Safety section. Mirrors AppState's pattern
/// (ChangeNotifier + WebSocket live updates) but is a SEPARATE provider so it
/// never touches surveillance state. Initialized lazily when the Safety section
/// is first opened.
class FireSafetyState extends ChangeNotifier {
  final FireSafetyApi api;
  final FireSafetyWsService _ws = FireSafetyWsService();

  FireSafetyState(AuthService auth) : api = FireSafetyApi(auth);

  // ---- live state ----
  final Map<String, SensorModel> sensors = {};
  final List<FireSafetyEvent> events = [];
  FireSafetySummary summary = FireSafetySummary.empty();
  bool wsConnected = false;
  bool loading = true;
  FireSafetyEvent? lastCritical;

  bool _initialized = false;

  List<SensorModel> get sensorList =>
      sensors.values.toList()..sort((a, b) => a.sensorUid.compareTo(b.sensorUid));

  int get sensorsOnline => sensors.values.where((s) => s.online).length;

  Future<void> initialize() async {
    if (_initialized) return;
    _initialized = true;
    _wireWs();
    // Start the realtime WS first and independently of the REST load, so a slow/
    // failing REST call can never prevent live updates from arriving.
    _ws.start();
    await refresh();
  }

  Future<void> refresh() async {
    loading = true;
    notifyListeners();
    try {
      final results = await Future.wait([
        api.getSensors(),
        api.getEvents(limit: 50),
        api.getSummary(),
      ]);
      sensors
        ..clear()
        ..addEntries((results[0] as List<SensorModel>)
            .map((s) => MapEntry(s.sensorUid, s)));
      events
        ..clear()
        ..addAll(results[1] as List<FireSafetyEvent>);
      summary = results[2] as FireSafetySummary;
    } catch (e) {
      debugPrint('[FireSafety] refresh failed: $e');
    } finally {
      // Always clear the loading flag so the Safety tab never hangs on a spinner.
      loading = false;
      notifyListeners();
    }
  }

  void _wireWs() {
    _ws.onConnectionChange = (c) {
      wsConnected = c;
      notifyListeners();
    };
    _ws.onSensor = (s) {
      sensors[s.sensorUid] = s;
      notifyListeners();
    };
    _ws.onSensorHealth = (uid, online) {
      final s = sensors[uid];
      if (s != null) {
        sensors[uid] = s.copyWith(online: online);
        notifyListeners();
      }
    };
    _ws.onFireEvent = (e) {
      if (events.any((x) => x.id == e.id)) return;
      events.insert(0, e);
      if (events.length > 200) events.removeLast();
      if (e.isCritical) lastCritical = e;
      notifyListeners();
    };
  }

  Future<void> acknowledge(int eventId) async {
    if (await api.acknowledge(eventId)) {
      final i = events.indexWhere((e) => e.id == eventId);
      if (i >= 0) events[i] = events[i].copyWith(acknowledged: true);
      if (lastCritical?.id == eventId) lastCritical = null;
      notifyListeners();
    }
  }

  void clearCriticalBanner() {
    lastCritical = null;
    notifyListeners();
  }

  @override
  void dispose() {
    _ws.dispose();
    super.dispose();
  }
}
