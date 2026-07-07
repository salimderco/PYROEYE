import 'package:mqtt_client/mqtt_client.dart';
import 'mqtt_client_native.dart'
    if (dart.library.html) 'mqtt_client_web.dart';

MqttClient createMqttClient(String host, String clientId, int port) =>
    buildMqttClient(host, clientId, port);
