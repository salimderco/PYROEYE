/// A detection / analytics alert event (V2: adds track_id, zone/line, ack).
class AlertEvent {
  final int? id;
  final String eventType;
  final String objectType;
  final double confidence;
  final int cameraId;
  final int? trackId;
  final int? zoneId;
  final int? lineId;
  final String? direction;
  final String timestamp;
  final List<int> boundingBox;
  final bool acknowledged;
  final bool falsePositive;
  final bool critical;
  final int? snapshotId;

  AlertEvent({
    this.id,
    required this.eventType,
    required this.objectType,
    required this.confidence,
    required this.cameraId,
    this.trackId,
    this.zoneId,
    this.lineId,
    this.direction,
    required this.timestamp,
    required this.boundingBox,
    this.acknowledged = false,
    this.falsePositive = false,
    this.critical = false,
    this.snapshotId,
  });

  bool get isPerson => objectType == 'person';
  bool get isIntrusion => eventType == 'INTRUSION_ALERT';
  bool get isFire => objectType == 'fire' || eventType == 'FIRE_DETECTED';
  bool get isSmoke => objectType == 'smoke' || eventType == 'SMOKE_DETECTED';
  // Critical = explicitly flagged by the backend OR a fire/smoke event.
  bool get isCritical => critical || isFire || isSmoke;

  factory AlertEvent.fromJson(Map<String, dynamic> j) => AlertEvent(
        id: j['id'] as int?,
        eventType: j['event_type'] as String? ?? 'UNKNOWN',
        objectType: j['object_type'] as String? ?? 'unknown',
        confidence: (j['confidence'] as num?)?.toDouble() ?? 0,
        cameraId: (j['camera_id'] as num?)?.toInt() ?? 0,
        trackId: (j['track_id'] as num?)?.toInt(),
        zoneId: (j['zone_id'] as num?)?.toInt(),
        lineId: (j['line_id'] as num?)?.toInt(),
        direction: j['direction'] as String?,
        timestamp: j['timestamp'] as String? ?? '',
        boundingBox: (j['bounding_box'] as List?)
                ?.map((e) => (e as num).toInt())
                .toList() ??
            const [0, 0, 0, 0],
        acknowledged: j['acknowledged'] as bool? ?? false,
        falsePositive: j['false_positive'] as bool? ?? false,
        critical: j['critical'] as bool? ?? false,
        snapshotId: (j['snapshot_id'] as num?)?.toInt(),
      );
}
