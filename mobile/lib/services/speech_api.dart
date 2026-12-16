import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import '../models.dart';
import 'contracts.dart';

class HttpSpeechApi implements SpeechApi {
  HttpSpeechApi({required this.baseUrl, required this.token, http.Client? client}) : _http = client ?? http.Client();

  final String baseUrl;

  /// Returns the learner's current access token (refreshed by Supabase).
  final String? Function() token;
  final http.Client _http;

  @override
  Future<Transcription> transcribe({required String questionId, required String wavPath}) async {
    final t = token();
    if (t == null) throw const SpeechException('unauthorized', 'not signed in');
    final req = http.MultipartRequest('POST', Uri.parse('$baseUrl/v1/transcriptions'))
      ..headers['Authorization'] = 'Bearer $t'
      ..fields['question_id'] = questionId
      ..files.add(await http.MultipartFile.fromPath('audio', wavPath, filename: 'answer.wav'));
    try {
      final res = await http.Response.fromStream(await _http.send(req).timeout(const Duration(seconds: 25)));
      final body = res.body.isEmpty ? <String, dynamic>{} : jsonDecode(res.body) as Map<String, dynamic>;
      if (res.statusCode == 200) return Transcription.fromJson(body);
      throw SpeechException((body['code'] as String?) ?? 'http_${res.statusCode}', (body['message'] as String?) ?? '');
    } on SocketException {
      throw const SpeechException('network', 'offline');
    } on TimeoutException {
      throw const SpeechException('network', 'timeout');
    } on http.ClientException {
      throw const SpeechException('network', 'connection failed');
    }
  }
}
