# 08 — Speaker pairing end-to-end

**What to build:** From the dashboard, a venue owner can pair a Hikvision IP speaker with a registered Device. The Device stores speaker credentials (delivered over the encrypted config channel), test-connects to the speaker, and can play a pre-recorded or TTS message via Hikvision ISAPI during a Noise Event. The Paired Speaker is the preferred V1 deterrent; the camera Siren remains an optional secondary deterrent.

**Blocked by:** None — can start immediately.

**Status:** ready-for-agent

- [ ] Dashboard SpeakerManager component lists, pairs, and unpairs speakers (Vitest).
- [ ] Backend speaker registry CRUD routes and `pair_speaker` / `unpair_speaker` device commands (pytest).
- [ ] Firmware SpeakerManager test-connects and plays a message against a fake HTTP speaker (PlatformIO native).
- [ ] Speaker credentials are never persisted in the cloud database.
- [ ] Noise Event schema includes `deterrent_actions` log (initialized empty by alert_handler).
- [ ] Docs updated: CONTEXT.md, ADR-0001, V1 spec, STEP 02 BOM.
