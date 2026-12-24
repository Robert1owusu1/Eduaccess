import 'package:eduaccess/models.dart';
import 'package:eduaccess/practice/practice_controller.dart';
import 'package:eduaccess/services/contracts.dart';
import 'package:flutter_test/flutter_test.dart';

class FakeRecorder implements Recorder {
  bool permission = true;
  String? nextPath = '/tmp/a.wav';
  bool disposed = false;
  @override
  Future<bool> ensurePermission() async => permission;
  @override
  Future<void> start() async {}
  @override
  Future<String?> stop() async => nextPath;
  @override
  Future<void> cancel() async {}
  @override
  void dispose() => disposed = true;
}

class FakeSpeaker implements Speaker {
  final said = <String>[];
  @override
  Future<void> say(String text) async => said.add(text);
  @override
  Future<void> stop() async {}
}

class FakeSpeech implements SpeechApi {
  final results = <Object>[]; // Transcription or SpeechException, consumed in order
  @override
  Future<Transcription> transcribe({required String questionId, required String wavPath}) async {
    final r = results.removeAt(0);
    if (r is SpeechException) throw r;
    return r as Transcription;
  }
}

class FakeSink implements AttemptSink {
  final submitted = <AttemptPayload>[];
  bool Function(AttemptPayload) grade = (_) => true;
  Object? error;
  @override
  Future<AnswerFeedback> submit(AttemptPayload a) async {
    if (error != null) throw error!;
    submitted.add(a);
    return AnswerFeedback(isCorrect: grade(a), correctAnswer: 'Keyboard', explanation: 'Because.');
  }
}

Transcription heard(String text, {String? key, bool tap = false}) => Transcription(
      transcript: text, readback: key != null ? '$key. Keyboard' : text, confidence: 0.9, asrConfidence: 0.8,
      suggestTap: tap, matchedKey: key, spoken: key, adapterId: 'ad-1');

const mcq = Question(id: 'q1', type: AnswerType.mcq, prompt: 'Which is an input device?', options: [
  AnswerOption('A', 'Monitor'), AnswerOption('B', 'Keyboard'),
]);
const word = Question(id: 'q2', type: AnswerType.word, prompt: 'Name the typing device.',
    topicWords: ['mouse', 'keyboard', 'monitor']);

