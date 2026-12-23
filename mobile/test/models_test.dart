import 'package:eduaccess/models.dart';
import 'package:eduaccess/services/contracts.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses a question row from Supabase', () {
    final q = Question.fromJson({
      'id': 'q1',
      'answer_type': 'mcq',
      'prompt': 'Which is an input device?',
      'options': [
        {'key': 'a', 'text': 'Monitor'},
        {'key': 'B', 'text': 'Keyboard'},
      ],
      'topics': {'name': 'Input and Output Devices', 'keywords': ['keyboard', 'mouse']},
    });
    expect(q.isMcq, isTrue);
    expect(q.options.first.key, 'A');
    expect(q.topicWords, ['keyboard', 'mouse']);
    expect(q.spoken, 'Which is an input device? Option A. Monitor. Option B. Keyboard.');
  });

  test('parses the speech service response contract', () {
    final t = Transcription.fromJson({
      'transcript': 'option bee',
      'readback': 'B. Keyboard',
      'asr_confidence': 0.71,
      'confidence': 0.88,
      'match': {'key': 'B', 'text': 'Keyboard', 'score': 100, 'method': 'letter', 'ambiguous': false,
          'spoken': 'option B'},
      'suggest_tap_fallback': false,
      'needs_confirmation': true,
      'adapter': {'id': 'ad-3', 'version': 3},
      'model': 'openai/whisper-small',
      'audio_seconds': 1.2,
      'latency_ms': 840,
    });
    expect(t.matchedKey, 'B');
    expect(t.spoken, 'option B');
    expect(t.adapterId, 'ad-3');
    expect(t.latencyMs, 840);
  });

  test('offline attempt payload round-trips through JSON', () {
    final a = AttemptPayload(
      attemptId: 'x', questionId: 'q', inputMethod: 'voice', confirmedText: 'keyboard', recognitionTries: 2,
      createdAt: DateTime.utc(2026, 12, 16), asrConfidence: 0.5, spokenText: 'B', wavPath: '/tmp/a.wav');
    final b = AttemptPayload.fromJson(a.toJson());
    expect(b.toJson(), a.toJson());
  });

  test('errors have child-friendly messages', () {
    expect(const SpeechException('no_speech', '').childMessage, contains("didn't hear"));
    expect(const SpeechException('weird', '').childMessage, contains('tap your answer'));
  });
}
