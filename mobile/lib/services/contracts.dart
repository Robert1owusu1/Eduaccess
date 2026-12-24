import '../models.dart';

/// Interfaces the practice flow depends on. Real implementations talk to the
/// microphone, the speech service and Supabase; tests use fakes.

abstract class Recorder {
  Future<bool> ensurePermission();
  Future<void> start();

  /// Returns the path of a 16 kHz mono WAV file, or null if nothing was recorded.
  Future<String?> stop();
  Future<void> cancel();
  void dispose();
}

abstract class Speaker {
  Future<void> say(String text);
  Future<void> stop();
}

abstract class SpeechApi {
  Future<Transcription> transcribe({required String questionId, required String wavPath});
}

class AttemptPayload {
  AttemptPayload({
    required this.attemptId,
    required this.questionId,
    required this.inputMethod,
    required this.confirmedText,
    required this.recognitionTries,
    required this.createdAt,
    this.matchedOption,
    this.spokenText,
    this.rawTranscript,
    this.asrConfidence,
    this.adapterId,
    this.latencyMs,
    this.wavPath,
  });

  final String attemptId; // client-generated: makes offline replays idempotent
  final String questionId;
  final String inputMethod; // 'voice' | 'tap'
  final String confirmedText;
  final int recognitionTries;
  final DateTime createdAt;
  final String? matchedOption;
  final String? spokenText; // mcq by voice: the words said, used as the training label
  final String? rawTranscript;
  final double? asrConfidence;
  final String? adapterId;
  final int? latencyMs;
  final String? wavPath;

  Map<String, dynamic> toJson() => {
        'attemptId': attemptId,
        'questionId': questionId,
        'inputMethod': inputMethod,
        'confirmedText': confirmedText,
        'recognitionTries': recognitionTries,
        'createdAt': createdAt.toIso8601String(),
        'matchedOption': matchedOption,
        'spokenText': spokenText,
        'rawTranscript': rawTranscript,
        'asrConfidence': asrConfidence,
        'adapterId': adapterId,
        'latencyMs': latencyMs,
        'wavPath': wavPath,
      };

  factory AttemptPayload.fromJson(Map<String, dynamic> j) => AttemptPayload(
        attemptId: j['attemptId'] as String,
        questionId: j['questionId'] as String,
        inputMethod: j['inputMethod'] as String,
        confirmedText: j['confirmedText'] as String,
        recognitionTries: j['recognitionTries'] as int,
        createdAt: DateTime.parse(j['createdAt'] as String),
        matchedOption: j['matchedOption'] as String?,
        spokenText: j['spokenText'] as String?,
        rawTranscript: j['rawTranscript'] as String?,
        asrConfidence: (j['asrConfidence'] as num?)?.toDouble(),
        adapterId: j['adapterId'] as String?,
        latencyMs: j['latencyMs'] as int?,
        wavPath: j['wavPath'] as String?,
      );
}

abstract class AttemptSink {
  /// Grades on the server and returns feedback; queues offline if unreachable.
  /// Throws if the server refused the answer.
  Future<AnswerFeedback> submit(AttemptPayload attempt);
}
