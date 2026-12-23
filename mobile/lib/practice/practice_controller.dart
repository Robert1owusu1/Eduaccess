import 'package:flutter/foundation.dart';
import 'package:uuid/uuid.dart';

import '../config.dart';
import '../models.dart';
import '../services/contracts.dart';

/// The screen is always in exactly one of these phases.
enum Phase { listening, recording, thinking, confirming, choosing, submitting, feedback, finished }

/// The heart of the app: one question at a time,
///   hear question -> hold to speak -> read back -> "Yes" or "Say it again"
///   -> after [AppConfig.maxVoiceTries] misses, tap-to-choose -> feedback.
///
/// Rules this class guarantees (and the tests check):
///  * nothing is submitted without the learner confirming it;
///  * a recognition miss never counts as a wrong answer;
///  * no learner gets stuck: tap-to-choose is always reachable.
class PracticeController extends ChangeNotifier {
  PracticeController({
    required this.questions,
    required this.recorder,
    required this.speaker,
    required this.speech,
    required this.sink,
    this.maxVoiceTries = AppConfig.maxVoiceTries,
    String Function()? newId,
  }) : _newId = newId ?? (() => const Uuid().v4());

  final List<Question> questions;
  final Recorder recorder;
  final Speaker speaker;
  final SpeechApi speech;
  final AttemptSink sink;
  final int maxVoiceTries;
  final String Function() _newId;

  int index = 0;
  Phase phase = Phase.listening;
  int voiceTries = 0;
  Transcription? heard;
  String? message; // child-friendly status line
  AnswerFeedback? feedback;
  int correctCount = 0;
  String? _wavPath;
  bool _submitFailed = false;
  DateTime _questionStarted = DateTime.now();

  Question get current => questions[index];
  bool get canOfferTap => voiceTries >= maxVoiceTries || (heard?.suggestTap ?? false) || _submitFailed;
  bool get canHearAgain => const {Phase.listening, Phase.confirming, Phase.choosing}.contains(phase);

  /// Choices for tap-to-choose: the options for MCQ, topic words otherwise.
  List<String> get tapChoices =>
      current.isMcq ? current.options.map((o) => '${o.key}. ${o.text}').toList() : current.topicWords;

  void _set(Phase p, {String? msg}) {
    phase = p;
    message = msg;
    notifyListeners();
  }

  Future<void> readQuestion() async {
    _questionStarted = DateTime.now();
    _set(Phase.listening);
    await speaker.say(current.spoken);
  }

  /// "Hear it again": only speaks. It must not change the phase, or a learner
  /// could reopen a question after seeing its answer.
  Future<void> hearAgain() async {
    if (!canHearAgain) return;
    await speaker.say(current.spoken);
  }

  Future<void> startRecording() async {
    if (phase != Phase.listening && phase != Phase.confirming) return;
    await speaker.stop();
    if (!await recorder.ensurePermission()) {
      _set(Phase.choosing, msg: 'The microphone is off. You can tap your answer.');
      return;
    }
    await recorder.start();
    _set(Phase.recording, msg: 'Listening…');
  }

  Future<void> stopRecording() async {
    if (phase != Phase.recording) return;
    final path = await recorder.stop();
    if (path == null) {
      _miss('Hold the button down while you speak.');
      return;
    }
    _wavPath = path;
    voiceTries++;
    _set(Phase.thinking, msg: 'Thinking…');
    try {
      heard = await speech.transcribe(questionId: current.id, wavPath: path);
      if (current.isMcq && heard!.matchedKey == null) {
        _miss("I'm not sure which one you chose.");
        return;
      }
      _set(Phase.confirming);
      await speaker.say('Did you say: ${heard!.readback}?');
    } on SpeechException catch (e) {
      if (e.code == 'network') {
        voiceTries = maxVoiceTries; // no point retrying voice without a connection
      }
      _miss(e.childMessage);
    }
  }

  void _miss(String msg) {
    if (voiceTries >= maxVoiceTries) {
      _set(Phase.choosing, msg: '$msg Tap your answer instead.');
    } else {
      _set(Phase.listening, msg: '$msg Try again.');
    }
  }

  /// "Say it again": a recognition miss, not a wrong answer.
  Future<void> reject() async {
    if (phase != Phase.confirming) return;
    heard = null;
    _miss('Okay.');
  }

  /// "Yes, that's right."
  Future<void> confirm() async {
    final h = heard;
    if (phase != Phase.confirming || h == null) return;
    await _submit(AttemptPayload(
      attemptId: _newId(),
      questionId: current.id,
      inputMethod: 'voice',
      confirmedText: current.isMcq ? _optionText(h.matchedKey!) : h.transcript,
      matchedOption: h.matchedKey,
      spokenText: h.spoken,
      rawTranscript: h.transcript,
      asrConfidence: h.asrConfidence,
      recognitionTries: voiceTries,
      adapterId: h.adapterId,
      latencyMs: DateTime.now().difference(_questionStarted).inMilliseconds,
      createdAt: DateTime.now().toUtc(),
      wavPath: _wavPath,
    ));
  }

  void openTapChoices() {
    if (phase == Phase.submitting || phase == Phase.feedback || phase == Phase.finished) return;
    _set(Phase.choosing, msg: 'Tap your answer.');
  }

  Future<void> choose(int choiceIndex) async {
    if (phase != Phase.choosing) return;
    final key = current.isMcq ? current.options[choiceIndex].key : null;
    final text = current.isMcq ? current.options[choiceIndex].text : current.topicWords[choiceIndex];
    await _submit(AttemptPayload(
      attemptId: _newId(),
      questionId: current.id,
      inputMethod: 'tap',
      confirmedText: text,
      matchedOption: key,
      recognitionTries: voiceTries,
      latencyMs: DateTime.now().difference(_questionStarted).inMilliseconds,
      createdAt: DateTime.now().toUtc(),
    ));
  }

  String _optionText(String key) => current.options.firstWhere((o) => o.key == key).text;

  Future<void> _submit(AttemptPayload attempt) async {
    final before = phase;
    _set(Phase.submitting, msg: 'Checking…');
    try {
      feedback = await sink.submit(attempt);
    } catch (e) {
      // Go back to where the learner was, with a way to retry, tap or skip.
      debugPrint('submit failed: ${e.runtimeType}');
      _submitFailed = true;
      _set(before, msg: "I couldn't check your answer. Please try again.");
      return;
    }
    if (feedback!.isCorrect) correctCount++;
    _set(Phase.feedback);
    final f = feedback!;
    await speaker.say(f.queued
        ? 'Saved. Your teacher will see it.'
        : f.isCorrect
            ? 'Well done! ${f.explanation}'
            : 'Good try. The answer is ${f.correctAnswer}. ${f.explanation}');
  }

  /// Always available from tap-to-choose, so no learner is ever stuck on a question.
  Future<void> skip() async {
    if (phase != Phase.choosing) return;
    feedback = null;
    await _advance();
  }

  Future<void> next() async {
    if (phase != Phase.feedback) return;
    await _advance();
  }

  Future<void> _advance() async {
    if (index + 1 >= questions.length) {
      _set(Phase.finished);
      await speaker.say('All done! You got $correctCount out of ${questions.length}.');
      return;
    }
    index++;
    voiceTries = 0;
    heard = null;
    feedback = null;
    _wavPath = null;
    _submitFailed = false;
    await readQuestion();
  }

  @override
  void dispose() {
    recorder.cancel().whenComplete(recorder.dispose);
    speaker.stop();
    super.dispose();
  }
}
