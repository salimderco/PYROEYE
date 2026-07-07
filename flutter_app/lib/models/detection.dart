/// A single live detection for the AI overlay (normalized coords 0..1).
class Detection {
  final int? trackId;
  final String type; // person|car|bus|truck|fire|smoke
  final double confidence;
  final bool critical;
  final double l, t, r, b; // normalized box

  Detection({
    required this.trackId,
    required this.type,
    required this.confidence,
    required this.l,
    required this.t,
    required this.r,
    required this.b,
    this.critical = false,
  });

  bool get isPerson => type == 'person';
  bool get isFire => type == 'fire';
  bool get isSmoke => type == 'smoke';
  bool get isCritical => critical || isFire || isSmoke;

  String get _typeLabel {
    switch (type) {
      case 'fire':
        return 'Fire';
      case 'smoke':
        return 'Smoke';
      case 'person':
        return 'Person';
      default:
        return 'Vehicle';
    }
  }

  String get label =>
      '$_typeLabel'
      '${trackId != null ? " #$trackId" : ""}'
      ' ${(confidence * 100).toStringAsFixed(0)}%';

  factory Detection.fromJson(Map<String, dynamic> j) {
    final box = (j['box'] as List?)?.map((e) => (e as num).toDouble()).toList() ??
        const [0.0, 0.0, 0.0, 0.0];
    return Detection(
      trackId: (j['track_id'] as num?)?.toInt(),
      type: j['type'] as String? ?? 'person',
      confidence: (j['conf'] as num?)?.toDouble() ?? 0,
      critical: j['critical'] as bool? ?? false,
      l: box[0], t: box[1], r: box[2], b: box[3],
    );
  }
}

/// All detections for one camera at a moment in time.
class DetectionFrame {
  final int cameraId;
  final List<Detection> detections;
  final DateTime received;
  DetectionFrame(this.cameraId, this.detections) : received = DateTime.now();

  bool get isStale =>
      DateTime.now().difference(received).inMilliseconds > 1500;
}
