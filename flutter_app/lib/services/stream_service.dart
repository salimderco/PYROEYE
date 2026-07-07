import '../models/camera.dart';

/// Resolves which stream URL to use for a camera, honoring the required
/// priority order: WebRTC (low latency) > HLS (fallback) > RTSP (internal).
///
/// The backend already synthesizes all three URLs in CameraModel; this picks
/// the best one the current platform can play.
enum StreamProtocol { webrtc, hls, rtsp }

class StreamChoice {
  final StreamProtocol protocol;
  final String url;
  StreamChoice(this.protocol, this.url);
}

class StreamService {
  /// On mobile, flutter_webrtc can play WHEP from MediaMTX's :8889/<path>.
  /// If WebRTC is unavailable, fall back to HLS, then RTSP.
  static StreamChoice resolve(CameraModel cam, {bool preferWebrtc = true}) {
    if (preferWebrtc && (cam.webrtcUrl?.isNotEmpty ?? false)) {
      return StreamChoice(StreamProtocol.webrtc, cam.webrtcUrl!);
    }
    if (cam.hlsUrl?.isNotEmpty ?? false) {
      return StreamChoice(StreamProtocol.hls, cam.hlsUrl!);
    }
    return StreamChoice(StreamProtocol.rtsp, cam.rtspProxyUrl ?? cam.rtspUrl);
  }

  /// MediaMTX WHEP endpoint for a path (used by flutter_webrtc).
  static String whepUrl(CameraModel cam) =>
      cam.webrtcUrl ?? '';
}
