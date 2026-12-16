import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../models.dart';
import 'contracts.dart';

/// Submits answers through the `submit_attempt` RPC (which grades on the server),
/// uploads consented audio, and queues everything on disk when offline.
class SupabaseAttemptSink implements AttemptSink {
  SupabaseAttemptSink(this._db, this._queue);

  final SupabaseClient _db;
  final OfflineQueue _queue;

  @override
  Future<AnswerFeedback> submit(AttemptPayload a) async {
    try {
      final fb = await _send(a);
      await flush(); // good moment to send anything saved earlier
      return fb;
    } on Exception catch (e) {
      if (!_isOffline(e)) rethrow;
      await _queue.add(a);
      return const AnswerFeedback(isCorrect: false, correctAnswer: '', explanation: '', queued: true);
    }
  }

  static bool _isOffline(Object e) => e is SocketException || e is http.ClientException;

  Future<AnswerFeedback> _send(AttemptPayload a) async {
    final res = await _db.rpc('submit_attempt', params: {
      'p_question_id': a.questionId,
      'p_input_method': a.inputMethod,
      'p_confirmed_text': a.confirmedText,
      'p_matched_option': a.matchedOption,
      'p_raw_transcript': a.rawTranscript,
      'p_asr_confidence': a.asrConfidence,
      'p_recognition_tries': a.recognitionTries,
      'p_adapter_id': a.adapterId,
      'p_latency_ms': a.latencyMs,
      'p_client_created_at': a.createdAt.toIso8601String(),
      'p_attempt_id': a.attemptId,
    }) as Map<String, dynamic>;

    // The server decides whether audio may be kept (guardian consent).
    final uploadPath = res['audio_path'] as String?;
    if ((res['upload_audio'] as bool? ?? false) && uploadPath != null && a.wavPath != null) {
      final file = File(a.wavPath!);
      if (await file.exists()) {
        await _db.storage.from('recordings').uploadBinary(
              uploadPath,
              await file.readAsBytes(),
              fileOptions: const FileOptions(contentType: 'audio/wav', upsert: true),
            );
        await _db.rpc('attach_attempt_audio', params: {'p_attempt_id': a.attemptId});
      }
    }
    if (a.wavPath != null) {
      final f = File(a.wavPath!);
      if (await f.exists()) await f.delete(); // never leave children's audio lying on the device
    }
    return AnswerFeedback(
      isCorrect: res['is_correct'] as bool,
      correctAnswer: (res['correct_answer'] as String?) ?? '',
      explanation: (res['explanation'] as String?) ?? '',
    );
  }

  /// Sends queued answers. Safe to call repeatedly: attempt ids make it idempotent.
  Future<int> flush() async {
    var sent = 0;
    for (final a in await _queue.all()) {
      try {
        await _send(a);
        await _queue.remove(a.attemptId);
        sent++;
      } on Exception catch (e) {
        if (_isOffline(e)) break;
        rethrow;
      }
    }
    return sent;
  }
}

/// A small JSON file queue. Writes go to a temp file then rename (atomic),
/// so a crash can't corrupt saved answers.
class OfflineQueue {
  OfflineQueue([this._fileOverride]);
  final File? _fileOverride;

  Future<File> _file() async {
    if (_fileOverride != null) return _fileOverride;
    final dir = await getApplicationSupportDirectory();
    return File('${dir.path}/pending_attempts.json');
  }

  Future<List<AttemptPayload>> all() async {
    final f = await _file();
    if (!await f.exists()) return [];
    final raw = jsonDecode(await f.readAsString()) as List;
    return raw.map((e) => AttemptPayload.fromJson(Map<String, dynamic>.from(e as Map))).toList();
  }

  Future<void> _write(List<AttemptPayload> items) async {
    final f = await _file();
    final tmp = File('${f.path}.tmp');
    await tmp.writeAsString(jsonEncode(items.map((e) => e.toJson()).toList()), flush: true);
    await tmp.rename(f.path);
  }

  Future<void> add(AttemptPayload a) async => _write([...await all(), a]);

  Future<void> remove(String attemptId) async =>
      _write((await all()).where((e) => e.attemptId != attemptId).toList());
}
