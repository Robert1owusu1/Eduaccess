enum AnswerType { mcq, word, phrase, sentence }

class AnswerOption {
  const AnswerOption(this.key, this.text);
  final String key;
  final String text;

  factory AnswerOption.fromJson(Map<String, dynamic> j) => AnswerOption('${j['key']}'.toUpperCase(), '${j['text']}');
}

class Question {
  const Question({
    required this.id,
    required this.type,
    required this.prompt,
    this.options = const [],
    this.topicName = '',
    this.topicWords = const [],
  });

  final String id;
  final AnswerType type;
  final String prompt;
  final List<AnswerOption> options;
  final String topicName;

  /// Topic vocabulary (includes wrong answers), used as tap choices for free answers.
  final List<String> topicWords;

  bool get isMcq => type == AnswerType.mcq;

  /// What the app reads aloud: the question, then the options.
  String get spoken {
    if (!isMcq) return prompt;
    final opts = options.map((o) => 'Option ${o.key}. ${o.text}.').join(' ');
    return '$prompt $opts';
  }

  factory Question.fromJson(Map<String, dynamic> j) {
    final topic = (j['topics'] as Map<String, dynamic>?) ?? const {};
    return Question(
      id: j['id'] as String,
      type: AnswerType.values.byName(j['answer_type'] as String),
      prompt: j['prompt'] as String,
      options: ((j['options'] as List?) ?? const [])
          .map((o) => AnswerOption.fromJson(Map<String, dynamic>.from(o as Map)))
          .toList(),
      topicName: (topic['name'] as String?) ?? '',
      topicWords: ((topic['keywords'] as List?) ?? const []).map((e) => '$e').toList(),
    );
  }
}

class Transcription {
  const Transcription({
    required this.transcript,
    required this.readback,
    required this.confidence,
    required this.asrConfidence,
    required this.suggestTap,
    this.matchedKey,
    this.spoken,
    this.ambiguous = false,
    this.adapterId,
    this.latencyMs = 0,
  });

  final String transcript;
  final String readback;
  final double confidence;
  final double asrConfidence;
  final bool suggestTap;
  final String? matchedKey;

  /// For multiple choice: the words said ("option B"), not the option chosen.
  final String? spoken;
  final bool ambiguous;
  final String? adapterId;
  final int latencyMs;

  factory Transcription.fromJson(Map<String, dynamic> j) {
    final match = j['match'] as Map<String, dynamic>?;
    final adapter = j['adapter'] as Map<String, dynamic>?;
    return Transcription(
      transcript: j['transcript'] as String,
      readback: j['readback'] as String,
      confidence: (j['confidence'] as num).toDouble(),
      asrConfidence: (j['asr_confidence'] as num).toDouble(),
      suggestTap: j['suggest_tap_fallback'] as bool,
      matchedKey: match?['key'] as String?,
      spoken: match?['spoken'] as String?,
      ambiguous: (match?['ambiguous'] as bool?) ?? false,
      adapterId: adapter?['id'] as String?,
      latencyMs: (j['latency_ms'] as num?)?.toInt() ?? 0,
    );
  }
}

class AnswerFeedback {
  const AnswerFeedback({required this.isCorrect, required this.correctAnswer, required this.explanation, this.queued = false});
  final bool isCorrect;
  final String correctAnswer;
  final String explanation;

  /// True when the answer was saved offline and will be marked later.
  final bool queued;
}

/// Errors from the speech service, keyed by its stable `code` field.
class SpeechException implements Exception {
  const SpeechException(this.code, this.message);
  final String code;
  final String message;

  /// A friendly sentence a child can understand.
  String get childMessage => switch (code) {
        'no_speech' => "I didn't hear anything. Hold the button and speak.",
        'audio_too_short' => 'Hold the button down while you speak.',
        'audio_too_long' => 'That was very long. Try a short answer.',
        'rate_limited' => "Let's wait a moment, then try again.",
        'network' => "I can't reach the internet. You can tap your answer.",
        'token_expired' || 'unauthorized' => 'Please ask your teacher to sign you in again.',
        _ => 'Something went wrong. Try again or tap your answer.',
      };

  @override
  String toString() => 'SpeechException($code: $message)';
}