void main() {
  late FakeRecorder rec;
  late FakeSpeaker tts;
  late FakeSpeech api;
  late FakeSink sink;
  var n = 0;

  PracticeController make(List<Question> qs) => PracticeController(
      questions: qs, recorder: rec, speaker: tts, speech: api, sink: sink, newId: () => 'id-${n++}');

  Future<void> speak(PracticeController c) async {
    await c.startRecording();
    await c.stopRecording();
  }

  setUp(() {
    rec = FakeRecorder();
    tts = FakeSpeaker();
    api = FakeSpeech();
    sink = FakeSink();
  });

  test('reads the question and options aloud', () async {
    final c = make([mcq]);
    await c.readQuestion();
    expect(tts.said.single, contains('Option B. Keyboard.'));
  });

  test('voice answer is read back and only submitted after confirmation', () async {
    final c = make([mcq]);
    await c.readQuestion();
    api.results.add(heard('bee', key: 'B'));
    await speak(c);
    expect(c.phase, Phase.confirming);
    expect(tts.said.last, 'Did you say: B. Keyboard?');
    expect(sink.submitted, isEmpty);

    await c.confirm();
    final a = sink.submitted.single;
    expect(a.inputMethod, 'voice');
    expect(a.matchedOption, 'B');
    expect(a.confirmedText, 'Keyboard');
    expect(a.rawTranscript, 'bee');
    expect(a.spokenText, 'B');
    expect(a.recognitionTries, 1);
    expect(a.adapterId, 'ad-1');
    expect(c.phase, Phase.feedback);
  });

  test('"say it again" is a recognition miss, never a wrong answer', () async {
    final c = make([mcq]);
    api.results.addAll([heard('dee', key: 'A'), heard('bee', key: 'B')]);
    await speak(c);
    await c.reject();
    expect(sink.submitted, isEmpty);
    expect(c.phase, Phase.listening);
    await speak(c);
    await c.confirm();
    expect(sink.submitted.single.recognitionTries, 2);
  });

  test('after two misses the learner gets tap-to-choose', () async {
    final c = make([mcq]);
    api.results.addAll([heard('hmm'), const SpeechException('no_speech', '')]);
    await speak(c);
    expect(c.phase, Phase.listening);
    await speak(c);
    expect(c.phase, Phase.choosing);
    expect(c.tapChoices, ['A. Monitor', 'B. Keyboard']);
    await c.choose(1);
    final a = sink.submitted.single;
    expect(a.inputMethod, 'tap');
    expect(a.matchedOption, 'B');
    expect(a.rawTranscript, isNull);
  });

  test('free-answer tap choices are topic words, not just the answer', () async {
    final c = make([word]);
    c.openTapChoices();
    expect(c.tapChoices, ['mouse', 'keyboard', 'monitor']);
    await c.choose(1);
    expect(sink.submitted.single.confirmedText, 'keyboard');
  });

  test('no microphone permission goes straight to tapping', () async {
    rec.permission = false;
    final c = make([mcq]);
    await c.startRecording();
    expect(c.phase, Phase.choosing);
  });

  test('losing the network stops further voice retries', () async {
    final c = make([mcq]);
    api.results.add(const SpeechException('network', ''));
    await speak(c);
    expect(c.phase, Phase.choosing);
  });

  test('a too-short press does not use up a try', () async {
    rec.nextPath = null;
    final c = make([mcq]);
    await speak(c);
    expect(c.voiceTries, 0);
    expect(c.phase, Phase.listening);
  });

  test('skip is always available from tap-to-choose', () async {
    final c = make([const Question(id: 'q3', type: AnswerType.word, prompt: 'x'), mcq]);
    c.openTapChoices();
    expect(c.tapChoices, isEmpty);
    await c.skip();
    expect(c.index, 1);
    expect(sink.submitted, isEmpty);
  });

  test('progresses through questions and reports the score', () async {
    sink.grade = (a) => a.questionId == 'q1';
    final c = make([mcq, word]);
    api.results.addAll([heard('bee', key: 'B'), heard('mouse')]);
    await speak(c);
    await c.confirm();
    await c.next();
    expect(c.index, 1);
    expect(c.voiceTries, 0);
    await speak(c);
    await c.confirm();
    await c.next();
    expect(c.phase, Phase.finished);
    expect(c.correctCount, 1);
    expect(tts.said.last, 'All done! You got 1 out of 2.');
  });

  test('a failed submit returns the learner to their answer, with a way out', () async {
    final c = make([mcq, word]);
    api.results.add(heard('bee', key: 'B'));
    await speak(c);
    sink.error = Exception('server refused');
    await c.confirm();
    expect(c.phase, Phase.confirming);
    expect(c.message, contains("couldn't check"));
    expect(c.canOfferTap, isTrue);

    c.openTapChoices();
    await c.choose(1);
    expect(c.phase, Phase.choosing);
    await c.skip();
    expect(c.index, 1);
    expect(c.canOfferTap, isFalse);
  });

  test('"hear it again" never reopens an answered question', () async {
    final c = make([mcq]);
    await c.readQuestion();
    await c.hearAgain();
    expect(tts.said, hasLength(2));
    api.results.add(heard('bee', key: 'B'));
    await speak(c);
    await c.hearAgain();
    expect(c.phase, Phase.confirming);
    await c.confirm();
    final said = tts.said.length;
    await c.hearAgain();
    expect(c.phase, Phase.feedback);
    expect(tts.said, hasLength(said));
  });

  test('releases the microphone on dispose', () async {
    make([mcq]).dispose();
    await Future<void>.delayed(Duration.zero);
    expect(rec.disposed, isTrue);
  });
}
