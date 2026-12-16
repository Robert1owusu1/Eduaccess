import 'package:flutter/material.dart';

import '../config.dart';
import '../models.dart';
import '../practice/practice_controller.dart';
import '../services/attempts.dart';
import '../services/device.dart';
import '../services/learner_repository.dart';
import '../services/speech_api.dart';
import 'practice_screen.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, required this.repo, required this.sink, required this.onSignedOut});
  final LearnerRepository repo;
  final SupabaseAttemptSink sink;
  final VoidCallback onSignedOut;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  late Future<List<Question>> _questions = widget.repo.assignedQuestions();

  @override
  void initState() {
    super.initState();
    widget.sink.flush(); // send any answers saved while offline
  }

  void _start(List<Question> qs) {
    final controller = PracticeController(
      questions: qs,
      recorder: MicRecorder(),
      speaker: TtsSpeaker(),
      speech: HttpSpeechApi(baseUrl: AppConfig.speechUrl, token: () => widget.repo.accessToken),
      sink: widget.sink,
    );
    Navigator.of(context).push(MaterialPageRoute(builder: (_) => PracticeScreen(controller: controller)));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('Hello, ${widget.repo.learnerCode}'),
        actions: [
          IconButton(
            tooltip: 'Sign out (teacher)',
            icon: const Icon(Icons.logout_rounded),
            onPressed: () async { await widget.repo.signOut(); widget.onSignedOut(); },
          ),
        ],
      ),
      body: FutureBuilder<List<Question>>(
        future: _questions,
        builder: (context, snap) {
          if (snap.connectionState != ConnectionState.done) return const Center(child: CircularProgressIndicator());
          if (snap.hasError) {
            return Center(
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                const Text("Can't load questions. Check the internet."),
                TextButton(onPressed: () => setState(() => _questions = widget.repo.assignedQuestions()),
                    child: const Text('Try again')),
              ]),
            );
          }
          final qs = snap.data!;
          if (qs.isEmpty) return const Center(child: Text('No practice yet. Your teacher will add some.'));
          final topics = <String, List<Question>>{};
          for (final q in qs) {
            topics.putIfAbsent(q.topicName, () => []).add(q);
          }
          return ListView(
            padding: const EdgeInsets.all(24),
            children: [
              for (final e in topics.entries) Card(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    Text(e.key, style: Theme.of(context).textTheme.titleLarge),
                    Text('${e.value.length} questions'),
                    const SizedBox(height: 16),
                    FilledButton.icon(
                      onPressed: () => _start(e.value),
                      icon: const Icon(Icons.play_arrow_rounded),
                      label: const Text('Start'),
                    ),
                  ]),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}
