# Flutter platform setup (required for live video)

WebRTC and the `http://` backend/stream URLs will **silently fail** on device
without these platform settings. Apply them once.

## Android — `android/app/src/main/AndroidManifest.xml`

Inside `<manifest>`:

```xml
<uses-permission android:name="android.permission.INTERNET"/>
<uses-permission android:name="android.permission.ACCESS_NETWORK_STATE"/>
<uses-permission android:name="android.permission.CHANGE_NETWORK_STATE"/>
<!-- flutter_webrtc pulls these in; harmless for recvonly playback -->
<uses-permission android:name="android.permission.CAMERA"/>
<uses-permission android:name="android.permission.RECORD_AUDIO"/>
<uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS"/>
```

On the `<application>` tag (LAN uses plain `http://` + WHEP):

```xml
<application
    android:usesCleartextTraffic="true"
    ... >
```

Set `minSdkVersion 23` (or higher) in `android/app/build.gradle`
(`flutter_webrtc` requires it).

## iOS — `ios/Runner/Info.plist`

```xml
<key>NSCameraUsageDescription</key>
<string>Required by the WebRTC engine</string>
<key>NSMicrophoneUsageDescription</key>
<string>Required by the WebRTC engine</string>
<key>NSAppTransportSecurity</key>
<dict>
  <key>NSAllowsArbitraryLoads</key>
  <true/>
</dict>
```

Set the iOS platform to 12.0+ in `ios/Podfile`: `platform :ios, '12.0'`.

## Notes

- `usesCleartextTraffic` / `NSAllowsArbitraryLoads` are for LAN/dev over HTTP.
  In production put the backend + MediaMTX behind TLS and remove these.
- For remote (non-LAN) WebRTC, add a TURN server to `webrtcICEServers2` in
  `services/mediamtx/mediamtx.yml` and to the `iceServers` list in
  `lib/services/webrtc_player.dart`.
- The detection overlay aligns boxes to the rendered video using normalized
  coordinates, so it works at any resolution. There is a small (sub-second)
  offset between the WebRTC video and the MQTT box feed; for frame-exact
  overlays you would instead publish an annotated stream as a separate MediaMTX
  path — the client-side overlay here is the low-CPU, low-bandwidth choice.
