import 'package:flutter/material.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'config.dart';
import 'services/attempts.dart';
import 'services/learner_repository.dart';
import 'ui/home_screen.dart';
import 'ui/login_screen.dart';
import 'ui/theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  if (!AppConfig.isConfigured) {
    runApp(const MaterialApp(home: Scaffold(body: Center(child: Text(
      'Missing configuration. Run with --dart-define=SUPABASE_URL=... --dart-define=SUPABASE_ANON_KEY=...',
      textAlign: TextAlign.center,
    )))));
    return;
  }
  await Supabase.initialize(url: AppConfig.supabaseUrl, anonKey: AppConfig.supabaseAnonKey);
  runApp(EduAccessApp(db: Supabase.instance.client));
}

class EduAccessApp extends StatefulWidget {
  const EduAccessApp({super.key, required this.db});
  final SupabaseClient db;

  @override
  State<EduAccessApp> createState() => _EduAccessAppState();
}

class _EduAccessAppState extends State<EduAccessApp> {
  late final repo = LearnerRepository(widget.db);
  late final sink = QueuedAttemptSink(SupabaseAttemptBackend(widget.db), OfflineQueue());
  late bool _signedIn = repo.isSignedIn;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'EduAccess',
      theme: buildTheme(),
      home: _signedIn
          ? HomeScreen(repo: repo, sink: sink, onSignedOut: () => setState(() => _signedIn = false))
          : LoginScreen(repo: repo, onSignedIn: () => setState(() => _signedIn = true)),
    );
  }
}
