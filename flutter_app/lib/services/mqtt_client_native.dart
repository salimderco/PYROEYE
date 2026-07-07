import 'package:mqtt_client/mqtt_client.dart';
import 'package:mqtt_client/mqtt_server_client.dart';

MqttClient buildMqttClient(String host, String clientId, int port) =>
    MqttServerClient.withPort(host, clientId, port);
