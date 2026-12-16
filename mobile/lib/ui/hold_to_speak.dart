import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// A big round button: press and hold to record, release to send.
/// Also works with a single tap to start and a second tap to stop, for
/// learners who find holding difficult (motor difficulties).
class HoldToSpeakButton extends StatelessWidget {
  const HoldToSpeakButton({super.key, required this.recording, required this.onStart, required this.onStop, this.enabled = true});

  final bool recording;
  final bool enabled;
  final VoidCallback onStart;
  final VoidCallback onStop;

  @override
  Widget build(BuildContext context) {
    final color = Theme.of(context).colorScheme.primary;
    return Semantics(
      button: true,
      label: recording ? 'Recording. Let go or tap to stop.' : 'Hold to speak your answer',
      child: GestureDetector(
        onLongPressStart: enabled ? (_) { HapticFeedback.mediumImpact(); onStart(); } : null,
        onLongPressEnd: enabled ? (_) { HapticFeedback.lightImpact(); onStop(); } : null,
        onTap: enabled ? () { HapticFeedback.selectionClick(); recording ? onStop() : onStart(); } : null,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 180),
          width: recording ? 190 : 170,
          height: recording ? 190 : 170,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: enabled ? (recording ? Colors.red.shade600 : color) : Colors.grey.shade400,
            boxShadow: [BoxShadow(blurRadius: recording ? 28 : 12, color: Colors.black26)],
          ),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(recording ? Icons.stop_rounded : Icons.mic_rounded, size: 72, color: Colors.white),
              Text(recording ? 'Listening' : 'Hold to speak',
                  style: const TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.w600)),
            ],
          ),
        ),
      ),
    );
  }
}
