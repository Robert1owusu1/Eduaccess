import 'package:flutter/material.dart';

/// Large type, high contrast, generous touch targets (>= 64 dp).
ThemeData buildTheme() {
  const green = Color(0xFF1D7A46);
  final base = ThemeData(
    useMaterial3: true,
    colorScheme: ColorScheme.fromSeed(seedColor: green, primary: green),
    scaffoldBackgroundColor: const Color(0xFFFAFAF7),
  );
  return base.copyWith(
    textTheme: base.textTheme.apply(fontSizeFactor: 1.25, bodyColor: Colors.black87, displayColor: Colors.black87),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size.fromHeight(64),
        textStyle: const TextStyle(fontSize: 22, fontWeight: FontWeight.w600),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size.fromHeight(64),
        textStyle: const TextStyle(fontSize: 22, fontWeight: FontWeight.w600),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      ),
    ),
  );
}
