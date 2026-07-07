import 'dart:convert';

import 'package:http/http.dart' as http;

import '../config.dart';
import '../services/auth_service.dart';
import 'models/fire_safety_event.dart';
import 'models/sensor.dart';

/// REST client for the isolated Fire Safety subsystem. Shares the app's JWT
/// (same AuthService instance) so it is authorized exactly like the rest of the
/// app. Completely separate from the core ApiService.
class FireSafetyApi {
  final AuthService auth;
  FireSafetyApi(this.auth);

  static const Duration _timeout = Duration(seconds: 12);

  Uri _u(String path, [Map<String, dynamic>? q]) =>
      Uri.parse('${AppConfig.backendBaseUrl}$path').replace(
        queryParameters: q?.map((k, v) => MapEntry(k, '$v')),
      );

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        ...auth.authHeader(),
      };

  // ---- Sensors ----
  Future<List<SensorModel>> getSensors() async {
    final r = await http.get(_u('/sensors'), headers: _headers).timeout(_timeout);
    if (r.statusCode != 200) return [];
    return (jsonDecode(r.body) as List)
        .map((e) => SensorModel.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<List<SensorReadingPoint>> getHistory(String uid, {int limit = 100}) async {
    final r = await http.get(
        _u('/sensors/$uid/history', {'limit': limit}), headers: _headers);
    if (r.statusCode != 200) return [];
    return (jsonDecode(r.body) as List)
        .map((e) => SensorReadingPoint.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  // ---- Fire-safety events ----
  Future<List<FireSafetyEvent>> getEvents({int limit = 50, String? kind}) async {
    final r = await http.get(
        _u('/firesafety/events', {'limit': limit, if (kind != null) 'kind': kind}),
        headers: _headers).timeout(_timeout);
    if (r.statusCode != 200) return [];
    return (jsonDecode(r.body) as List)
        .map((e) => FireSafetyEvent.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<bool> acknowledge(int eventId, {String note = ''}) async {
    final r = await http.post(_u('/firesafety/events/$eventId/ack'),
        headers: _headers, body: jsonEncode({'note': note}));
    return r.statusCode == 200;
  }

  Future<FireSafetySummary> getSummary() async {
    final r = await http.get(_u('/firesafety/summary'), headers: _headers).timeout(_timeout);
    if (r.statusCode != 200) return FireSafetySummary.empty();
    return FireSafetySummary.fromJson(jsonDecode(r.body) as Map<String, dynamic>);
  }

  String snapshotUrl(int eventId) =>
      '${AppConfig.backendBaseUrl}/firesafety/events/$eventId/snapshot';
}
