import 'package:flutter/material.dart';

import '../practice/practice_controller.dart';
import 'hold_to_speak.dart';

class PracticeScreen extends StatefulWidget {
  const PracticeScreen({super.key, required this.controller});
  final PracticeController controller;

  @override
  State<PracticeScreen> createState() => _PracticeScreenState();
}

class _PracticeScreenState extends State<PracticeScreen> {
  PracticeController get c => widget.controller;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => c.readQuestion());
  }

  @override
  void dispose() {
    c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: c,
      builder: (context, _) => Scaffold(
        appBar: AppBar(
          title: Text(c.phase == Phase.finished ? 'Finished' : 'Question ${c.index + 1} of ${c.questions.length}'),
        ),
        body: SafeArea(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: c.phase == Phase.finished ? _finished(context) : _question(context),
          ),
        ),
      ),
    );
  }

  Widget _finished(BuildContext context) => Column(
        mainAxisAlignment: MainAxisAlignment.center,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Icon(Icons.emoji_events_rounded, size: 96, color: Colors.amber),
          Text('You got ${c.correctCount} out of ${c.questions.length}',
              textAlign: TextAlign.center, style: Theme.of(context).textTheme.headlineMedium),
          const SizedBox(height: 32),
          FilledButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Back')),
        ],
      );

  Widget _question(BuildContext context) {
    final q = c.current;
    final t = Theme.of(context).textTheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          header: true,
          child: Text(q.prompt, style: t.headlineSmall?.copyWith(fontWeight: FontWeight.w600)),
        ),
        if (q.isMcq && c.phase != Phase.choosing) ...[
          const SizedBox(height: 12),
          for (final o in q.options) Padding(
            padding: const EdgeInsets.symmetric(vertical: 4),
            child: Text('${o.key}.  ${o.text}', style: t.titleLarge),
          ),
        ],
        TextButton.icon(
          onPressed: c.canHearAgain ? c.hearAgain : null,
          icon: const Icon(Icons.volume_up_rounded),
          label: const Text('Hear it again'),
        ),
        if (c.message != null)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 8),
            child: Text(c.message!, style: t.titleMedium, textAlign: TextAlign.center),
          ),
        Expanded(child: Center(child: _body(context))),
      ],
    );
  }

  Widget _body(BuildContext context) {
    final t = Theme.of(context).textTheme;
    switch (c.phase) {
      case Phase.listening:
      case Phase.recording:
        return Column(mainAxisSize: MainAxisSize.min, children: [
          HoldToSpeakButton(recording: c.phase == Phase.recording, onStart: c.startRecording, onStop: c.stopRecording),
          const SizedBox(height: 24),
          if (c.canOfferTap || c.voiceTries > 0)
            OutlinedButton(onPressed: c.openTapChoices, child: const Text('Tap my answer instead')),
        ]);
      case Phase.thinking:
      case Phase.submitting:
        return const CircularProgressIndicator();
      case Phase.confirming:
        return Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text('Did you say:', style: t.titleLarge, textAlign: TextAlign.center),
          const SizedBox(height: 8),
          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(16),
                border: Border.all(color: Theme.of(context).colorScheme.primary, width: 2)),
            child: Text('“${c.heard!.readback}”', style: t.headlineMedium, textAlign: TextAlign.center),
          ),
          const SizedBox(height: 24),
          FilledButton.icon(onPressed: c.confirm, icon: const Icon(Icons.check_rounded), label: const Text("Yes, that's right")),
          const SizedBox(height: 12),
          OutlinedButton.icon(onPressed: c.reject, icon: const Icon(Icons.replay_rounded), label: const Text('Say it again')),
          if (c.canOfferTap) TextButton(onPressed: c.openTapChoices, child: const Text('Tap my answer instead')),
        ]);
      case Phase.choosing:
        final choices = c.tapChoices;
        return ListView(
          shrinkWrap: true,
          children: [
            for (var i = 0; i < choices.length; i++)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: OutlinedButton(onPressed: () => c.choose(i), child: Text(choices[i])),
              ),
            TextButton(onPressed: c.skip, child: const Text('Skip this question')),
          ],
        );
      case Phase.feedback:
        final f = c.feedback!;
        final good = f.isCorrect;
        return Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Icon(f.queued ? Icons.cloud_upload_rounded : (good ? Icons.check_circle_rounded : Icons.lightbulb_rounded),
              size: 96, color: f.queued ? Colors.blueGrey : (good ? Colors.green : Colors.orange)),
          Text(f.queued ? 'Saved! Your teacher will see it.' : (good ? 'Well done!' : 'Good try!'),
              style: t.headlineMedium, textAlign: TextAlign.center),
          if (!good && !f.queued) Text('The answer is: ${f.correctAnswer}', style: t.titleLarge, textAlign: TextAlign.center),
          if (f.explanation.isNotEmpty) Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(f.explanation, style: t.titleMedium, textAlign: TextAlign.center),
          ),
          const SizedBox(height: 24),
          FilledButton(onPressed: c.next, child: const Text('Next')),
        ]);
      case Phase.finished:
        return const SizedBox.shrink();
    }
  }
}
