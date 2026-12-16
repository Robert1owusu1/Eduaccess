/// Build-time configuration. Pass with:
///   flutter run --dart-define=SUPABASE_URL=... --dart-define=SUPABASE_ANON_KEY=... \
///               --dart-define=SPEECH_URL=http://10.0.2.2:8000
/// (10.0.2.2 is the host machine from the Android emulator.)
class AppConfig {
  static const supabaseUrl = String.fromEnvironment('SUPABASE_URL');
  static const supabaseAnonKey = String.fromEnvironment('SUPABASE_ANON_KEY');
  static const speechUrl = String.fromEnvironment('SPEECH_URL', defaultValue: 'http://10.0.2.2:8000');

  /// Recognition attempts before tap-to-choose is offered automatically.
  static const maxVoiceTries = 2;

  static const learnerEmailDomain = 'learners.eduaccess.invalid';

  static bool get isConfigured => supabaseUrl.isNotEmpty && supabaseAnonKey.isNotEmpty;
}
