// PyroEye brand smoke test — verifies the core brand widgets build without
// throwing. Kept dependency-light (no backend / no network) so it runs in CI.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:surveillance_v2/widgets/brand/pyro_logo.dart';

void main() {
  testWidgets('PyroEye logo lockup renders without error', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: Center(child: PyroLockup(tagline: true)),
        ),
      ),
    );

    expect(find.byType(PyroLockup), findsOneWidget);
    expect(find.byType(PyroLogo), findsOneWidget);
    expect(find.byType(PyroWordmark), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('PyroBadge renders the inverse mark', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(body: Center(child: PyroBadge())),
      ),
    );

    expect(find.byType(PyroBadge), findsOneWidget);
    expect(find.byType(PyroLogo), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
