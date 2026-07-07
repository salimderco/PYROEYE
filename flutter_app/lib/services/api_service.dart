import 'dart:convert';

import 'package:http/http.dart' as http;

import '../config.dart';
import '../models/alert_event.dart';
import '../models/analytics.dart';
import '../models/camera.dart';
import 'auth_service.dart';

/// Thin REST client. All calls carry the JWT from AuthService.
/// Used for initial loads + actions; the live feed comes from MQTT (no polling).
class ApiService {
  final AuthService auth;
  ApiService(this.auth);

  // A hung endpoint must never freeze startup — bound every request.
  static const Duration _timeout = Duration(seconds: 12);

  Uri _u(String path, [Map<String, dynamic>? q]) =>
      Uri.parse('${AppConfig.backendBaseUrl}$path').replace(
        queryParameters: q?.map((k, v) => MapEntry(k, '$v')),
      );

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        ...auth.authHeader(),
      };

  // ---- Cameras ----
  Future<List<CameraModel>> getCameras() async {
    final r = await http.get(_u('/cameras'), headers: _headers).timeout(_timeout);
    if (r.statusCode != 200) return [];
    return (jsonDecode(r.body) as List)
        .map((e) => CameraModel.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<bool> createCamera(Map<String, dynamic> body) async {
    final r = await http.post(_u('/cameras'),
        headers: _headers, body: jsonEncode(body));
    return r.statusCode == 200;
  }

  Future<bool> updateCamera(int id, Map<String, dynamic> body) async {
    final r = await http.put(_u('/cameras/$id'),
        headers: _headers, body: jsonEncode(body));
    return r.statusCode == 200;
  }

  Future<bool> deleteCamera(int id) async {
    final r = await http.delete(_u('/cameras/$id'), headers: _headers);
    return r.statusCode == 200;
  }

  // ---- Events ----
  Future<List<AlertEvent>> getEvents({int limit = 50, String? objectType}) async {
    final r = await http.get(
        _u('/events', {'limit': limit, if (objectType != null) 'object_type': objectType}),
        headers: _headers).timeout(_timeout);
    if (r.statusCode != 200) return [];
    return (jsonDecode(r.body) as List)
        .map((e) => AlertEvent.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<bool> acknowledge(int eventId, String action, {String note = ''}) async {
    final r = await http.post(_u('/events/$eventId/ack'),
        headers: _headers, body: jsonEncode({'action': action, 'note': note}));
    return r.statusCode == 200;
  }

  // ---- Snapshots ----
  String snapshotUrl(int id) => '${AppConfig.backendBaseUrl}/snapshots/$id/image';

  Future<List<Map<String, dynamic>>> getSnapshots({int limit = 50}) async {
    final r = await http.get(_u('/snapshots', {'limit': limit}), headers: _headers);
    if (r.statusCode != 200) return [];
    return (jsonDecode(r.body) as List).cast<Map<String, dynamic>>();
  }

  // ---- Recordings ----
  Future<List<Map<String, dynamic>>> getRecordings({int? cameraId, String? mode}) async {
    final r = await http.get(
        _u('/recordings', {if (cameraId != null) 'camera_id': cameraId, if (mode != null) 'mode': mode}),
        headers: _headers);
    if (r.statusCode != 200) return [];
    return (jsonDecode(r.body) as List).cast<Map<String, dynamic>>();
  }

  String recordingUrl(int id) => '${AppConfig.backendBaseUrl}/recordings/$id/clip';

  // ---- Zones / Lines ----
  Future<List<Map<String, dynamic>>> getZones(int cameraId) async {
    final r = await http.get(_u('/zones', {'camera_id': cameraId}), headers: _headers);
    if (r.statusCode != 200) return [];
    return (jsonDecode(r.body) as List).cast<Map<String, dynamic>>();
  }

  Future<bool> createZone(Map<String, dynamic> body) async {
    final r = await http.post(_u('/zones'), headers: _headers, body: jsonEncode(body));
    return r.statusCode == 200;
  }

  Future<bool> deleteZone(int id) async {
    final r = await http.delete(_u('/zones/$id'), headers: _headers);
    return r.statusCode == 200;
  }

  // ---- Analytics ----
  Future<AnalyticsSummary> getAnalytics() async {
    final r = await http.get(_u('/analytics/summary'), headers: _headers).timeout(_timeout);
    if (r.statusCode != 200) return AnalyticsSummary.empty();
    return AnalyticsSummary.fromJson(jsonDecode(r.body) as Map<String, dynamic>);
  }

  // ---- Health ----
  Future<Map<String, dynamic>> getSystemHealth() async {
    final r = await http.get(_u('/health/system'), headers: _headers);
    if (r.statusCode != 200) return {'components': [], 'cameras_online': 0, 'cameras_total': 0};
    return jsonDecode(r.body) as Map<String, dynamic>;
  }

  // ---- Control ----
  Future<bool> setArmed(bool armed) async {
    final r = await http.post(_u('/arm', {'armed': armed}), headers: _headers);
    return r.statusCode == 200;
  }

  Future<bool> mute(bool muted) async {
    final r = await http.post(_u('/control/mute', {'muted': muted}), headers: _headers);
    return r.statusCode == 200;
  }

  Future<bool> testAlert(String pattern) async {
    final r = await http.post(_u('/control/test', {'pattern': pattern}), headers: _headers);
    return r.statusCode == 200;
  }

  Future<bool> startRecording(int cameraId, {int seconds = 20}) async {
    final r = await http.post(
        _u('/control/record', {'camera_id': cameraId, 'seconds': seconds}),
        headers: _headers);
    return r.statusCode == 200;
  }
}
