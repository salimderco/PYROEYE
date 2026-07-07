import 'dart:async';
import 'dart:convert';

import 'package:web_socket_channel/web_socket_channel.dart';

import '../config.dart';
import '../models/alert_event.dart';

/// Connects to the backend /ws/events WebSocket and fires [onAlert] for every
/// event the backend broadcasts. Used as the primary real-time channel on web
/// (where MQTT over TCP is unavailable) and as a supplementary channel elsewhere.
class BackendWsService {
  WebSocketChannel? _channel;
  Timer? _reconnectTimer;
  bool _disposed = false;

  void Function(AlertEvent)? onAlert;
  void Function(bool)? onConnectionChange;

  void start() => _connect();

  void _connect() {
    if (_disposed) return;
    try {
      final uri = Uri.parse(AppConfig.wsUrl);
      _channel = WebSocketChannel.connect(uri);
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
      final data = jsonDecode(raw as String) as Map<String, dynamic>;
      final eventType = data['event_type'] as String? ?? '';
      if (eventType.isNotEmpty) {
        onAlert?.call(AlertEvent.fromJson(data));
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
