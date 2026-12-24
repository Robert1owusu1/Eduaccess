import 'dart:io';
import 'dart:typed_data';

import 'package:eduaccess/services/attempts.dart';
import 'package:eduaccess/services/contracts.dart';
import 'package:flutter_test/flutter_test.dart';

/// Behaves like submit_attempt: asks for audio until it has arrived.
class FakeBackend implements AttemptBackend {
  @override
  String? learnerId = 'ama';
  final submitted = <String>[];
  final audio = <String>{};
  final refused = <String>{};
  Object? submitError;
  Object? uploadError;

  @override
  Future<Map<String, dynamic>> submit(AttemptPayload a) async {
    if (submitError != null) throw submitError!;
    if (refused.contains(a.attemptId)) throw Exception('refused');
    submitted.add('$learnerId:${a.attemptId}');
    final wanted = !audio.contains(a.attemptId);
    return {
      'is_correct': true,
      'correct_answer': 'keyboard',
      'explanation': '',
      'upload_audio': wanted,
      'audio_path': wanted ? 'ama/${a.attemptId}.wav' : null,
    };
  }

  @override
  Future<void> uploadAudio(String attemptId, String path, Uint8List wav) async {
    if (uploadError != null) throw uploadError!;
    audio.add(attemptId);
  }
}

void main() {
  late Directory dir;
  late FakeBackend backend;
  late OfflineQueue queue;
  late QueuedAttemptSink sink;

  setUp(() {
    dir = Directory.systemTemp.createTempSync('eduaccess');
    backend = FakeBackend();
    queue = OfflineQueue(File('${dir.path}/queue.json'));
    sink = QueuedAttemptSink(backend, queue);
  });
  tearDown(() => dir.deleteSync(recursive: true));

  File wav(String id) => File('${dir.path}/$id.wav')..writeAsBytesSync([1, 2, 3]);
  AttemptPayload attempt(String id, {bool audio = false}) => AttemptPayload(
      attemptId: id, questionId: 'q', inputMethod: 'voice', confirmedText: 'keyboard', recognitionTries: 1,
      createdAt: DateTime.utc(2026, 12, 23), wavPath: audio ? wav(id).path : null);

  /// Waits for the work submit() leaves running in the background.
  Future<void> until(Future<bool> Function() done) async {
    for (var i = 0; i < 200; i++) {
      if (await done()) return;
      await Future<void>.delayed(const Duration(milliseconds: 10));
    }
    fail('timed out');
  }

  test('uploads consented audio, then deletes it from the phone', () async {
    await sink.submit(attempt('a', audio: true));
    await until(() async => !File('${dir.path}/a.wav').existsSync());
    expect(backend.audio, {'a'});
    expect(await queue.all('ama'), isEmpty);
  });

  test('a failed upload still gives feedback, and the audio is sent later', () async {
    backend.uploadError = Exception('storage said no');
    final fb = await sink.submit(attempt('a', audio: true));
    expect(fb.isCorrect, isTrue);
    expect(fb.queued, isFalse);
    await until(() async => (await queue.all('ama')).isNotEmpty);
    expect(File('${dir.path}/a.wav').existsSync(), isTrue);

    backend.uploadError = null;
    expect(await sink.flush(), 1);
    expect(backend.audio, {'a'});
    expect(File('${dir.path}/a.wav').existsSync(), isFalse);
    expect(await queue.all('ama'), isEmpty);
  });

  test('answers are saved when offline', () async {
    backend.submitError = const SocketException('offline');
    expect((await sink.submit(attempt('a'))).queued, isTrue);
    expect(await sink.flush(), 0);
    expect((await queue.all('ama')).single.attemptId, 'a');
  });

  test('a refusal by the server is reported, not queued', () async {
    backend.refused.add('a');
    await expectLater(sink.submit(attempt('a')), throwsException);
    expect(await queue.all('ama'), isEmpty);
  });

  test('one refused answer does not block the rest of the queue', () async {
    await queue.add('ama', attempt('bad'));
    await queue.add('ama', attempt('good'));
    backend.refused.add('bad');
    expect(await sink.flush(), 1);
    expect((await queue.all('ama')).single.attemptId, 'bad');
  });

  test('queued answers are never sent as another learner', () async {
    await queue.add('ama', attempt('a'));
    backend.learnerId = 'kojo';
    expect(await sink.flush(), 0);
    expect(backend.submitted, isEmpty);
    backend.learnerId = 'ama';
    expect(await sink.flush(), 1);
    expect(backend.submitted, ['ama:a']);
  });

  test('concurrent queue changes are not lost', () async {
    await Future.wait([for (var i = 0; i < 10; i++) queue.add('ama', attempt('$i'))]);
    expect(await queue.all('ama'), hasLength(10));
  });
}
