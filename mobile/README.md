# EduAccess learner app (Flutter, Android first)

The learner hears a question, holds the big button and speaks, hears what the
app understood, and confirms with **"Yes, that's right"** or **"Say it again"**.
After two misses, tap-to-choose appears so no learner is ever stuck.

## First-time setup

The repo holds the Dart code only. Generate the Android project files once:

```bash
cd mobile
flutter create . --platforms android --org gh.eduaccess --project-name eduaccess
flutter pub get
```

Then add these permissions to `android/app/src/main/AndroidManifest.xml`, just
inside `<manifest>`:

```xml
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.RECORD_AUDIO" />
```

For a local speech service over plain HTTP during development, also add
`android:usesCleartextTraffic="true"` to the `<application>` tag. Remove it
before release and use HTTPS.

## Run

```bash
flutter run \
  --dart-define=SUPABASE_URL=https://YOUR-PROJECT.supabase.co \
  --dart-define=SUPABASE_ANON_KEY=your-publishable-key \
  --dart-define=SPEECH_URL=http://10.0.2.2:8000
```

`10.0.2.2` is your computer as seen from the Android emulator. On a real phone,
use your computer's LAN IP address.

## Test

```bash
flutter test      # practice flow, offline queue and models; no device needed
flutter analyze
```

## Structure

| Path | What it does |
|---|---|
| `lib/practice/practice_controller.dart` | The practice flow as a state machine; no Flutter UI, fully unit-tested |
| `lib/services/contracts.dart` | Interfaces for recorder, voice, speech API and attempt submission |
| `lib/services/device.dart` | Microphone (16 kHz mono WAV) and text-to-speech |
| `lib/services/speech_api.dart` | Calls the speech service with the learner's token |
| `lib/services/attempts.dart` | Submits via `submit_attempt` RPC, uploads consented audio, offline queue (kept per learner) |
| `lib/services/learner_repository.dart` | Code + PIN sign-in; assigned questions (filtered by RLS) |
| `lib/ui/` | Screens and the hold-to-speak button |
