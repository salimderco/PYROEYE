import 'package:mqtt_client/mqtt_client.dart';
import 'package:mqtt_client/mqtt_browser_client.dart';

// Web MQTT connects via WebSocket on port 9001 (Mosquitto WebSocket listener).
MqttClient buildMqttClient(String host, String clientId, int port) =>
    MqttBrowserClient('ws://$host:9001/mqtt', clientId);
