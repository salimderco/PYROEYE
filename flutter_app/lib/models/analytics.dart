class AnalyticsSummary {
  final int detectionsToday;
  final int personsToday;
  final int vehiclesToday;
  final int alertsToday;
  final int fireToday;
  final int smokeToday;
  final int criticalToday;
  final double avgFps;
  final int camerasOnline;
  final int camerasTotal;
  final List<TrendPoint> trend;
  final List<TrendPoint> criticalTrend;

  AnalyticsSummary({
    required this.detectionsToday,
    required this.personsToday,
    required this.vehiclesToday,
    required this.alertsToday,
    required this.avgFps,
    required this.camerasOnline,
    required this.camerasTotal,
    required this.trend,
    this.fireToday = 0,
    this.smokeToday = 0,
    this.criticalToday = 0,
    this.criticalTrend = const [],
  });

  static List<TrendPoint> _trend(dynamic v) =>
      (v as List?)
          ?.map((e) =>
              TrendPoint((e['hour'] as num).toInt(), (e['count'] as num).toInt()))
          .toList() ??
      const [];

  factory AnalyticsSummary.fromJson(Map<String, dynamic> j) => AnalyticsSummary(
        detectionsToday: (j['detections_today'] as num?)?.toInt() ?? 0,
        personsToday: (j['persons_today'] as num?)?.toInt() ?? 0,
        vehiclesToday: (j['vehicles_today'] as num?)?.toInt() ?? 0,
        alertsToday: (j['alerts_today'] as num?)?.toInt() ?? 0,
        fireToday: (j['fire_today'] as num?)?.toInt() ?? 0,
        smokeToday: (j['smoke_today'] as num?)?.toInt() ?? 0,
        criticalToday: (j['critical_today'] as num?)?.toInt() ?? 0,
        avgFps: (j['avg_fps'] as num?)?.toDouble() ?? 0,
        camerasOnline: (j['cameras_online'] as num?)?.toInt() ?? 0,
        camerasTotal: (j['cameras_total'] as num?)?.toInt() ?? 0,
        trend: _trend(j['trend']),
        criticalTrend: _trend(j['critical_trend']),
      );

  static AnalyticsSummary empty() => AnalyticsSummary(
        detectionsToday: 0, personsToday: 0, vehiclesToday: 0, alertsToday: 0,
        avgFps: 0, camerasOnline: 0, camerasTotal: 0, trend: const []);
}

class TrendPoint {
  final int hour;
  final int count;
  TrendPoint(this.hour, this.count);
}
