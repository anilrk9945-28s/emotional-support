# CareBridge AI – REST API Documentation

Base URL (local): `http://localhost:5000/api`

All protected routes require `Authorization: Bearer <access_token>`.

## Health & Integrations
- `GET /health` — API health check + live provider configuration readiness.

## Authentication (`/auth`)
- `POST /auth/register/guardian` — Register guardian account (`full_name`, `email`, `phone`, `password`, `confirm_password`, `relationship`, `terms_accepted`).
- `POST /auth/login` — Login with email & password (returns `access_token`, `refresh_token`).
- `POST /auth/login/patient` — No-email patient login with `mobile_number` + guardian-issued `access_pin`.
- `POST /auth/refresh` — Rotate access token using refresh token.
- `POST /auth/logout` — Revoke current access token (stored in `revoked_tokens`).
- `GET /auth/me` — Current authenticated user & profile.
- `DELETE /auth/account` — Permanently delete guardian account (`{"confirm": "DELETE"}`).

## Guardians (`/guardians`)
- `GET /guardians/profile` — Guardian profile.
- `PUT /guardians/profile` — Update profile, language, notification preferences.
- `GET /guardians/integrations` — Live status of external API credentials (never exposes keys).
- `GET /guardians/audit-logs` — Recent security & data access audit trail.

## Patients (`/patients`)
- `GET /patients` — List all patients managed by the guardian.
- `POST /patients` — Onboard patient (all 13+ fields + consent + auto-issued 6-digit smartphone PIN).
- `GET /patients/:id` — Patient details.
- `PUT /patients/:id` — Update patient info, language, escalation rules, consent.
- `POST /patients/:id/reset-pin` — Re-issue patient smartphone access PIN.
- `GET /patients/:id/export` — Export complete patient data JSON.
- `DELETE /patients/:id` — Permanently delete patient, records, and private media files.

## Medications (`/medications`)
- `GET /medications?patient_id=...` — List medications & schedules.
- `POST /medications` — Add guardian-entered medication & schedules (triggers idempotent event generation).
- `PUT /medications/:id` — Update medication & schedules.
- `POST /medications/:id/status` — Change status (`active`, `paused`, `deactivated`).
- `DELETE /medications/:id` — Delete medication.

## Reminders & Events (`/reminders`)
- `GET /reminders/events?patient_id=&status=&date=` — List medication events (works for guardian & patient).
- `POST /reminders/events/:id/respond` — Record patient-reported acknowledgment (`taken`, `not_taken`, `remind_later`). Automatically selects a prepared memory video on `taken`.
- `POST /reminders/events/:id/dispatch` — Manually dispatch a reminder event.
- `POST /reminders/generate-now` — Run one idempotent scheduler + escalation tick.
- `POST /reminders/preview-message` — Preview dynamic context-aware multilingual message.
- `GET /reminders/audio/:audio_id/stream` — Authenticated private audio stream.

## My Family Voice (`/voices`)
- `GET /voices/samples` — List uploaded/recorded samples.
- `POST /voices/samples` — Multipart upload (`audio`, `patient_id`, `speaker_name`, `speaker_relationship`, `language`, `consent_authorized=true`).
- `GET /voices/samples/:id/stream` — Authenticated private playback of original sample.
- `DELETE /voices/samples/:id` — Delete sample from DB & private storage.
- `GET /voices/models` — List voice models & AI disclosures.
- `POST /voices/models/clone` — Submit authorized samples to configured voice cloning provider.
- `POST /voices/models/:id/default` — Set default voice model for patient.
- `POST /voices/models/:id/revoke` — Revoke speaker consent & delete voice model.
- `POST /voices/test-synthesize` — Generate preview reminder audio.
- `GET /voices/consents` — List all voice consent records.

## Webhooks (`/webhooks`) — HMAC Verified
Requires either `X-CareBridge-Signature: <hex HMAC-SHA256>` (using `WEBHOOK_SIGNING_SECRET`) or `X-Twilio-Signature`.
- `POST /webhooks/telephony/ivr/:event_id` — Returns TwiML `<Play>`/`<Say>` + `<Gather>` for keypad DTMF (`1`/`2`/`3`).
- `POST /webhooks/telephony/dtmf/:event_id` — Processes DTMF keypad response (`1`=Taken, `2`=Not taken, `3`=Later).
- `POST /webhooks/telephony/status` — Updates call delivery logs (only confirmed calls upgrade status to `delivered`).
- `POST /webhooks/sms/status` — Updates SMS delivery logs.
- `POST /webhooks/sms/inbound` — Processes inbound SMS replies (`1`/`TAKEN`, `2`/`NO`, `3`/`LATER`).
- `GET /webhooks/media/:token` — Short-lived (5 min) signed token audio stream for Twilio `<Play>`.

## Notifications (`/notifications`)
- `GET /notifications?channel=&status=` — Guardian alert inbox & unread count.
- `POST /notifications/:id/read` / `POST /notifications/read-all`
- `POST /notifications/:id/retry` — Retry failed/unconfigured alert.
- `GET /notifications/calls` — Outbound IVR telephony call logs.

## Family Memories & AI Videos (`/memories`)
- `GET /memories?patient_id=` — List family memories.
- `POST /memories` — Upload photo/video/text memory (requires `consent_confirmed=true`).
- `GET /memories/:id/media` — Authenticated private media stream.
- `DELETE /memories/:id` — Delete memory and private file.
- `GET /memories/videos?patient_id=` — List prepared emotional memory videos / storyboards.
- `POST /memories/videos/prepare` — Prepare a memory video from approved media.
- `GET /memories/videos/:id/stream` — Authenticated MP4 stream (when rendered via FFmpeg/external API).
- `POST /memories/videos/:id/played` — Track playback count & timestamp.

## Reports (`/reports`)
- `GET /reports/dashboard?patient_id=` — Real DB metrics, upcoming schedule, notifications, patient statuses.
- `GET /reports/trends?period=weekly|monthly&patient_id=` — Daily acknowledgment trend series.
- `GET /reports/export-csv?patient_id=` — Download CSV medication report.

## Emergency & SOS (`/emergency`)
- `GET /emergency/contacts?patient_id=` — List emergency contacts.
- `POST /emergency/contacts`, `PUT /emergency/contacts/:id`, `DELETE /emergency/contacts/:id`
- `POST /emergency/sos` — Trigger urgent guardian SOS alerts + returns India emergency numbers (`112` / `108`).

## Multilingual (`/i18n`)
- `GET /i18n/languages` — Supported languages (`en`, `kn`, `hi`, `ta`, `te`) & emotional tones.
- `GET /i18n/patient-strings/:lang` — Natural patient-facing UI labels.
- `GET|POST /i18n/preview` — Full preview of reminder, SMS, IVR script, video narration, and patient UI.
