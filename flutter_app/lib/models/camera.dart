class CameraModel {
  final int id;
  final String name;
  final String location;
  final String rtspUrl;
  final String streamPath;
  final bool enabled;
  final String status; // online|offline|unknown
  final double fps;
  final String? webrtcUrl;
  final String? hlsUrl;
  final String? rtspProxyUrl;
  final String? lastHeartbeat;
  final bool fireDetectionEnabled;
  final bool smokeDetectionEnabled;

  CameraModel({
    required this.id,
    required this.name,
    required this.location,
    required this.rtspUrl,
    required this.streamPath,
    required this.enabled,
    required this.status,
    required this.fps,
    this.webrtcUrl,
    this.hlsUrl,
    this.rtspProxyUrl,
    this.lastHeartbeat,
    this.fireDetectionEnabled = true,
    this.smokeDetectionEnabled = true,
  });

  bool get online => status == 'online';

  factory CameraModel.fromJson(Map<String, dynamic> j) => CameraModel(
        id: (j['id'] as num).toInt(),
        name: j['name'] as String? ?? 'Camera',
        location: j['location'] as String? ?? '',
        rtspUrl: j['rtsp_url'] as String? ?? '',
        streamPath: j['stream_path'] as String? ?? '',
        enabled: j['enabled'] as bool? ?? true,
        status: j['status'] as String? ?? 'unknown',
        fps: (j['fps'] as num?)?.toDouble() ?? 0,
        webrtcUrl: j['webrtc_url'] as String?,
        hlsUrl: j['hls_url'] as String?,
        rtspProxyUrl: j['rtsp_proxy_url'] as String?,
        lastHeartbeat: j['last_heartbeat'] as String?,
        fireDetectionEnabled: j['fire_detection_enabled'] as bool? ?? true,
        smokeDetectionEnabled: j['smoke_detection_enabled'] as bool? ?? true,
      );
}
