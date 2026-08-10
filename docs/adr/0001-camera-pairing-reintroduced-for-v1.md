# Camera pairing reintroduced for V1; device hardware stays audio-only

`STEP 05` removed cameras from the MVP because *integrated* camera hardware raised BOM from ~€18 to €95+ and created indoor privacy (GDPR) problems. We are reintroducing cameras for V1 — but only as an **optional network pairing with cameras the customer already owns** (ONVIF: Hikvision, Dahua, Reolink, …). The Device hardware is final: **ESP32-S3 + microphone only**, no camera, relay, siren, or speaker in the box.

This dissolves the original objections (no camera or speaker BOM cost on our side; the customer already accepted the privacy posture of their own cameras) while unlocking recording triggers and deterrent activation through the Paired Camera's or Paired Speaker's own hardware. Venues that already run cameras (bars, construction sites, yards) become a target segment alongside the original privacy-first indoor market, which keeps working unchanged in Audio-Only Mode.

## Speaker decision

Following the research note `docs/research/2026-08-05-neighbor-notification-camera-vs-speaker.md`, V1 uses a **Paired Speaker** (e.g., Hikvision IP speaker) as the preferred direct deterrent. A Paired Speaker plays targeted, volume- and time-controlled spoken warnings. The camera Siren/strobe is kept as a secondary option for high-risk outdoor zones. The Device hardware remains audio-only: the speaker is a customer-owned network accessory, never hardware inside the Device box.

## Consequences

- `STEP 05 — CAMERA_SYSTEM.md` is superseded: cameras return, but never as device hardware — only as Paired Cameras.
- `STEP 06 — AI_ENGINE.md` (AI classification deferred) is back under discussion in the ongoing grilling session.
- Every camera-dependent feature (recording trigger, siren) must be deliverable through the Paired Camera's network API or degrade gracefully to Audio-Only behaviour.
- A new **Paired Speaker** registry is added alongside the Paired Camera registry. Speaker credentials follow the same flow as camera credentials: entered in the dashboard, delivered to the Device over the encrypted config channel, and never persisted in the cloud database.
- Deterrent rules (threshold, active hours, max duration, cooldown) apply to whichever deterrent is configured; the Device decides which paired accessory fires the warning.
