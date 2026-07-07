/// A fire-safety event from /firesafety/events or the /ws/firesafety stream.
class FireSafetyEvent {
  final int id;
  final String source;     // ai | flame | gas | heat | manual
  final String kind;       // fire | smoke | flame | gas | heat
  final String severity;   // critical | warning
  final int? cameraId;
  final String? sensorUid;
  final double confidence;
  final double? value;
  final String message;
  final String timestamp;
  final bool acknowledged;
  final String? snapshotUrl; // relative path on the backend

  const FireSafetyEvent({
    required this.id,
    required this.source,
    required this.kind,
    required this.severity,
    required this.confidence,
    required this.message,
    required this.timestamp,
    required this.acknowledged,
    this.cameraId,
    this.sensorUid,
    this.value,
    this.snapshotUrl,
  });

  bool get isCritical => severity == 'critical';
  bool get isFire => kind == 'fire';
  bool get isSmoke => kind == 'smoke';
  bool get isFlame => kind == 'flame';
  bool get isGas => kind == 'gas';
  bool get isHeat => kind == 'heat';

  factory FireSafetyEvent.fromJson(Map<String, dynamic> j) => FireSafetyEvent(
        id: (j['id'] as num?)?.toInt() ?? 0,
        source: j['source'] as String? ?? 'ai',
        kind: j['kind'] as String? ?? 'fire',
        severity: j['severity'] as String? ?? 'critical',
        cameraId: (j['camera_id'] as num?)?.toInt(),
        sensorUid: j['sensor_uid'] as String?,
        confidence: (j['confidence'] as num?)?.toDouble() ?? 1.0,
        value: (j['value'] as num?)?.toDouble(),
        message: j['message'] as String? ?? '',
        timestamp: j['timestamp'] as String? ?? '',
        acknowledged: j['acknowledged'] as bool? ?? false,
        snapshotUrl: j['snapshot_url'] as String?,
      );

  FireSafetyEvent copyWith({bool? acknowledged}) => FireSafetyEvent(
        id: id,
        source: source,
        kind: kind,
        severity: severity,
        cameraId: cameraId,
        sensorUid: sensorUid,
        confidence: confidence,
        value: value,
        message: message,
        timestamp: timestamp,
        acknowledged: acknowledged ?? this.acknowledged,
        snapshotUrl: snapshotUrl,
      );
}

/// Rollup counters from /firesafety/summary.
class FireSafetySummary {
  final int fireToday;
  final int smokeToday;
  final int flameToday;
  final int gasToday;
  final int criticalToday;
  final int unacknowledged;
  final int sensorsTotal;
  final int sensorsOnline;

  const FireSafetySummary({
    this.fireToday = 0,
    this.smokeToday = 0,
    this.flameToday = 0,
    this.gasToday = 0,
    this.criticalToday = 0,
    this.unacknowledged = 0,
    this.sensorsTotal = 0,
    this.sensorsOnline = 0,
  });

  factory FireSafetySummary.empty() => const FireSafetySummary();

  factory FireSafetySummary.fromJson(Map<String, dynamic> j) => FireSafetySummary(
        fireToday: (j['fire_today'] as num?)?.toInt() ?? 0,
        smokeToday: (j['smoke_today'] as num?)?.toInt() ?? 0,
        flameToday: (j['flame_today'] as num?)?.toInt() ?? 0,
        gasToday: (j['gas_today'] as num?)?.toInt() ?? 0,
        criticalToday: (j['critical_today'] as num?)?.toInt() ?? 0,
        unacknowledged: (j['unacknowledged'] as num?)?.toInt() ?? 0,
        sensorsTotal: (j['sensors_total'] as num?)?.toInt() ?? 0,
        sensorsOnline: (j['sensors_online'] as num?)?.toInt() ?? 0,
      );
}
