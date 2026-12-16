import 'package:supabase_flutter/supabase_flutter.dart';

import '../config.dart';
import '../models.dart';

class LearnerRepository {
  LearnerRepository(this._db);
  final SupabaseClient _db;

  String? get accessToken => _db.auth.currentSession?.accessToken;
  bool get isSignedIn => _db.auth.currentSession != null;
  String get learnerCode => (_db.auth.currentUser?.appMetadata['learner_code'] as String?) ?? '';

  /// Learners sign in with the code and PIN their teacher gave them.
  Future<void> signIn(String code, String pin) async {
    final normalized = code.trim().toUpperCase().replaceAll(RegExp(r'\s+'), '-');
    final res = await _db.auth.signInWithPassword(
      email: '${normalized.toLowerCase()}@${AppConfig.learnerEmailDomain}',
      password: pin.trim(),
    );
    if (res.user?.appMetadata['role'] != 'learner') {
      await _db.auth.signOut();
      throw const AuthException('This app is for learner accounts.');
    }
  }

  Future<void> signOut() => _db.auth.signOut();

  /// Row-level security returns only questions from topics assigned to the learner's class.
  Future<List<Question>> assignedQuestions() async {
    final rows = await _db
        .from('questions')
        .select('id,answer_type,prompt,options,position,topics(name,keywords)')
        .order('position');
    return rows.map(Question.fromJson).toList();
  }
}
