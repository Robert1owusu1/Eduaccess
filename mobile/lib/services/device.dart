import 'dart:io';

import 'package:flutter_tts/flutter_tts.dart';
import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';

import 'contracts.dart';

/// Microphone -> 16 kHz mono 16-bit WAV, the format the speech service expects.
class MicRecorder implements Recorder {
  final _rec = AudioRecorder();
  String? _path;

  @override
  Future<bool> ensurePermission() => _rec.hasPermission();

  @override
  Future<void> start() async {
    final dir = await getTemporaryDirectory();
    _path = '${dir.path}/answer_${DateTime.now().microsecondsSinceEpoch}.wav';
    await _rec.start(
      const RecordConfig(encoder: AudioEncoder.wav, sampleRate: 16000, numChannels: 1),
      path: _path!,
    );
  }

  @override
  Future<String?> stop() async {
    final path = await _rec.stop();
    if (path == null) return null;
    final f = File(path);
    // < 0.3 s of audio (44-byte header + 9,600 bytes) is a tap, not an answer.
    if (!await f.exists() || await f.length() < 44 + 9600) return null;
    return path;
  }

  @override
  Future<void> cancel() async {
    if (await _rec.isRecording()) await _rec.cancel();
  }

  @override
  void dispose() => _rec.dispose();
}

/// Reads questions and feedback aloud with the phone's built-in voice.
class TtsSpeaker implements Speaker {
  TtsSpeaker() {
    _tts.setLanguage('en-GB');
    _tts.setSpeechRate(0.42); // slower than default: clearer for young learners
    _tts.awaitSpeakCompletion(true);
  }

  final _tts = FlutterTts();

  @override
  Future<void> say(String text) async {
    await _tts.stop();
    await _tts.speak(text);
  }

  @override
  Future<void> stop() => _tts.stop();
}
