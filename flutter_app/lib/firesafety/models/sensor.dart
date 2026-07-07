/// An environmental sensor's latest values + health, from /sensors.
class SensorModel {
  final String sensorUid;
  final String kind;
  final String name;
  final String location;
  final bool online;
  final String? lastSeen;
  final double? temperature;
  final double? humidity;
  final bool? flame;
  final double? gas;

  const SensorModel({
    required this.sensorUid,
    required this.kind,
    required this.name,
    required this.location,
    required this.online,
    this.lastSeen,
    this.temperature,
    this.humidity,
    this.flame,
    this.gas,
  });

  bool get hasTemperature => temperature != null;
  bool get hasHumidity => humidity != null;
  bool get hasFlame => flame != null;
  bool get hasGas => gas != null;

  factory SensorModel.fromJson(Map<String, dynamic> j) => SensorModel(
        sensorUid: j['sensor_uid'] as String? ?? 'unknown',
        kind: j['kind'] as String? ?? 'environmental',
        name: j['name'] as String? ?? (j['sensor_uid'] as String? ?? 'Sensor'),
        location: j['location'] as String? ?? '',
        online: j['online'] as bool? ?? false,
        lastSeen: j['last_seen'] as String?,
        temperature: (j['temperature'] as num?)?.toDouble(),
        humidity: (j['humidity'] as num?)?.toDouble(),
        flame: j['flame'] as bool?,
        gas: (j['gas'] as num?)?.toDouble(),
      );

  SensorModel copyWith({
    String? name,
    String? location,
    bool? online,
    String? lastSeen,
    double? temperature,
    double? humidity,
    bool? flame,
    double? gas,
  }) =>
      SensorModel(
        sensorUid: sensorUid,
        kind: kind,
        name: name ?? this.name,
        location: location ?? this.location,
        online: online ?? this.online,
        lastSeen: lastSeen ?? this.lastSeen,
        temperature: temperature ?? this.temperature,
        humidity: humidity ?? this.humidity,
        flame: flame ?? this.flame,
        gas: gas ?? this.gas,
      );
}

/// A single historical reading row, from /sensors/{uid}/history.
class SensorReadingPoint {
  final String timestamp;
  final double? temperature;
  final double? humidity;
  final bool? flame;
  final double? gas;

  const SensorReadingPoint({
    required this.timestamp,
    this.temperature,
    this.humidity,
    this.flame,
    this.gas,
  });

  factory SensorReadingPoint.fromJson(Map<String, dynamic> j) =>
      SensorReadingPoint(
        timestamp: j['timestamp'] as String? ?? '',
        temperature: (j['temperature'] as num?)?.toDouble(),
        humidity: (j['humidity'] as num?)?.toDouble(),
        flame: j['flame'] as bool?,
        gas: (j['gas'] as num?)?.toDouble(),
      );
}
