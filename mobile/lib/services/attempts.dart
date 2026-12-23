import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../models.dart';
import 'contracts.dart';

/// The server calls [QueuedAttemptSink] needs. Tests use a fake.
abstract class AttemptBackend {
  /// The signed-in learner, or null.
  String? get learnerId;

  /// Records and grades the answer. Returns the `submit_attempt` result.
  Future<Map<String, dynamic>> submit(AttemptPayload attempt);

  /// Stores consented audio and links it to the attempt. Safe to repeat.
  Future<void> uploadAudio(String attemptId, String path, Uint8List wav);
}

class SupabaseAttemptBackend implements AttemptBackend {
  SupabaseAttemptBackend(this._db);
  final SupabaseClient _db;

  @override
  String? get learnerId => _db.auth.currentUser?.id;

  @override
  Future<Map<String, dynamic>> submit(AttemptPayload a) async => await _db.rpc('submit_attempt', params: {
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
        'p_spoken_text': a.spokenText,
      }) as Map<String, dynamic>;

  @override
  Future<void> uploadAudio(String attemptId, String path, Uint8List wav) async {
    try {
      // No upsert: it needs read and update rights that learners don't have.
      await _db.storage
          .from('recordings')
          .uploadBinary(path, wav, fileOptions: const FileOptions(contentType: 'audio/wav'));
    } on StorageException catch (e) {
      // Already there: an earlier try uploaded it but didn't get to link it.
      if (e.statusCode != '409' && e.error != 'Duplicate') rethrow;
    }
    await _db.rpc('attach_attempt_audio', params: {'p_attempt_id': attemptId});
  }
}

/// Submits answers for grading on the server, uploads consented audio, and
/// queues on disk whatever couldn't be sent.
class QueuedAttemptSink implements AttemptSink {
  QueuedAttemptSink(this._backend, this._queue);

  final AttemptBackend _backend;
  final OfflineQueue _queue;
  Future<int>? _flushing;

  @override
  Future<AnswerFeedback> submit(AttemptPayload a) async {
    final learnerId = _backend.learnerId;
    if (learnerId == null) throw const AuthException('not signed in');
    final Map<String, dynamic> res;
    try {
      res = await _backend.submit(a);
    } catch (e) {
      if (!_isOffline(e)) rethrow;
      await _queue.add(learnerId, a);
      return const AnswerFeedback(isCorrect: false, correctAnswer: '', explanation: '', queued: true);
    }
    // The answer is marked. Nothing after this may keep the learner from their feedback.
    unawaited(_finish(learnerId, a, res));
    return AnswerFeedback(
      isCorrect: res['is_correct'] as bool,
      correctAnswer: (res['correct_answer'] as String?) ?? '',
      explanation: (res['explanation'] as String?) ?? '',
    );
  }

  Future<void> _finish(String learnerId, AttemptPayload a, Map<String, dynamic> res) async {
    try {
      try {
        await _handleAudio(a, res);
      } catch (e) {
        debugPrint('audio upload postponed: ${e.runtimeType}');
        await _queue.add(learnerId, a); // replaying it asks for the audio again
        return;
      }
      await flush(); // good moment to send anything saved earlier
    } catch (e) {
      debugPrint('could not finish attempt: ${e.runtimeType}');
    }
  }

  static bool _isOffline(Object e) =>
      e is SocketException ||
      e is HandshakeException ||
      e is TimeoutException ||
      e is http.ClientException ||
      e is AuthRetryableFetchException;

  /// Uploads the recording if the server wants it (guardian consent), then deletes it.
  Future<void> _handleAudio(AttemptPayload a, Map<String, dynamic> res) async {
    if (a.wavPath == null) return;
    final file = File(a.wavPath!);
    if (!await file.exists()) return;
    final path = res['audio_path'] as String?;
    if ((res['upload_audio'] as bool? ?? false) && path != null) {
      await _backend.uploadAudio(a.attemptId, path, await file.readAsBytes());
    }
    await file.delete(); // never leave children's audio lying on the device
  }

  /// Sends the signed-in learner's queued answers. Never throws; safe to call
  /// repeatedly, because attempt ids make replays idempotent.
  Future<int> flush() => _flushing ??= _flush().whenComplete(() => _flushing = null);

  Future<int> _flush() async {
    var sent = 0;
    try {
      final learnerId = _backend.learnerId;
      if (learnerId == null) return 0;
      for (final a in await _queue.all(learnerId)) {
        if (_backend.learnerId != learnerId) break; // someone else signed in meanwhile
        try {
          await _handleAudio(a, await _backend.submit(a));
          await _queue.remove(a.attemptId);
          sent++;
        } catch (e) {
          if (_isOffline(e)) break;
          // Refused by the server: keep it, but don't let it block the others.
          debugPrint('queued attempt not accepted: ${e.runtimeType}');
        }
      }
    } catch (e) {
      debugPrint('flush failed: ${e.runtimeType}');
    }
    return sent;
  }
}

/// A small JSON file queue. Writes go to a temp file then rename (atomic),
/// so a crash can't corrupt saved answers. Each entry records whose answer it
/// is: phones are shared, and one learner's answers must never be sent as another's.
class OfflineQueue {
  OfflineQueue([this._fileOverride]);
  final File? _fileOverride;
  Future<void> _last = Future.value();

  /// Runs file operations one at a time, so concurrent changes aren't lost.
  Future<T> _locked<T>(Future<T> Function() action) {
    final result = _last.then((_) => action());
    _last = result.then((_) {}, onError: (_) {});
    return result;
  }

  Future<File> _file() async {
    if (_fileOverride != null) return _fileOverride;
    final dir = await getApplicationSupportDirectory();
    return File('${dir.path}/pending_attempts.json');
  }

  Future<List<Map<String, dynamic>>> _read() async {
    final f = await _file();
    if (!await f.exists()) return [];
    return (jsonDecode(await f.readAsString()) as List).map((e) => Map<String, dynamic>.from(e as Map)).toList();
  }

  Future<void> _write(List<Map<String, dynamic>> items) async {
    final f = await _file();
    final tmp = File('${f.path}.tmp');
    await tmp.writeAsString(jsonEncode(items), flush: true);
    await tmp.rename(f.path);
  }

  Future<List<AttemptPayload>> all(String learnerId) => _locked(() async =>
      (await _read()).where((e) => e['learnerId'] == learnerId).map(AttemptPayload.fromJson).toList());

  Future<void> add(String learnerId, AttemptPayload a) =>
      _locked(() async => _write([...await _read(), {...a.toJson(), 'learnerId': learnerId}]));

  Future<void> remove(String attemptId) =>
      _locked(() async => _write((await _read()).where((e) => e['attemptId'] != attemptId).toList()));
}
