import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_webrtc/flutter_webrtc.dart';
import 'package:video_player/video_player.dart';

import '../config.dart';
import '../models/camera.dart';
import '../services/webrtc_player.dart';
import '../theme.dart';
import 'detection_overlay.dart';

enum _Mode { connecting, webrtc, hls, error }

/// Real working live video (Priority 1). Attempts WebRTC (WHEP) first for low
/// latency; on failure falls back to HLS. Auto-reconnects with backoff. Renders
/// the AI detection overlay on top when [aiOverlay] is true (Priority 2).
class LiveVideoView extends StatefulWidget {
  final CameraModel camera;
  final bool aiOverlay;
  final bool muted;
  final bool showControls; // small reconnect affordance
  const LiveVideoView({
    super.key,
    required this.camera,
    this.aiOverlay = false,
    this.muted = true,
    this.showControls = false,
  });

  @override
  State<LiveVideoView> createState() => _LiveVideoViewState();
}

class _LiveVideoViewState extends State<LiveVideoView> {
  _Mode _mode = _Mode.connecting;
  WebRtcPlayer? _webrtc;
  VideoPlayerController? _hls;
  Timer? _retryTimer;
  int _retries = 0;
  bool _disposed = false;

  @override
  void initState() {
    super.initState();
    _start();
  }

  // Stream path for this camera (backend default is cam<id>).
  String get _streamPath => widget.camera.streamPath.isNotEmpty
      ? widget.camera.streamPath
      : 'cam${widget.camera.id}';

  // Prefer URLs derived from the single app config (so streaming follows the
  // configured server host/ports); fall back to the backend-synthesized URL.
  String? get _whepUrl => AppConfig.serverHost.isNotEmpty
      ? AppConfig.webrtcWhepUrl(_streamPath)
      : widget.camera.webrtcUrl;
  String? get _hlsUrl => AppConfig.serverHost.isNotEmpty
      ? AppConfig.hlsPlaylistUrl(_streamPath)
      : widget.camera.hlsUrl;

  Future<void> _start() async {
    if (_disposed) return;
    setState(() => _mode = _Mode.connecting);
    final whep = _whepUrl;
    if (AppConfig.preferWebrtc && (whep?.isNotEmpty ?? false)) {
      await _startWebrtc(whep!);
    } else {
      await _startHls();
    }
  }

  Future<void> _startWebrtc(String url) async {
    await _teardownPlayers();
    final player = WebRtcPlayer();
    _webrtc = player;
    await player.initialize();
    player.onConnected = () {
      if (!_disposed) {
        _retries = 0;
        setState(() => _mode = _Mode.webrtc);
      }
    };
    player.onFailed = () {
      if (!_disposed && _mode != _Mode.hls) _startHls(); // fall back
    };
    await player.connect(url);
    // If WebRTC hasn't connected shortly, fall back to HLS.
    _retryTimer?.cancel();
    _retryTimer = Timer(const Duration(seconds: 6), () {
      if (!_disposed && _mode == _Mode.connecting) _startHls();
    });
  }

  Future<void> _startHls() async {
    await _teardownPlayers();
    final url = _hlsUrl;
    if (url == null || url.isEmpty) {
      debugPrint('[HLS] no hls_url for camera ${widget.camera.id}');
      _scheduleRetry();
      return;
    }
    debugPrint('[HLS] connecting url=$url host=${Uri.tryParse(url)?.host}');
    try {
      final vp = VideoPlayerController.networkUrl(Uri.parse(url));
      _hls = vp;
      await vp.initialize();
      await vp.setLooping(true);
      await vp.setVolume(widget.muted ? 0 : 1);
      await vp.play();
      vp.addListener(_hlsListener);
      if (!_disposed) {
        _retries = 0;
        setState(() => _mode = _Mode.hls);
        debugPrint('[HLS] playing camera ${widget.camera.id}');
      }
    } catch (e) {
      debugPrint('[HLS] init failed for $url: $e');
      _scheduleRetry();
    }
  }

  void _hlsListener() {
    final vp = _hls;
    if (vp == null) return;
    if (vp.value.hasError) _scheduleRetry();
  }

  void _scheduleRetry() {
    if (_disposed) return;
    setState(() => _mode = _Mode.error);
    _retries++;
    final delay = Duration(seconds: (_retries.clamp(1, 5)) * 2);
    _retryTimer?.cancel();
    _retryTimer = Timer(delay, _start);
  }

  Future<void> _teardownPlayers() async {
    _retryTimer?.cancel();
    await _webrtc?.dispose();
    _webrtc = null;
    _hls?.removeListener(_hlsListener);
    await _hls?.dispose();
    _hls = null;
  }

  @override
  void dispose() {
    _disposed = true;
    _teardownPlayers();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      color: Colors.black,
      child: Stack(
        fit: StackFit.expand,
        children: [
          _videoLayer(),
          if (widget.aiOverlay && (_mode == _Mode.webrtc || _mode == _Mode.hls))
            DetectionOverlay(cameraId: widget.camera.id),
          if (_mode == _Mode.connecting)
            const Center(child: CircularProgressIndicator(strokeWidth: 2)),
          if (_mode == _Mode.error) _errorLayer(),
          if (_mode == _Mode.webrtc || _mode == _Mode.hls)
            Positioned(
              top: 6, left: 6,
              child: _badge(_mode == _Mode.webrtc ? 'WebRTC' : 'HLS'),
            ),
        ],
      ),
    );
  }

  Widget _videoLayer() {
    if (_mode == _Mode.webrtc && _webrtc != null) {
      return RTCVideoView(
        _webrtc!.renderer,
        objectFit: RTCVideoViewObjectFit.RTCVideoViewObjectFitContain,
      );
    }
    if (_mode == _Mode.hls && _hls != null && _hls!.value.isInitialized) {
      return Center(
        child: AspectRatio(
          aspectRatio: _hls!.value.aspectRatio,
          child: VideoPlayer(_hls!),
        ),
      );
    }
    return const SizedBox.shrink();
  }

  Widget _errorLayer() {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.signal_wifi_connected_no_internet_4,
              color: AppTheme.danger, size: 36),
          const SizedBox(height: 6),
          const Text('Stream offline — retrying…',
              style: TextStyle(color: AppTheme.textMuted, fontSize: 12)),
          if (widget.showControls)
            TextButton(
              onPressed: () {
                _retries = 0;
                _start();
              },
              child: const Text('Retry now'),
            ),
        ],
      ),
    );
  }

  Widget _badge(String text) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
        decoration: BoxDecoration(
          color: Colors.black54,
          borderRadius: BorderRadius.circular(4),
        ),
        child: Text(text,
            style: const TextStyle(color: Colors.white70, fontSize: 9)),
      );
}
