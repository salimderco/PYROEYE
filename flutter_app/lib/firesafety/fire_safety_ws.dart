import 'dart:async';
import 'dart:convert';

import 'package:web_socket_channel/web_socket_channel.dart';

import '../config.dart';
import 'models/fire_safety_event.dart';
import 'models/sensor.dart';

/// Connects to the backend /ws/firesafety WebSocket — the dedicated real-time
/// channel for the Fire Safety subsystem. Fully separate from the surveillance
/// /ws/events socket. Auto-reconnects.
///
/// Envelope: {"channel": "...", "data": {...}}
class FireSafetyWsService {
  WebSocketChannel? _channel;
  Timer? _reconnectTimer;
  bool _disposed = false;

  void Function(SensorModel)? onSensor;
  void Function(String uid, bool online)? onSensorHealth;
  void Function(FireSafetyEvent)? onFireEvent;
  void Function(bool)? onConnectionChange;

  void start() => _connect();

  void _connect() {
    if (_disposed) return;
    try {
      _channel = WebSocketChannel.connect(Uri.parse(AppConfig.firesafetyWsUrl));
      _channel!.stream.listen(
        _onMessage,
        onError: (_) => _reconnect(),
        onDone: _reconnect,
        cancelOnError: true,
      );
      onConnectionChange?.call(true);
    } catch (_) {
      _reconnect();
    }
  }

  void _onMessage(dynamic raw) {
    try {
      final msg = jsonDecode(raw as String) as Map<String, dynamic>;
      final channel = msg['channel'] as String?;
      final data = msg['data'] as Map<String, dynamic>?;
      if (data == null) return;
      switch (channel) {
        case 'sensor':
          onSensor?.call(SensorModel.fromJson(data));
          break;
        case 'sensor_health':
          onSensorHealth?.call(
              data['sensor_uid'] as String? ?? '', data['online'] as bool? ?? false);
          break;
        case 'fire_event':
          onFireEvent?.call(FireSafetyEvent.fromJson(data));
          break;
      }
    } catch (_) {}
  }

  void _reconnect() {
    if (_disposed) return;
    onConnectionChange?.call(false);
    _channel = null;
    _reconnectTimer?.cancel();
    _reconnectTimer = Timer(const Duration(seconds: 4), _connect);
  }

  void dispose() {
    _disposed = true;
    _reconnectTimer?.cancel();
    _channel?.sink.close();
  }
}
