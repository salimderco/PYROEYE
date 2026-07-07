import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';

/// ============================================================================
/// PyroEye design system.
///
/// Built directly from the official PyroEye Brand Identity System
/// (PyroEye Logo.dc.html): an AI-powered fire & smoke detection platform —
/// "an eye that never blinks fused with a flame."
///
/// [AppColors] holds the brand-named palette. [AppTheme] exposes the same
/// values under the semantic names the whole app already uses (so every screen
/// re-skins automatically) plus a fully-configured light [ThemeData] with the
/// brand type system (Plus Jakarta Sans · Space Grotesk · IBM Plex Mono).
/// ============================================================================
class AppColors {
  // ---- Core brand palette (from "04 — Palette") ----
  static const Color royal = Color(0xFF16308C); // Royal Blue — primary deep
  static const Color royalLight = Color(0xFF1E40AF); // app-icon gradient top
  static const Color azure = Color(0xFF2B5BD7); // Azure — primary bright
  static const Color flame = Color(0xFFF97316); // Flame — accent
  static const Color flameDeep = Color(0xFFEA580C); // flame gradient end
  static const Color ember = Color(0xFFFBBF24); // Ember — accent light
  static const Color mist = Color(0xFFEEF0F4); // Mist — app background

  // ---- Neutrals ----
  static const Color ink = Color(0xFF0F172A); // primary text
  static const Color slate = Color(0xFF475569); // secondary text
  static const Color muted = Color(0xFF94A3B8); // muted / labels
  static const Color line = Color(0xFFD5DAE2); // hairline border
  static const Color white = Color(0xFFFFFFFF);
}

class AppTheme {
  // ---- Page background ----
  static const Color bg = AppColors.mist;          // #EEF0F4 Mist
  static const Color bgAlt = Color(0xFFE7EAF0);    // nav / banded background

  // ---- Card / surface ----
  static const Color surface = AppColors.white;    // white cards
  static const Color surfaceAlt = Color(0xFFF5F7FA); // hover / secondary
  static const Color surfaceHi = Color(0xFFE2E6EE);  // raised chips, tracks

  // ---- Borders ----
  static const Color border = AppColors.line;        // #D5DAE2
  static const Color borderStrong = Color(0xFFC2C9D6);

  // ---- Brand / accent (primary = Azure, deep = Royal) ----
  static const Color accent = AppColors.azure;       // #2B5BD7
  static const Color accentAlt = Color(0xFF4F7BE8);
  static const Color accentDeep = AppColors.royal;   // #16308C

  // ---- Semantic ----
  static const Color danger = Color(0xFFDC2626);
  static const Color warning = Color(0xFFD97706);
  static const Color ok = Color(0xFF16A34A);
  static const Color info = AppColors.azure;

  // ---- Critical events (brand-aligned) ----
  static const Color fire = AppColors.flame;   // #F97316
  static const Color smoke = Color(0xFF64748B);

  // ---- Text ----
  static const Color textPrimary = AppColors.ink;       // #0F172A
  static const Color textSecondary = Color(0xFF334155);
  static const Color textMuted = AppColors.muted;       // #94A3B8

