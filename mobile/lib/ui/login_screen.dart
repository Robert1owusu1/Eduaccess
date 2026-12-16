import 'package:flutter/material.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import '../services/learner_repository.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, required this.repo, required this.onSignedIn});
  final LearnerRepository repo;
  final VoidCallback onSignedIn;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _code = TextEditingController();
  final _pin = TextEditingController();
  String? _error;
  bool _busy = false;

  Future<void> _submit() async {
    setState(() { _busy = true; _error = null; });
    try {
      await widget.repo.signIn(_code.text, _pin.text);
      widget.onSignedIn();
    } on AuthException {
      setState(() => _error = 'That code or PIN is not right. Ask your teacher.');
    } catch (_) {
      setState(() => _error = "Can't connect. Check the internet and try again.");
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(28),
          children: [
            const SizedBox(height: 32),
            Text('EduAccess', style: Theme.of(context).textTheme.headlineLarge),
            const SizedBox(height: 8),
            const Text('Your teacher will help you sign in once on this phone.'),
            const SizedBox(height: 32),
            TextField(
              controller: _code,
              textCapitalization: TextCapitalization.characters,
              decoration: const InputDecoration(labelText: 'Learner code', border: OutlineInputBorder()),
              style: const TextStyle(fontSize: 24, letterSpacing: 2),
            ),
            const SizedBox(height: 16),
            TextField(
              controller: _pin,
              keyboardType: TextInputType.number,
              obscureText: true,
              maxLength: 6,
              decoration: const InputDecoration(labelText: 'PIN', border: OutlineInputBorder()),
              style: const TextStyle(fontSize: 24, letterSpacing: 6),
            ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
              ),
            FilledButton(onPressed: _busy ? null : _submit, child: Text(_busy ? 'Signing in…' : 'Start')),
          ],
        ),
      ),
    );
  }

  @override
  void dispose() {
    _code.dispose();
    _pin.dispose();
    super.dispose();
  }
}
