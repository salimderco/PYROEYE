import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_webrtc/flutter_webrtc.dart';
import 'package:http/http.dart' as http;

/// WebRTC player that negotiates with MediaMTX over WHEP (WebRTC-HTTP Egress
/// Protocol). MediaMTX exposes WHEP at `http://<host>:8889/<path>/whep`.
///
/// Flow: create a recvonly PeerConnection, generate an SDP offer, wait for ICE
/// gathering, POST the offer to the WHEP endpoint, apply the SDP answer. The
/// resulting MediaStream is attached to [renderer] for an RTCVideoView.
class WebRtcPlayer {
  final RTCVideoRenderer renderer = RTCVideoRenderer();
  RTCPeerConnection? _pc;
  bool _disposed = false;

  void Function()? onConnected;
  void Function()? onFailed;

  Future<void> initialize() async {
    await renderer.initialize();
  }

  /// [baseWebrtcUrl] is the camera's webrtc_url, e.g. http://host:8889/cam1
  Future<void> connect(String baseWebrtcUrl) async {
    final whep = '${baseWebrtcUrl.replaceAll(RegExp(r"/$"), "")}/whep';
    // Log the exact endpoint. A malformed host (stray/invisible chars) is the
    // most common silent failure; printing the parsed Uri host makes it obvious.
    debugPrint('[WebRTC] connecting WHEP=$whep host=${Uri.tryParse(whep)?.host}');
    try {
      final pc = await createPeerConnection({
        'iceServers': [
          {'urls': 'stun:stun.l.google.com:19302'},
        ],
        'sdpSemantics': 'unified-plan',
      });
      _pc = pc;

      pc.onTrack = (RTCTrackEvent e) {
        if (e.streams.isNotEmpty) {
          renderer.srcObject = e.streams[0];
        }
      };
      pc.onConnectionState = (s) {
        if (s == RTCPeerConnectionState.RTCPeerConnectionStateConnected) {
          onConnected?.call();
        } else if (s == RTCPeerConnectionState.RTCPeerConnectionStateFailed ||
            s == RTCPeerConnectionState.RTCPeerConnectionStateClosed) {
          onFailed?.call();
        }
      };

      await pc.addTransceiver(
        kind: RTCRtpMediaType.RTCRtpMediaTypeVideo,
        init: RTCRtpTransceiverInit(direction: TransceiverDirection.RecvOnly),
      );
      // On web, Chrome blocks autoplay when the MediaStream has audio tracks.
      // Skipping audio on web allows the video to play without user interaction.
      if (!kIsWeb) {
        await pc.addTransceiver(
          kind: RTCRtpMediaType.RTCRtpMediaTypeAudio,
          init: RTCRtpTransceiverInit(direction: TransceiverDirection.RecvOnly),
        );
      }

      final offer = await pc.createOffer();
      await pc.setLocalDescription(offer);
      final localSdp = await _gatheredSdp(pc, offer);

      final resp = await http
          .post(
            Uri.parse(whep),
            headers: {'Content-Type': 'application/sdp'},
            body: localSdp,
          )
          .timeout(const Duration(seconds: 8));

      if (_disposed) return;
      if (resp.statusCode != 201 && resp.statusCode != 200) {
        debugPrint('[WebRTC] WHEP POST failed: HTTP ${resp.statusCode} '
            '${resp.body.isNotEmpty ? resp.body : ""}');
        onFailed?.call();
        return;
      }
      await pc.setRemoteDescription(
        RTCSessionDescription(resp.body, 'answer'),
      );
      debugPrint('[WebRTC] WHEP negotiated OK for $whep');
    } catch (e) {
      debugPrint('[WebRTC] connect error for $whep: $e');
      if (!_disposed) onFailed?.call();
    }
  }

  /// Wait (briefly) for ICE gathering to finish so the offer carries candidates;
  /// MediaMTX accepts a full (non-trickle) offer.
  Future<String> _gatheredSdp(
      RTCPeerConnection pc, RTCSessionDescription offer) async {
    final completer = Completer<void>();
    if (pc.iceGatheringState ==
        RTCIceGatheringState.RTCIceGatheringStateComplete) {
      completer.complete();
    } else {
      pc.onIceGatheringState = (state) {
        if (state == RTCIceGatheringState.RTCIceGatheringStateComplete &&
            !completer.isCompleted) {
          completer.complete();
        }
      };
      // Don't wait forever — most candidates arrive within ~1s on LAN.
      Timer(const Duration(milliseconds: 1200), () {
        if (!completer.isCompleted) completer.complete();
      });
    }
    await completer.future;
    final local = await pc.getLocalDescription();
    return local?.sdp ?? offer.sdp ?? '';
  }

  Future<void> dispose() async {
    _disposed = true;
    try {
      await _pc?.close();
    } catch (_) {}
    _pc = null;
    try {
      renderer.srcObject = null;
      await renderer.dispose();
    } catch (_) {}
  }
}