  // ---- Gradients ----
  static const LinearGradient accentGradient = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [AppColors.azure, AppColors.royal],
  );
  static const LinearGradient brandGradient = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [AppColors.royalLight, AppColors.royal],
  );
  static const LinearGradient fireGradient = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [AppColors.ember, AppColors.flame, AppColors.flameDeep],
  );
  static const LinearGradient bgGradient = LinearGradient(
    begin: Alignment.topCenter,
    end: Alignment.bottomCenter,
    colors: [AppColors.white, AppColors.mist],
  );

  /// Soft card shadow — subtle on light surfaces (brand card spec).
  static List<BoxShadow> shadow({double y = 1, double blur = 3, double a = 0.08}) =>
      [
        BoxShadow(color: const Color(0xFF0F172A).withValues(alpha: a), blurRadius: blur, offset: Offset(0, y)),
        BoxShadow(color: const Color(0xFF0F172A).withValues(alpha: a * 0.5), blurRadius: blur * 8, offset: Offset(0, y * 8)),
      ];

  /// Elevated shadow — modals, login card, FABs.
  static List<BoxShadow> shadowMd({double y = 10, double blur = 28, double a = 0.12}) =>
      [BoxShadow(color: AppColors.royal.withValues(alpha: a), blurRadius: blur, offset: Offset(0, y))];

  /// Tinted background for a semantic color.
  static Color tint(Color c, [double a = 0.12]) => c.withValues(alpha: a);

  /// IBM Plex Mono — brand label / eyebrow style (uppercase, tracked).
  static TextStyle mono({
    double fontSize = 11,
    Color color = AppColors.muted,
    FontWeight weight = FontWeight.w500,
    double letterSpacing = 1.2,
  }) =>
      GoogleFonts.ibmPlexMono(
        fontSize: fontSize,
        color: color,
        fontWeight: weight,
        letterSpacing: letterSpacing,
      );

  static ThemeData build() {
    final base = ThemeData.light(useMaterial3: true);
    final scheme = base.colorScheme.copyWith(
      primary: accent,
      onPrimary: Colors.white,
      secondary: fire,
      onSecondary: Colors.white,
      surface: surface,
      onSurface: textPrimary,
      error: danger,
      outline: border,
    );

    final text = _textTheme(base.textTheme);

    return base.copyWith(
      scaffoldBackgroundColor: bg,
      colorScheme: scheme,
      textTheme: text,
      primaryTextTheme: text,
      canvasColor: surface,
      cardColor: surface,
      dividerColor: border,
      splashFactory: InkRipple.splashFactory,
      visualDensity: VisualDensity.standard,

      appBarTheme: AppBarTheme(
        backgroundColor: surface,
        surfaceTintColor: Colors.transparent,
        foregroundColor: textPrimary,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        titleTextStyle: GoogleFonts.spaceGrotesk(
          color: textPrimary, fontSize: 20, fontWeight: FontWeight.w700, letterSpacing: -0.3),
        systemOverlayStyle: SystemUiOverlayStyle.dark,
      ),

      cardTheme: CardThemeData(
        color: surface,
        elevation: 0,
        margin: EdgeInsets.zero,
        clipBehavior: Clip.antiAlias,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.lg),
          side: const BorderSide(color: border),
        ),
      ),

      dividerTheme: const DividerThemeData(color: border, thickness: 1, space: 1),

      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: accent,
          foregroundColor: Colors.white,
          minimumSize: const Size(0, 48),
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
          textStyle: GoogleFonts.plusJakartaSans(fontWeight: FontWeight.w700, fontSize: 14, letterSpacing: 0.1),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: textPrimary,
          minimumSize: const Size(0, 48),
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
          side: const BorderSide(color: borderStrong),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
          textStyle: GoogleFonts.plusJakartaSans(fontWeight: FontWeight.w700, fontSize: 14),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: accent,
          textStyle: GoogleFonts.plusJakartaSans(fontWeight: FontWeight.w700, fontSize: 14),
        ),
      ),
      iconButtonTheme: IconButtonThemeData(
        style: IconButton.styleFrom(foregroundColor: textSecondary),
      ),

      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: surfaceAlt,
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
        hintStyle: const TextStyle(color: textMuted, fontSize: 14),
        labelStyle: const TextStyle(color: textSecondary, fontSize: 14),
        floatingLabelStyle: const TextStyle(color: accent, fontSize: 12),
        prefixIconColor: textMuted,
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(AppRadius.md),
          borderSide: const BorderSide(color: border),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(AppRadius.md),
          borderSide: const BorderSide(color: accent, width: 1.8),
        ),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(AppRadius.md),
          borderSide: const BorderSide(color: border),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(AppRadius.md),
          borderSide: const BorderSide(color: danger),
        ),
      ),

      chipTheme: ChipThemeData(
        backgroundColor: surfaceAlt,
        selectedColor: tint(accent, 0.12),
        side: const BorderSide(color: border),
        labelStyle: GoogleFonts.plusJakartaSans(color: textSecondary, fontSize: 13, fontWeight: FontWeight.w600),
        secondaryLabelStyle: GoogleFonts.plusJakartaSans(color: accent, fontSize: 13, fontWeight: FontWeight.w600),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.pill)),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        showCheckmark: false,
      ),

      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: surface,
        indicatorColor: tint(accent, 0.12),
        elevation: 0,
        height: 68,
        surfaceTintColor: Colors.transparent,
        labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
        iconTheme: WidgetStateProperty.resolveWith((s) => IconThemeData(
            color: s.contains(WidgetState.selected) ? accent : textMuted, size: 24)),
        labelTextStyle: WidgetStateProperty.resolveWith((s) => GoogleFonts.plusJakartaSans(
            color: s.contains(WidgetState.selected) ? accent : textMuted,
            fontSize: 11.5,
            fontWeight: s.contains(WidgetState.selected) ? FontWeight.w700 : FontWeight.w500)),
      ),

      dialogTheme: DialogThemeData(
        backgroundColor: surface,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.xl),
          side: const BorderSide(color: border),
        ),
        elevation: 12,
        titleTextStyle: GoogleFonts.spaceGrotesk(color: textPrimary, fontSize: 18, fontWeight: FontWeight.w700),
        contentTextStyle: GoogleFonts.plusJakartaSans(color: textSecondary, fontSize: 14),
      ),

      snackBarTheme: SnackBarThemeData(
        backgroundColor: AppColors.ink,
        contentTextStyle: GoogleFonts.plusJakartaSans(color: Colors.white, fontWeight: FontWeight.w500),
        behavior: SnackBarBehavior.floating,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.md)),
      ),

      popupMenuTheme: PopupMenuThemeData(
        color: surface,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.md),
          side: const BorderSide(color: border),
        ),
        elevation: 8,
        textStyle: GoogleFonts.plusJakartaSans(color: textPrimary, fontSize: 14),
      ),

      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.resolveWith(
            (s) => s.contains(WidgetState.selected) ? Colors.white : surfaceHi),
        trackColor: WidgetStateProperty.resolveWith(
            (s) => s.contains(WidgetState.selected) ? accent : borderStrong),
        trackOutlineColor: WidgetStateProperty.all(Colors.transparent),
      ),

      progressIndicatorTheme: const ProgressIndicatorThemeData(
        color: accent, linearTrackColor: surfaceHi, circularTrackColor: surfaceHi),

      tooltipTheme: TooltipThemeData(
        decoration: BoxDecoration(color: AppColors.ink, borderRadius: BorderRadius.circular(AppRadius.sm)),
        textStyle: GoogleFonts.plusJakartaSans(color: Colors.white, fontSize: 12),
      ),

      listTileTheme: const ListTileThemeData(
        iconColor: textSecondary, textColor: textPrimary, tileColor: Colors.transparent),

      floatingActionButtonTheme: FloatingActionButtonThemeData(
        backgroundColor: accent,
        foregroundColor: Colors.white,
        elevation: 4,
        extendedTextStyle: GoogleFonts.plusJakartaSans(fontWeight: FontWeight.w700, fontSize: 14),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.lg)),
      ),
    );
  }

  /// Plus Jakarta Sans body + Space Grotesk display headings.
  static TextTheme _textTheme(TextTheme base) {
    final jakarta = GoogleFonts.plusJakartaSansTextTheme(base);
    TextStyle grotesk(double size, FontWeight w, double ls) =>
        GoogleFonts.spaceGrotesk(fontSize: size, fontWeight: w, letterSpacing: ls, color: textPrimary);
    TextStyle jak(double size, FontWeight w, {double ls = 0, double h = 1.4}) =>
        GoogleFonts.plusJakartaSans(fontSize: size, fontWeight: w, letterSpacing: ls, height: h, color: textPrimary);

    return jakarta
        .copyWith(
          displaySmall: grotesk(30, FontWeight.w700, -0.5),
          headlineMedium: grotesk(24, FontWeight.w700, -0.3),
          headlineSmall: grotesk(20, FontWeight.w700, -0.2),
          titleLarge: grotesk(17, FontWeight.w700, -0.1),
          titleMedium: jak(15, FontWeight.w600),
          bodyLarge: jak(15, FontWeight.w400, h: 1.5).copyWith(color: textSecondary),
          bodyMedium: jak(14, FontWeight.w400, h: 1.5).copyWith(color: textSecondary),
          labelLarge: jak(13, FontWeight.w600, ls: 0.1),
          labelSmall: GoogleFonts.ibmPlexMono(fontSize: 11, fontWeight: FontWeight.w500, letterSpacing: 1.2, color: textMuted),
        )
        .apply(bodyColor: textPrimary, displayColor: textPrimary);
  }
}

/// 4-pt spacing scale.
class AppSpacing {
  static const double xs = 4;
  static const double sm = 8;
  static const double md = 12;
  static const double lg = 16;
  static const double xl = 24;
  static const double xxl = 32;
}

/// Corner radii — restrained, enterprise feel.
class AppRadius {
  static const double sm = 8;
  static const double md = 10;
  static const double lg = 14;
  static const double xl = 18;
  static const double pill = 999;
}

/// Standard motion durations / curves.
class AppMotion {
  static const Duration fast = Duration(milliseconds: 160);
  static const Duration base = Duration(milliseconds: 240);
  static const Duration slow = Duration(milliseconds: 360);
  static const Curve curve = Curves.easeOutCubic;
}
