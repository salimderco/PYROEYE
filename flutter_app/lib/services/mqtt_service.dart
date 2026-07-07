import 'dart:async';
import 'dart:convert';

import 'package:mqtt_client/mqtt_client.dart';

import '../config.dart';
import '../models/alert_event.dart';
import '../models/detection.dart';
import 'mqtt_client_factory.dart';

/// Live event transport (Priority 1). The app subscribes to MQTT and pushes
/// updates into AppState via callbacks. There is NO polling and NO manual
/// refresh — events surface the instant they are published.
class MqttService {
  MqttClient? _client;
  bool _connected = false;
  Timer? _reconnectTimer;

  void Function(AlertEvent event)? onAlert;
  void Function(int cameraId, bool online, double fps)? onCameraStatus;
  void Function(String component, bool online)? onSystemStatus;
  void Function(bool connected)? onConnectionChange;
  void Function(int cameraId, List<Detection> dets)? onDetections;

  bool get connected => _connected;

  Future<void> connect() async {
    final clientId =
        'flutter_${DateTime.now().millisecondsSinceEpoch}';
    final c = createMqttClient(
        AppConfig.mqttHost, clientId, AppConfig.mqttPort);
    c.keepAlivePeriod = 30;
    c.autoReconnect = true;
    // Fail fast on an unreachable broker instead of hanging the socket; the
    // scheduled reconnect then keeps retrying in the background.
    c.connectTimeoutPeriod = 5000;
    c.onConnected = _onConnected;
    c.onDisconnected = _onDisconnected;
    c.logging(on: false);

    final connMsg = MqttConnectMessage()
        .withClientIdentifier(clientId)
        .startClean();
    if (AppConfig.mqttUsername.isNotEmpty) {
      connMsg.authenticateAs(AppConfig.mqttUsername, AppConfig.mqttPassword);
    }
    c.connectionMessage = connMsg;
    _client = c;

    try {
      await c.connect();
    } catch (_) {
      _scheduleReconnect();
      return;
    }
    _client!.updates?.listen(_onMessage);
  }

  void _onConnected() {
    _connected = true;
    onConnectionChange?.call(true);
    final c = _client!;
    for (final t in AppConfig.alertTopics) {
      c.subscribe(t, MqttQos.atLeastOnce);
    }
    c.subscribe(AppConfig.cameraStatusTopicWildcard, MqttQos.atLeastOnce);
    c.subscribe(AppConfig.systemStatusTopic, MqttQos.atLeastOnce);
    // Overlay feed is high-frequency + disposable -> QoS 0.
    c.subscribe(AppConfig.detectionsTopicWildcard, MqttQos.atMostOnce);
  }

  void _onDisconnected() {
    _connected = false;
    onConnectionChange?.call(false);
    _scheduleReconnect();
  }

  void _scheduleReconnect() {
    _reconnectTimer?.cancel();
    _reconnectTimer = Timer(const Duration(seconds: 3), () {
      if (!_connected) connect();
    });
  }

  void _onMessage(List<MqttReceivedMessage<MqttMessage>> batch) {
    for (final m in batch) {
      final topic = m.topic;
      final payload = m.payload as MqttPublishMessage;
      final text =
          MqttPublishPayload.bytesToStringAsString(payload.payload.message);
      Map<String, dynamic> data;
      try {
        data = jsonDecode(text) as Map<String, dynamic>;
      } catch (_) {
        continue;
      }
      _route(topic, data);
    }
  }

  void _route(String topic, Map<String, dynamic> data) {
    if (topic.startsWith('detections/')) {
      final id = (data['camera_id'] as num?)?.toInt() ?? 0;
      final dets = (data['dets'] as List?)
              ?.map((e) => Detection.fromJson(e as Map<String, dynamic>))
              .toList() ??
          const <Detection>[];
      onDetections?.call(id, dets);
    } else if (topic.startsWith('alert/')) {
      onAlert?.call(AlertEvent.fromJson(data));
    } else if (topic.startsWith('camera/status')) {
      final id = (data['camera_id'] as num?)?.toInt() ?? 0;
      onCameraStatus?.call(
        id,
        data['online'] as bool? ?? false,
        (data['fps'] as num?)?.toDouble() ?? 0,
      );
    } else if (topic == AppConfig.systemStatusTopic) {
      onSystemStatus?.call(
        data['component'] as String? ?? 'unknown',
        data['online'] as bool? ?? true,
      );
    }
  }

  void dispose() {
    _reconnectTimer?.cancel();
    _client?.disconnect();
    _connected = false;
  }
}
