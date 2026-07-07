import 'package:flutter/material.dart';

import '../config.dart';

/// The single place to point the app at a backend — Development, LAN, Remote, or
/// Cloud. Persists across launches; REST picks it up immediately, live streams on
/// their next (re)connect.
class ServerSettingsScreen extends StatefulWidget {
  const ServerSettingsScreen({super.key});

  @override
  State<ServerSettingsScreen> createState() => _ServerSettingsScreenState();
}

class _ServerSettingsScreenState extends State<ServerSettingsScreen> {
  final _form = GlobalKey<FormState>();
  late final TextEditingController _host;
  late final TextEditingController _backend;
  late final TextEditingController _webrtc;
  late final TextEditingController _hls;
  late final TextEditingController _mqtt;
  late bool _secure;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    final c = ServerConfig.instance;
    _host = TextEditingController(text: c.host);
    _backend = TextEditingController(text: c.backendPort.toString());
    _webrtc = TextEditingController(text: c.webrtcPort.toString());
    _hls = TextEditingController(text: c.hlsPort.toString());
    _mqtt = TextEditingController(text: c.mqttPort.toString());
    _secure = c.secure;
  }

  @override
  void dispose() {
    for (final c in [_host, _backend, _webrtc, _hls, _mqtt]) {
      c.dispose();
    }
    super.dispose();
  }

  int _port(TextEditingController c, int fallback) =>
      int.tryParse(c.text.trim()) ?? fallback;

  Future<void> _save() async {
    if (!(_form.currentState?.validate() ?? false)) return;
    setState(() => _saving = true);
    await ServerConfig.instance.update(
      host: _host.text.trim(),
      secure: _secure,
      backendPort: _port(_backend, 8000),
      webrtcPort: _port(_webrtc, 8889),
      hlsPort: _port(_hls, 8888),
      mqttPort: _port(_mqtt, 1883),
    );
    if (!mounted) return;
    setState(() => _saving = false);
    ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
      content: Text('Server saved. Re-login to reconnect live streams.'),
    ));
    Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Server configuration')),
      body: Form(
        key: _form,
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Text('Backend URL: ${AppConfig.backendBaseUrl}',
                style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: 16),
            TextFormField(
              controller: _host,
              decoration: const InputDecoration(
                labelText: 'Server host / IP / domain',
                hintText: 'e.g. 192.168.1.5  or  cam.example.com',
                border: OutlineInputBorder(),
              ),
              autocorrect: false,
              validator: (v) =>
                  (v == null || v.trim().isEmpty) ? 'Required' : null,
            ),
            const SizedBox(height: 12),
            SwitchListTile(
              value: _secure,
              onChanged: (v) => setState(() => _secure = v),
              title: const Text('Use HTTPS / WSS (TLS)'),
              subtitle: const Text('Enable for a remote/cloud server behind TLS'),
              contentPadding: EdgeInsets.zero,
            ),
            const SizedBox(height: 8),
            Row(children: [
              Expanded(child: _portField(_backend, 'Backend port')),
              const SizedBox(width: 12),
              Expanded(child: _portField(_mqtt, 'MQTT port')),
            ]),
            const SizedBox(height: 12),
            Row(children: [
              Expanded(child: _portField(_webrtc, 'WebRTC port')),
              const SizedBox(width: 12),
              Expanded(child: _portField(_hls, 'HLS port')),
            ]),
            const SizedBox(height: 24),
            FilledButton.icon(
              onPressed: _saving ? null : _save,
              icon: _saving
                  ? const SizedBox(
                      width: 16, height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2))
                  : const Icon(Icons.save_outlined),
              label: const Text('Save configuration'),
            ),
          ],
        ),
      ),
    );
  }

  Widget _portField(TextEditingController c, String label) => TextFormField(
        controller: c,
        keyboardType: TextInputType.number,
        decoration: InputDecoration(
          labelText: label,
          border: const OutlineInputBorder(),
        ),
        validator: (v) =>
            (int.tryParse((v ?? '').trim()) == null) ? 'Number' : null,
      );
}
