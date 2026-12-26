import hashlib
import hmac
import io
import json
from datetime import datetime, timedelta, timezone, date
from app.extensions import db
from app.models import MedicationEvent, NotificationLog, Patient, VoiceSample
from app.services.scheduler_service import generate_upcoming_events, process_due_and_escalations
from tests.conftest import register_guardian_helper, auth_headers


def _sign(secret: str, raw_body: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def _create_patient(client, token, **overrides):
    payload = {
        "full_name": "Lakshmi Devi",
        "affectionate_name": "Amma",
        "age": 72,
        "mobile_number": "+919800011122",
        "preferred_language": "kn",
        "device_type": "keypad",
        "relationship_with_guardian": "Mother",
        "emergency_contact_name": "Ramesh",
        "emergency_contact_number": "+919800099988",
        "communication_preference": "voice_call",
        "reminder_delivery_preference": "ivr_and_sms",
        "emotional_tone": "loving",
        "timezone": "Asia/Kolkata",
        "consent_status": "granted",
        "consent_method": "verbal_recorded",
        "access_pin": "2468",
    }
    payload.update(overrides)
    resp = client.post("/api/patients", json=payload, headers=auth_headers(token))
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def _create_medication(client, token, patient_id, times=None):
    times = times or [{"slot_label": "morning", "reminder_time": "08:00"}]
    resp = client.post(
        "/api/medications",
        json={
            "patient_id": patient_id,
            "medicine_name": "Blood Pressure Tablet",
            "dosage": "1 tablet as prescribed",
            "instructions": "After breakfast",
            "start_date": (date.today() - timedelta(days=1)).isoformat(),
            "frequency": "daily",
            "schedules": times,
        },
        headers=auth_headers(token),
    )
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()["medication"]


def test_guardian_register_login_refresh_logout(client):
    # Reject missing terms consent
    bad = client.post("/api/auth/register/guardian", json={
        "full_name": "No Consent",
        "email": "no@example.com",
        "phone": "+919876543210",
        "password": "StrongPassword123!",
        "confirm_password": "StrongPassword123!",
        "terms_accepted": False,
    })
    assert bad.status_code == 400

    reg = register_guardian_helper(client)
    assert reg["guardian"]["email"] == "priya@example.com"

    # Duplicate email rejected
    dup = client.post("/api/auth/register/guardian", json={
        "full_name": "Priya Two",
        "email": "priya@example.com",
        "phone": "+919876543210",
        "password": "StrongPassword123!",
        "confirm_password": "StrongPassword123!",
        "terms_accepted": True,
    })
    assert dup.status_code == 409

    # Login
    login = client.post("/api/auth/login", json={
        "email": "priya@example.com",
        "password": "StrongPassword123!",
    })
    assert login.status_code == 200
    tokens = login.get_json()

    # Refresh
    ref = client.post("/api/auth/refresh", headers=auth_headers(tokens["refresh_token"]))
    assert ref.status_code == 200
    assert ref.get_json()["access_token"]

    # Logout revokes access token
    out = client.post("/api/auth/logout", headers=auth_headers(tokens["access_token"]))
    assert out.status_code == 200
    me_after = client.get("/api/auth/me", headers=auth_headers(tokens["access_token"]))
    assert me_after.status_code == 401


def test_multiple_patients_and_no_email_patient_login(client):
    reg = register_guardian_helper(client)
    token = reg["access_token"]

    p1 = _create_patient(client, token, full_name="Lakshmi Devi", mobile_number="+919800011122", access_pin="1234")
    p2 = _create_patient(client, token, full_name="Narayan Rao", mobile_number="+919800033344", device_type="smartphone", access_pin="5678")

    listing = client.get("/api/patients", headers=auth_headers(token))
    assert listing.status_code == 200
    assert len(listing.get_json()["patients"]) == 2

    # Patient logs in using mobile + PIN (no email required)
    plogin = client.post("/api/auth/login/patient", json={
        "mobile_number": "+919800033344",
        "access_pin": "5678",
    })
    assert plogin.status_code == 200
    assert plogin.get_json()["patient"]["id"] == p2["patient"]["id"]

    # Wrong PIN denied
    bad = client.post("/api/auth/login/patient", json={
        "mobile_number": "+919800011122",
        "access_pin": "0000",
    })
    assert bad.status_code == 401

    # Patient cannot access guardian routes
    forbidden = client.get("/api/patients", headers=auth_headers(plogin.get_json()["access_token"]))
    assert forbidden.status_code == 403


def test_medication_creation_idempotent_scheduling_and_timezone(client, app):
    reg = register_guardian_helper(client)
    token = reg["access_token"]
    p_ist = _create_patient(client, token, timezone="Asia/Kolkata")
    p_ny = _create_patient(client, token, full_name="Uncle Joe", mobile_number="+12125551234", timezone="America/New_York")

    _create_medication(client, token, p_ist["patient"]["id"], [{"slot_label": "morning", "reminder_time": "08:00"}])
    _create_medication(client, token, p_ny["patient"]["id"], [{"slot_label": "morning", "reminder_time": "08:00"}])

    with app.app_context():
        generate_upcoming_events(horizon_hours=48)
        count1 = MedicationEvent.query.count()
        # Running scheduler again must NOT create duplicates
        generate_upcoming_events(horizon_hours=48)
        count2 = MedicationEvent.query.count()
        assert count1 == count2 and count1 >= 2

        ev_ist = MedicationEvent.query.filter_by(patient_id=p_ist["patient"]["id"]).first()
        ev_ny = MedicationEvent.query.filter_by(patient_id=p_ny["patient"]["id"]).first()
        # 08:00 IST != 08:00 New York in UTC
        assert ev_ist.scheduled_for_utc.hour != ev_ny.scheduled_for_utc.hour


def test_acknowledgment_not_taken_alert_and_memory_video(client, app):
    reg = register_guardian_helper(client)
    token = reg["access_token"]
    p = _create_patient(client, token, device_type="smartphone")
    pid = p["patient"]["id"]
    med = _create_medication(client, token, pid)

    with app.app_context():
        ev = MedicationEvent(
            patient_id=pid,
            medication_id=med["id"],
            schedule_id=med["schedules"][0]["id"],
            slot_label="morning",
            scheduled_for_utc=datetime.now(timezone.utc),
            scheduled_local_date=date.today().isoformat(),
            scheduled_local_time="08:00",
            status="sent",
            notification_sent_at=datetime.now(timezone.utc),
        )
        db.session.add(ev)
        db.session.commit()
        ev_id = ev.id

    # Patient logs in and confirms medicine taken
    plogin = client.post("/api/auth/login/patient", json={"mobile_number": "+919800011122", "access_pin": "2468"})
    ptoken = plogin.get_json()["access_token"]

    ack = client.post(
        f"/api/reminders/events/{ev_id}/respond",
        json={"response_type": "taken"},
        headers=auth_headers(ptoken),
    )
    assert ack.status_code == 200
    data = ack.get_json()
    assert data["event"]["status"] == "acknowledged_taken"
    assert data["memory_video"] is not None  # Prepared video/storyboard returned immediately
    assert "not medically verified" in data["disclaimer"].lower()

    # Now create another event & report not taken -> must alert guardian
    with app.app_context():
        ev2 = MedicationEvent(
            patient_id=pid,
            medication_id=med["id"],
            schedule_id=med["schedules"][0]["id"],
            slot_label="evening",
            scheduled_for_utc=datetime.now(timezone.utc) + timedelta(minutes=1),
            scheduled_local_date=date.today().isoformat(),
            scheduled_local_time="18:00",
            status="sent",
            notification_sent_at=datetime.now(timezone.utc),
        )
        db.session.add(ev2)
        db.session.commit()
        ev2_id = ev2.id

    resp_no = client.post(
        f"/api/reminders/events/{ev2_id}/respond",
        json={"response_type": "not_taken"},
        headers=auth_headers(ptoken),
    )
    assert resp_no.status_code == 200
    assert resp_no.get_json()["event"]["status"] == "reported_not_taken"

    notifs = client.get("/api/notifications", headers=auth_headers(token))
    assert any(n["alert_type"] == "reported_not_taken" for n in notifs.get_json()["notifications"])


def test_dtmf_webhook_signature_and_processing(client, app):
    reg = register_guardian_helper(client)
    token = reg["access_token"]
    p = _create_patient(client, token)
    med = _create_medication(client, token, p["patient"]["id"])

    with app.app_context():
        ev = MedicationEvent(
            patient_id=p["patient"]["id"],
            medication_id=med["id"],
            schedule_id=med["schedules"][0]["id"],
            slot_label="morning",
            scheduled_for_utc=datetime.now(timezone.utc),
            scheduled_local_date=date.today().isoformat(),
            scheduled_local_time="08:00",
            status="sent",
            notification_sent_at=datetime.now(timezone.utc),
        )
        db.session.add(ev)
        db.session.commit()
        ev_id = ev.id

    body = json.dumps({"Digits": "3"}).encode("utf-8")
    # Unsigned webhook MUST be rejected
    bad = client.post(f"/api/webhooks/telephony/dtmf/{ev_id}", data=body, content_type="application/json")
    assert bad.status_code == 401

    # Properly HMAC-signed DTMF "3" -> deferred
    sig = _sign(app.config["WEBHOOK_SIGNING_SECRET"], body)
    ok = client.post(
        f"/api/webhooks/telephony/dtmf/{ev_id}",
        data=body,
        content_type="application/json",
        headers={"X-CareBridge-Signature": sig},
    )
    assert ok.status_code == 200
    assert ok.get_json()["event"]["status"] == "deferred"

    # DTMF "1" -> acknowledged_taken
    body1 = json.dumps({"Digits": "1"}).encode("utf-8")
    sig1 = _sign(app.config["WEBHOOK_SIGNING_SECRET"], body1)
    ok1 = client.post(
        f"/api/webhooks/telephony/dtmf/{ev_id}",
        data=body1,
        content_type="application/json",
        headers={"X-CareBridge-Signature": sig1},
    )
    assert ok1.status_code == 200
    assert ok1.get_json()["event"]["status"] == "acknowledged_taken"
    assert ok1.get_json()["event"]["response_channel"] == "ivr_dtmf"


def test_no_response_escalation_and_deduplication(client, app):
    reg = register_guardian_helper(client)
    token = reg["access_token"]
    p = _create_patient(client, token, response_wait_minutes=5, followup_wait_minutes=5)
    med = _create_medication(client, token, p["patient"]["id"])

    past = datetime.now(timezone.utc) - timedelta(minutes=40)
    with app.app_context():
        ev = MedicationEvent(
            patient_id=p["patient"]["id"],
            medication_id=med["id"],
            schedule_id=med["schedules"][0]["id"],
            slot_label="morning",
            scheduled_for_utc=past,
            scheduled_local_date=past.strftime("%Y-%m-%d"),
            scheduled_local_time="08:00",
            status="sent",
            notification_sent_at=past,
            followup_sent_at=past + timedelta(minutes=10),
        )
        db.session.add(ev)
        db.session.commit()

        stats = process_due_and_escalations()
        assert stats["escalated"] == 1
        # Running again must NOT send duplicate alerts
        stats2 = process_due_and_escalations()
        assert stats2["escalated"] == 0

        alerts = NotificationLog.query.filter_by(alert_type="no_response", channel="dashboard").all()
        assert len(alerts) == 1
        assert "not prove" in alerts[0].body.lower()


def test_voice_consent_validation_and_media_access_protection(client):
    g1 = register_guardian_helper(client, email="g1@example.com")
    g2 = register_guardian_helper(client, email="g2@example.com")
    p1 = _create_patient(client, g1["access_token"])
    pid = p1["patient"]["id"]

    # Reject voice upload without explicit consent
    no_consent = client.post(
        "/api/voices/samples",
        data={
            "patient_id": pid,
            "speaker_name": "Priya",
            "speaker_relationship": "Daughter",
            "language": "kn",
            "consent_authorized": "false",
            "audio": (io.BytesIO(b"RIFF....WAVEfmt "), "sample.wav", "audio/wav"),
        },
        content_type="multipart/form-data",
        headers=auth_headers(g1["access_token"]),
    )
    assert no_consent.status_code == 400

    # Accept upload with explicit consent
    ok_upload = client.post(
        "/api/voices/samples",
        data={
            "patient_id": pid,
            "speaker_name": "Priya",
            "speaker_relationship": "Daughter",
            "language": "kn",
            "consent_authorized": "true",
            "audio": (io.BytesIO(b"RIFF0000WAVEfmt "), "sample.wav", "audio/wav"),
        },
        content_type="multipart/form-data",
        headers=auth_headers(g1["access_token"]),
    )
    assert ok_upload.status_code == 201
    sample_id = ok_upload.get_json()["sample"]["id"]

    # Unauthenticated access to private recording -> 401
    assert client.get(f"/api/voices/samples/{sample_id}/stream").status_code == 401

    # Different guardian g2 cannot access g1's patient OR private audio -> 403/404
    assert client.get(f"/api/patients/{pid}", headers=auth_headers(g2["access_token"])).status_code == 404
    assert client.get(f"/api/voices/samples/{sample_id}/stream", headers=auth_headers(g2["access_token"])).status_code == 403

    # Owner g1 CAN stream private recording
    assert client.get(f"/api/voices/samples/{sample_id}/stream", headers=auth_headers(g1["access_token"])).status_code == 200

    # Attempting clone without provider API key honestly returns 'unconfigured' (NOT fake 'ready')
    clone_resp = client.post(
        "/api/voices/models/clone",
        json={"patient_id": pid, "sample_ids": [sample_id], "display_name": "Priya Voice"},
        headers=auth_headers(g1["access_token"]),
    )
    assert clone_resp.status_code == 202
    model_id = clone_resp.get_json()["model"]["id"]
    assert clone_resp.get_json()["model"]["status"] == "unconfigured"

    # Revoke voice consent & verify status changes to revoked
    rev = client.post(
        f"/api/voices/models/{model_id}/revoke",
        json={"reason": "Speaker requested removal"},
        headers=auth_headers(g1["access_token"]),
    )
    assert rev.status_code == 200
    assert rev.get_json()["model"]["status"] == "revoked"


def test_memories_reports_i18n_and_sos(client):
    reg = register_guardian_helper(client)
    token = reg["access_token"]
    p = _create_patient(client, token, device_type="smartphone", preferred_language="te")
    pid = p["patient"]["id"]

    # Multilingual preview for all 5 languages
    for lang in ("en", "kn", "hi", "ta", "te"):
        prev = client.post("/api/i18n/preview", json={"language": lang, "slot_label": "morning"})
        assert prev.status_code == 200
        assert prev.get_json()["preview"]["message_text"]
        assert prev.get_json()["preview"]["sms_text"]
        assert prev.get_json()["preview"]["video_narration"]

    # Memory upload requires consent_confirmed
    no_mem_consent = client.post(
        "/api/memories",
        json={"patient_id": pid, "title": "Festival", "emotional_message": "Happy times", "consent_confirmed": False},
        headers=auth_headers(token),
    )
    assert no_mem_consent.status_code == 400

    ok_mem = client.post(
        "/api/memories",
        json={"patient_id": pid, "title": "Festival", "emotional_message": "Happy times", "consent_confirmed": True},
        headers=auth_headers(token),
    )
    assert ok_mem.status_code == 201

    # Prepare emotional memory video storyboard honestly
    vid = client.post(
        "/api/memories/videos/prepare",
        json={"patient_id": pid, "title": "For Amma", "language": "te"},
        headers=auth_headers(token),
    )
    assert vid.status_code == 201
    assert vid.get_json()["video"]["is_ai_generated"] is True
    assert vid.get_json()["video"]["status"] in ("storyboard_ready", "ready")

    # Dashboard & trends return live DB counts
    dash = client.get("/api/reports/dashboard", headers=auth_headers(token))
    assert dash.status_code == 200
    assert dash.get_json()["stats"]["total_patients"] == 1

    trends = client.get("/api/reports/trends?period=weekly", headers=auth_headers(token))
    assert trends.status_code == 200
    assert len(trends.get_json()["series"]) == 7

    # CSV export works
    csv_res = client.get("/api/reports/export-csv", headers=auth_headers(token))
    assert csv_res.status_code == 200
    assert "Event ID" in csv_res.data.decode("utf-8")

    # SOS alert records & notifies guardian
    plogin = client.post("/api/auth/login/patient", json={"mobile_number": "+919800011122", "access_pin": "2468"})
    ptoken = plogin.get_json()["access_token"]
    sos = client.post("/api/emergency/sos", json={"message": "Need help"}, headers=auth_headers(ptoken))
    assert sos.status_code == 200
    assert sos.get_json()["emergency_numbers_india"]["national_emergency"] == "112"
    notifs = client.get("/api/notifications", headers=auth_headers(token))
    assert any(n["alert_type"] == "sos_alert" for n in notifs.get_json()["notifications"])


def test_reauthorize_voice_default_note_tones_and_scripted_video(client):
    from app.services.security import normalize_e164_phone

    assert normalize_e164_phone("9538424599") == "+919538424599"
    assert normalize_e164_phone("+919538424599") == "+919538424599"

    reg = register_guardian_helper(client)
    token = reg["access_token"]
    p = _create_patient(client, token, device_type="smartphone", preferred_language="kn")
    pid = p["patient"]["id"]
    _create_medication(client, token, pid)

    # Upload sample, attach as real voice note, then test rich emotional tones
    up = client.post(
        "/api/voices/samples",
        data={
            "patient_id": pid,
            "speaker_name": "Sani",
            "speaker_relationship": "Daughter",
            "language": "kn",
            "consent_authorized": "true",
            "audio": (io.BytesIO(b"RIFF0000WAVEfmt "), "sani.wav", "audio/wav"),
        },
        content_type="multipart/form-data",
        headers=auth_headers(token),
    )
    assert up.status_code == 201
    sample_id = up.get_json()["sample"]["id"]

    # Attach as active real voice note for patient reminders
    attach = client.post(f"/api/voices/samples/{sample_id}/set-default-note", headers=auth_headers(token))
    assert attach.status_code == 200
    assert attach.get_json()["sample"]["is_default_note"] is True

    # Generate custom loving/caring/playful reminder text
    synth = client.post(
        "/api/voices/test-synthesize",
        json={
            "patient_id": pid,
            "language": "en",
            "slot_label": "morning",
            "emotional_tone": "playful_joyful",
            "medicine_name": "tablets",
            "custom_note": "Drink warm water after breakfast!",
        },
        headers=auth_headers(token),
    )
    assert synth.status_code == 202
    assert "Drink warm water after breakfast!" in synth.get_json()["text"]
    assert "champion" in synth.get_json()["text"]

    # Re-authorize endpoint works cleanly
    reauth = client.post(
        f"/api/voices/samples/{sample_id}/reauthorize",
        json={"consent_authorized": True},
        headers=auth_headers(token),
    )
    assert reauth.status_code == 200
    assert reauth.get_json()["sample"]["consent_status"] == "active"

    # 2-line moment -> scripted 5-scene memory video
    scripted = client.post(
        "/api/memories/videos/generate-scripted",
        json={
            "patient_id": pid,
            "line1": "Decorating the home on Diwali with my family",
            "line2": "We lit diyas together and shared sweets with Amma",
            "language": "en",
            "emotional_tone": "joyful",
        },
        headers=auth_headers(token),
    )
    assert scripted.status_code == 201
    vid = scripted.get_json()["video"]
    assert len(vid["subtitles"]) == 5
    assert vid["subtitles"][1]["text"] == "Decorating the home on Diwali with my family"
    assert scripted.get_json()["script"]["theme"] == "festive_glow"


def test_email_recipient_separation_patient_vs_guardian(client, app, monkeypatch):
    """Ensure medication reminders email PATIENT only, never guardian, while alerts email guardian."""
    from unittest.mock import MagicMock
    from app.providers.base import ProviderResult
    from app.services.scheduler_service import dispatch_event

    sent_emails = []

    class FakeEmailProvider:
        provider = "smtp"
        is_configured = True

        def send_email(self, to_email, subject, body):
            sent_emails.append({"to": to_email, "subject": subject, "body": body})
            return ProviderResult(ok=True, status="sent", provider="smtp", message="Sent (test stub)")

    monkeypatch.setattr("app.services.notification_service.get_email_provider", lambda: FakeEmailProvider())

    # Guardian and Patient have TWO DIFFERENT email addresses
    reg = register_guardian_helper(client, email="guardian.owner@example.com", name="Guardian Owner")
    gtoken = reg["access_token"]

    p_with_email = _create_patient(
        client,
        gtoken,
        full_name="Patient Lakshmi",
        email="patient.lakshmi@example.com",
        mobile_number="+919800011122",
        access_pin="1111",
    )
    pid = p_with_email["patient"]["id"]
    med = _create_medication(client, gtoken, pid)

    with app.app_context():
        ev = MedicationEvent(
            patient_id=pid,
            medication_id=med["id"],
            schedule_id=med["schedules"][0]["id"],
            slot_label="morning",
            scheduled_for_utc=datetime.now(timezone.utc),
            scheduled_local_date=date.today().isoformat(),
            scheduled_local_time="08:00",
            status="scheduled",
        )
        db.session.add(ev)
        db.session.commit()
        ev_id = ev.id

        # 1. Dispatch medication reminder -> MUST go ONLY to patient email!
        sent_emails.clear()
        dispatch_event(ev)
        assert [e["to"] for e in sent_emails] == ["patient.lakshmi@example.com"]
        assert "Medicine Time Reminder" in sent_emails[0]["subject"]
        assert not any(e["to"] == "guardian.owner@example.com" for e in sent_emails)

        # Guardian received ONLY a dashboard log (no email!) for the reminder dispatch
        disp_logs = NotificationLog.query.filter_by(event_id=ev_id, alert_type="reminder_dispatched").all()
        assert len(disp_logs) == 1
        assert disp_logs[0].channel == "dashboard"

    # 2. Patient confirms dose taken -> guardian email gets dose confirmation alert!
    sent_emails.clear()
    plogin = client.post("/api/auth/login/patient", json={"mobile_number": "+919800011122", "access_pin": "1111"})
    ptoken = plogin.get_json()["access_token"]
    ack = client.post(
        f"/api/reminders/events/{ev_id}/respond",
        json={"response_type": "taken"},
        headers=auth_headers(ptoken),
    )
    assert ack.status_code == 200
    assert [e["to"] for e in sent_emails] == ["guardian.owner@example.com"]
    assert "Dose Confirmed" in sent_emails[0]["subject"]

    # 3. Missed medication (no_response) -> guardian email gets missed alert!
    past = datetime.now(timezone.utc) - timedelta(minutes=45)
    with app.app_context():
        ev_missed = MedicationEvent(
            patient_id=pid,
            medication_id=med["id"],
            schedule_id=med["schedules"][0]["id"],
            slot_label="night",
            scheduled_for_utc=past,
            scheduled_local_date=past.strftime("%Y-%m-%d"),
            scheduled_local_time="21:00",
            status="sent",
            notification_sent_at=past,
            followup_sent_at=past + timedelta(minutes=15),
        )
        db.session.add(ev_missed)
        db.session.commit()
        sent_emails.clear()
        process_due_and_escalations()
        assert any(e["to"] == "guardian.owner@example.com" and "Alert" in e["subject"] for e in sent_emails)
        assert not any(e["to"] == "patient.lakshmi@example.com" for e in sent_emails)

    # 4. Patient WITHOUT email -> logs clear error & NEVER falls back to guardian email!
    p_no_email = _create_patient(
        client,
        gtoken,
        full_name="No Email Patient",
        email="",
        mobile_number="+919800055566",
    )
    p2_id = p_no_email["patient"]["id"]
    med2 = _create_medication(client, gtoken, p2_id)
    with app.app_context():
        ev2 = MedicationEvent(
            patient_id=p2_id,
            medication_id=med2["id"],
            schedule_id=med2["schedules"][0]["id"],
            slot_label="afternoon",
            scheduled_for_utc=datetime.now(timezone.utc),
            scheduled_local_date=date.today().isoformat(),
            scheduled_local_time="13:00",
            status="scheduled",
        )
        db.session.add(ev2)
        db.session.commit()
        ev2_id = ev2.id
        sent_emails.clear()
        dispatch_event(ev2)
        # ZERO emails sent — guardian did NOT receive patient's reminder!
        assert sent_emails == []
        fail_log = NotificationLog.query.filter_by(event_id=ev2_id, alert_type="patient_reminder_email").first()
        assert fail_log is not None
        assert fail_log.status == "failed"
        assert fail_log.recipient is None
        assert "missing" in fail_log.error_message.lower()


def test_web_push_patient_subscription_multidevice_and_expiry(client, app, monkeypatch):
    from types import SimpleNamespace
    from pywebpush import WebPushException
    from app.models import PushSubscription
    from app.services.scheduler_service import dispatch_event

    app.config["VAPID_PUBLIC_KEY"] = "TEST_PUBLIC_KEY_ONLY"
    app.config["VAPID_PRIVATE_KEY"] = "TEST_PRIVATE_KEY_SECRET"
    app.config["VAPID_CLAIMS_SUB"] = "mailto:test@example.com"

    # 1. Public key endpoint exposes ONLY public key (never private key)
    pk = client.get("/api/push/vapid-public-key")
    assert pk.status_code == 200
    assert pk.get_json()["configured"] is True
    assert pk.get_json()["public_key"] == "TEST_PUBLIC_KEY_ONLY"
    assert "TEST_PRIVATE_KEY_SECRET" not in pk.data.decode("utf-8")

    reg = register_guardian_helper(client, email="guard.push@example.com")
    gtoken = reg["access_token"]
    p = _create_patient(
        client,
        gtoken,
        email="pat.push@example.com",
        mobile_number="+919811122233",
        access_pin="4321",
    )
    pid = p["patient"]["id"]
    med = _create_medication(client, gtoken, pid)

    # 2. Guardian JWT MUST be forbidden from subscribing as a patient
    g_sub = client.post(
        "/api/push/subscribe",
        json={"endpoint": "https://fcm.googleapis.com/fcm/send/guardian", "keys": {"p256dh": "a", "auth": "b"}},
        headers=auth_headers(gtoken),
    )
    assert g_sub.status_code == 403

    # 3. Patient subscribes TWO devices
    plogin = client.post("/api/auth/login/patient", json={"mobile_number": "+919811122233", "access_pin": "4321"})
    ptoken = plogin.get_json()["access_token"]

    s1 = client.post(
        "/api/push/subscribe",
        json={"endpoint": "https://fcm.googleapis.com/fcm/send/device-1", "keys": {"p256dh": "k1", "auth": "a1"}},
        headers=auth_headers(ptoken),
    )
    assert s1.status_code == 201
    s2 = client.post(
        "/api/push/subscribe",
        json={"endpoint": "https://fcm.googleapis.com/fcm/send/device-2-expired", "keys": {"p256dh": "k2", "auth": "a2"}},
        headers=auth_headers(ptoken),
    )
    assert s2.status_code == 201
    assert s2.get_json()["active_devices"] == 2

    # 4. Dispatch medication reminder: device-1 succeeds, device-2 returns HTTP 410 (expired) -> auto-deactivated
    pushed_endpoints = []

    def fake_webpush(subscription_info, data, vapid_private_key, vapid_claims, ttl=3600):
        ep = subscription_info["endpoint"]
        pushed_endpoints.append(ep)
        if "expired" in ep:
            resp = SimpleNamespace(status_code=410, text="Gone")
            raise WebPushException("Subscription expired", response=resp)
        return SimpleNamespace(status_code=201)

    monkeypatch.setattr("pywebpush.webpush", fake_webpush)

    with app.app_context():
        ev = MedicationEvent(
            patient_id=pid,
            medication_id=med["id"],
            schedule_id=med["schedules"][0]["id"],
            slot_label="morning",
            scheduled_for_utc=datetime.now(timezone.utc),
            scheduled_local_date=date.today().isoformat(),
            scheduled_local_time="08:00",
            status="scheduled",
        )
        db.session.add(ev)
        db.session.commit()
        dispatch_event(ev)

        assert len(pushed_endpoints) == 2
        active = PushSubscription.query.filter_by(patient_id=pid, is_active=True).all()
        inactive = PushSubscription.query.filter_by(patient_id=pid, is_active=False).all()
        assert len(active) == 1 and active[0].endpoint.endswith("device-1")
        assert len(inactive) == 1 and inactive[0].endpoint.endswith("device-2-expired")


def test_interactive_push_action_buttons_auth_dedupe_and_defer(client, app, monkeypatch):
    """Test TAKEN, I WILL TAKE (10m defer + re-respond), NOT TAKEN, duplicate blocking, and ownership."""
    from app.providers.base import ProviderResult
    from app.services.security import create_push_action_token

    sent_emails = []

    class FakeEmail:
        provider = "smtp"
        is_configured = True

        def send_email(self, to_email, subject, body):
            sent_emails.append({"to": to_email, "subject": subject})
            return ProviderResult(ok=True, status="sent", provider="smtp", message="ok")

    monkeypatch.setattr("app.services.notification_service.get_email_provider", lambda: FakeEmail())

    reg = register_guardian_helper(client, email="guard.act@example.com")
    gtoken = reg["access_token"]
    p1 = _create_patient(client, gtoken, full_name="Patient One", email="p1@example.com", mobile_number="+919800010001")
    p2 = _create_patient(client, gtoken, full_name="Patient Two", email="p2@example.com", mobile_number="+919800020002")
    p1_id = p1["patient"]["id"]
    p2_id = p2["patient"]["id"]
    med1 = _create_medication(client, gtoken, p1_id)

    with app.app_context():
        ev = MedicationEvent(
            patient_id=p1_id,
            medication_id=med1["id"],
            schedule_id=med1["schedules"][0]["id"],
            slot_label="morning",
            scheduled_for_utc=datetime.now(timezone.utc),
            scheduled_local_date=date.today().isoformat(),
            scheduled_local_time="08:00",
            status="sent",
            notification_sent_at=datetime.now(timezone.utc),
        )
        db.session.add(ev)
        db.session.commit()
        ev_id = ev.id
        valid_token = create_push_action_token(ev_id, p1_id)
        wrong_patient_token = create_push_action_token(ev_id, p2_id)

    # 1. Unauthenticated -> 401
    assert client.post(f"/api/reminders/events/{ev_id}/push-action", json={"action": "taken"}).status_code == 401

    # 2. Wrong patient token -> 403
    wrong = client.post(
        f"/api/reminders/events/{ev_id}/push-action",
        json={"action": "taken", "action_token": wrong_patient_token},
    )
    assert wrong.status_code == 403

    # 3. I WILL TAKE -> DEFERRED + 10 min snooze
    sent_emails.clear()
    defer = client.post(
        f"/api/reminders/events/{ev_id}/push-action",
        json={"action": "i_will_take", "action_token": valid_token},
    )
    assert defer.status_code == 200
    assert defer.get_json()["event"]["status"] == "deferred"
    assert defer.get_json()["event"]["deferred_until_utc"] is not None
    assert "10 minutes" in defer.get_json()["confirmation_message"]

    # 4. Patient CAN respond again after deferred -> NOT TAKEN emails guardian immediately!
    not_taken = client.post(
        f"/api/reminders/events/{ev_id}/push-action",
        json={"action": "not_taken", "action_token": valid_token},
    )
    assert not_taken.status_code == 200
    assert not_taken.get_json()["event"]["status"] == "reported_not_taken"
    assert not_taken.get_json()["event"]["response_received_at"] is not None
    assert any(e["to"] == "guard.act@example.com" and "Not Taken" in e["subject"] for e in sent_emails)

    # 5. Duplicate response AFTER final response -> blocked with 409!
    dup = client.post(
        f"/api/reminders/events/{ev_id}/push-action",
        json={"action": "taken", "action_token": valid_token},
    )
    assert dup.status_code == 409

    # 6. Fresh event: TAKEN updates status + emails guardian + blocks duplicate
    with app.app_context():
        ev2 = MedicationEvent(
            patient_id=p1_id,
            medication_id=med1["id"],
            schedule_id=med1["schedules"][0]["id"],
            slot_label="evening",
            scheduled_for_utc=datetime.now(timezone.utc) + timedelta(minutes=2),
            scheduled_local_date=date.today().isoformat(),
            scheduled_local_time="18:00",
            status="sent",
            notification_sent_at=datetime.now(timezone.utc),
        )
        db.session.add(ev2)
        db.session.commit()
        ev2_id = ev2.id
        tok2 = create_push_action_token(ev2_id, p1_id)

    sent_emails.clear()
    taken = client.post(
        f"/api/reminders/events/{ev2_id}/push-action",
        json={"action": "taken", "action_token": tok2},
    )
    assert taken.status_code == 200
    assert taken.get_json()["event"]["status"] == "acknowledged_taken"
    assert any(e["to"] == "guard.act@example.com" and "Dose Confirmed" in e["subject"] for e in sent_emails)
    assert client.post(
        f"/api/reminders/events/{ev2_id}/push-action",
        json={"action": "not_taken", "action_token": tok2},
    ).status_code == 409


def test_automatic_response_monitoring_15m_10m_unconfirmed_and_restart(client, app, monkeypatch):
    """Verify DB-backed 15m -> follow-up push -> 10m -> UNCONFIRMED + dedupe email + cancel + defer restart."""
    from app.models import MedicationResponseMonitor
    from app.providers.base import ProviderResult
    from app.services.scheduler_service import dispatch_event
    from app.services.monitor_service import process_response_monitors
    from app.services.security import create_push_action_token

    sent_emails = []
    sent_pushes = []

    class FakeEmail:
        provider = "smtp"
        is_configured = True

        def send_email(self, to_email, subject, body):
            sent_emails.append({"to": to_email, "subject": subject, "body": body})
            return ProviderResult(ok=True, status="sent", provider="smtp", message="ok")

    def fake_send_push(*, patient, title, body, url="/patient", tag=None, event_id=None):
        sent_pushes.append({"patient_id": patient.id, "event_id": event_id, "tag": tag})
        return {"configured": True, "total_devices": 1, "sent": 1, "expired": 0, "failed": 0, "errors": []}

    monkeypatch.setattr("app.services.notification_service.get_email_provider", lambda: FakeEmail())
    monkeypatch.setattr("app.services.monitor_service.send_web_push_to_patient", fake_send_push)
    monkeypatch.setattr("app.services.scheduler_service.send_web_push_to_patient", fake_send_push)

    reg = register_guardian_helper(client, email="guard.mon@example.com")
    gtoken = reg["access_token"]
    p = _create_patient(client, gtoken, email="pat.mon@example.com", mobile_number="+919822233344", access_pin="5555")
    pid = p["patient"]["id"]
    med = _create_medication(client, gtoken, pid)

    t0 = datetime(2026, 12, 26, 8, 0, 0, tzinfo=timezone.utc)

    with app.app_context():
        ev = MedicationEvent(
            patient_id=pid,
            medication_id=med["id"],
            schedule_id=med["schedules"][0]["id"],
            slot_label="morning",
            scheduled_for_utc=t0,
            scheduled_local_date="2026-12-26",
            scheduled_local_time="08:00",
            status="scheduled",
        )
        db.session.add(ev)
        db.session.commit()
        ev_id = ev.id

        # 1. Reminder triggered -> creates DB-backed pending response record
        dispatch_event(ev)
        mon = MedicationResponseMonitor.query.filter_by(event_id=ev_id).first()
        assert mon is not None
        assert mon.state == "awaiting_initial"
        assert mon.cycle_number == 1

        # Simulate server restart check at T + 10 min (still inside 15-min window)
        sent_pushes.clear()
        sent_emails.clear()
        triggered_at = mon.reminder_triggered_at.replace(tzinfo=timezone.utc) if mon.reminder_triggered_at.tzinfo is None else mon.reminder_triggered_at
        s_early = process_response_monitors(now=triggered_at + timedelta(minutes=10))
        assert s_early["followup_pushes"] == 0
        assert len(sent_pushes) == 0

        # 2. T + 15 min (even after server restart!) -> sends follow-up push, waits another 10 min
        s_15 = process_response_monitors(now=mon.initial_deadline_utc + timedelta(seconds=1))
        assert s_15["followup_pushes"] == 1
        assert len(sent_pushes) == 1
        db.session.refresh(mon)
        assert mon.state == "awaiting_followup"

        # 3. T + 20 min (only 5 min into the second 10-min wait) -> still waiting!
        s_mid = process_response_monitors(now=mon.followup_sent_at + timedelta(minutes=5))
        assert s_mid["marked_unconfirmed"] == 0

        # 4. T + 25 min -> status becomes UNCONFIRMED (NOT not_taken!) + ONE guardian email!
        sent_emails.clear()
        s_25 = process_response_monitors(now=mon.followup_deadline_utc + timedelta(seconds=1))
        assert s_25["marked_unconfirmed"] == 1
        db.session.refresh(ev)
        db.session.refresh(mon)
        assert ev.status == "unconfirmed"
        assert mon.state == "expired_unconfirmed"
        assert len(sent_emails) == 1
        assert sent_emails[0]["to"] == "guard.mon@example.com"
        assert "Unconfirmed" in sent_emails[0]["subject"]

        # 5. Repeated ticks / restarts NEVER send duplicate guardian emails
        sent_emails.clear()
        s_dup = process_response_monitors(now=mon.followup_deadline_utc + timedelta(minutes=30))
        assert s_dup["marked_unconfirmed"] == 0
        assert sent_emails == []

    # 6. Early response cancels monitor; 7. I WILL TAKE restarts timeout cycle when rescheduled fires!
    with app.app_context():
        ev_ok = MedicationEvent(
            patient_id=pid,
            medication_id=med["id"],
            schedule_id=med["schedules"][0]["id"],
            slot_label="afternoon",
            scheduled_for_utc=t0 + timedelta(hours=5),
            scheduled_local_date="2026-12-26",
            scheduled_local_time="13:00",
            status="scheduled",
        )
        db.session.add(ev_ok)
        db.session.commit()
        ev_ok_id = ev_ok.id
        dispatch_event(ev_ok)
        tok_ok = create_push_action_token(ev_ok_id, pid)

    # Select I WILL TAKE -> pauses monitor
    r_defer = client.post(f"/api/reminders/events/{ev_ok_id}/push-action", json={"action": "i_will_take", "action_token": tok_ok})
    assert r_defer.status_code == 200
    with app.app_context():
        m_ok = MedicationResponseMonitor.query.filter_by(event_id=ev_ok_id).first()
        assert m_ok.state == "paused_deferred"

        # Rescheduled reminder fires 10 min later -> restarts fresh cycle_number=2!
        ev_re = db.session.get(MedicationEvent, ev_ok_id)
        dispatch_event(ev_re, is_followup=True)
        db.session.refresh(m_ok)
        assert m_ok.state == "awaiting_initial"
        assert m_ok.cycle_number == 2

    # Patient now responds TAKEN before timeout -> cancels monitor completely!
    r_taken = client.post(f"/api/reminders/events/{ev_ok_id}/push-action", json={"action": "taken", "action_token": tok_ok})
    assert r_taken.status_code == 200
    with app.app_context():
        m_ok = MedicationResponseMonitor.query.filter_by(event_id=ev_ok_id).first()
        assert m_ok.state == "cancelled_responded"
        sent_pushes.clear()
        assert process_response_monitors(now=datetime.now(timezone.utc) + timedelta(hours=2))["followup_pushes"] == 0
        assert sent_pushes == []


def test_integrations_4_states_twilio_elevenlabs_video_non_destructive(client, app, monkeypatch):
    from types import SimpleNamespace
    from app.providers import _VERIFICATION_CACHE

    _VERIFICATION_CACHE.clear()
    reg = register_guardian_helper(client, email="guard.int@example.com")
    gtoken = reg["access_token"]

    # 1. Missing creds -> needs_credentials
    app.config["TELEPHONY_ENABLED"] = True
    app.config["TELEPHONY_ACCOUNT_SID"] = ""
    app.config["TELEPHONY_PROVIDER_API_KEY"] = ""
    app.config["TELEPHONY_PROVIDER_API_SECRET"] = ""
    app.config["TELEPHONY_FROM_NUMBER"] = ""
    app.config["VOICE_ENABLED"] = True
    app.config["VOICE_PROVIDER_API_KEY"] = ""
    app.config["VIDEO_ENABLED"] = True
    app.config["VIDEO_PROVIDER"] = "local_slideshow"
    app.config["VIDEO_PROVIDER_API_KEY"] = ""

    st = client.get("/api/guardians/integrations", headers=auth_headers(gtoken)).get_json()["integrations"]
    assert st["telephony_ivr"]["status"] == "needs_credentials"
    assert st["voice_cloning"]["status"] == "needs_credentials"
    assert st["video_generation"]["status"] in ("needs_credentials", "connection_failed")

    # 2. Disabled flags -> disabled
    app.config["TELEPHONY_ENABLED"] = False
    app.config["VOICE_ENABLED"] = False
    app.config["VIDEO_ENABLED"] = False
    st_dis = client.get("/api/guardians/integrations", headers=auth_headers(gtoken)).get_json()["integrations"]
    assert st_dis["telephony_ivr"]["status"] == "disabled"
    assert st_dis["voice_cloning"]["status"] == "disabled"
    assert st_dis["video_generation"]["status"] == "disabled"

    # 3. Twilio API Key SID (SK...) requires TELEPHONY_ACCOUNT_SID (AC...), NEVER shows Connected before test!
    app.config["TELEPHONY_ENABLED"] = True
    app.config["TELEPHONY_PROVIDER_API_KEY"] = "SK1234567890"
    app.config["TELEPHONY_PROVIDER_API_SECRET"] = "secret123"
    app.config["TELEPHONY_FROM_NUMBER"] = "+15551234567"
    app.config["TELEPHONY_ACCOUNT_SID"] = ""
    st_no_ac = client.get("/api/guardians/integrations", headers=auth_headers(gtoken)).get_json()["integrations"]
    assert st_no_ac["telephony_ivr"]["status"] == "needs_credentials"
    assert "TELEPHONY_ACCOUNT_SID" in st_no_ac["telephony_ivr"]["required_env"]

    # Provide AC... Account SID -> STILL not "connected" until actually tested!
    app.config["TELEPHONY_ACCOUNT_SID"] = "AC1234567890"
    st_untested = client.get("/api/guardians/integrations", headers=auth_headers(gtoken)).get_json()["integrations"]
    assert st_untested["telephony_ivr"]["status"] != "connected"
    assert st_untested["telephony_ivr"]["tested"] is False

    # 4. Non-destructive GET verification for Twilio (mocked HTTP 200 -> connected, 401 -> connection_failed)
    called_methods = []

    def fake_get(url, auth=None, headers=None, timeout=15):
        called_methods.append(("GET", url))
        if "twilio.com" in url:
            if auth == ("SK1234567890", "bad"):
                return SimpleNamespace(status_code=401, json=lambda: {})
            return SimpleNamespace(status_code=200, json=lambda: {"sid": "AC1234567890", "status": "active"})
        if "elevenlabs.io" in url:
            if headers.get("xi-api-key") == "sk_valid":
                return SimpleNamespace(status_code=200, json=lambda: {})
            return SimpleNamespace(status_code=401, json=lambda: {})
        return SimpleNamespace(status_code=404, json=lambda: {})

    monkeypatch.setattr("app.providers.telephony.requests.get", fake_get)
    monkeypatch.setattr("app.providers.voice.requests.get", fake_get)

    # Bad Twilio secret -> connection_failed
    app.config["TELEPHONY_PROVIDER_API_SECRET"] = "bad"
    r_bad = client.post("/api/guardians/integrations/verify/telephony_ivr", headers=auth_headers(gtoken))
    assert r_bad.status_code == 400
    assert r_bad.get_json()["status"] == "connection_failed"

    # Good Twilio API key -> connected (and ONLY GET called, NEVER POST /Calls.json!)
    app.config["TELEPHONY_PROVIDER_API_SECRET"] = "secret123"
    r_ok = client.post("/api/guardians/integrations/verify/telephony_ivr", headers=auth_headers(gtoken))
    assert r_ok.status_code == 200
    assert r_ok.get_json()["status"] == "connected"
    assert all(m == "GET" and "Calls.json" not in u for m, u in called_methods)

    # ElevenLabs key verification
    app.config["VOICE_ENABLED"] = True
    app.config["VOICE_PROVIDER_API_KEY"] = "sk_valid"
    r_el = client.post("/api/guardians/integrations/verify/voice_cloning", headers=auth_headers(gtoken))
    assert r_el.status_code == 200
    assert r_el.get_json()["status"] == "connected"
    assert "sk_valid" not in r_el.data.decode("utf-8")

    # Video on Vercel honestly reports FFmpeg unavailable
    app.config["VIDEO_ENABLED"] = True
    monkeypatch.setenv("VERCEL", "1")
    r_vid = client.post("/api/guardians/integrations/verify/video_generation", headers=auth_headers(gtoken))
    assert r_vid.status_code == 400
    assert "vercel" in r_vid.get_json()["message"].lower()


def test_fast2sms_normalization_routes_dlr_and_no_fake_connected(client, app, monkeypatch, caplog):
    import logging
    from types import SimpleNamespace
    import requests
    from app.providers import _VERIFICATION_CACHE
    from app.providers.sms import SMSProviderAdapter, normalize_indian_mobile, mask_phone_number
    from app.services.scheduler_service import dispatch_event
    from app.services.monitor_service import process_response_monitors

    _VERIFICATION_CACHE.clear()
    caplog.set_level(logging.INFO)

    # 1. Indian mobile number normalization & masking
    assert normalize_indian_mobile("9876543210") == ("9876543210", None)
    assert normalize_indian_mobile("09876543210") == ("9876543210", None)
    assert normalize_indian_mobile("919876543210") == ("9876543210", None)
    assert normalize_indian_mobile("+91 98765-43210") == ("9876543210", None)
    assert normalize_indian_mobile("00919876543210") == ("9876543210", None)
    assert normalize_indian_mobile("12345")[0] is None
    assert normalize_indian_mobile("5876543210")[0] is None  # Indian mobile must start with 6-9
    assert normalize_indian_mobile("91987654321099")[0] is None
    assert mask_phone_number("+919876543210") == "********3210"

    # 2. DLT validation (NEVER auto-switches to 'q', rejects 19-digit template ID!)
    dlt_no_sender = SMSProviderAdapter(
        provider="fast2sms", api_key="", fast2sms_api_key="SECRET_KEY_TEST_999",
        fast2sms_route="dlt", sender_id="", fast2sms_dlt_message_id="12345",
    )
    ok_dlt, err_dlt = dlt_no_sender.validate_fast2sms_config()
    assert not ok_dlt and "SMS_SENDER_ID" in err_dlt

    dlt_19digit = SMSProviderAdapter(
        provider="fast2sms", api_key="", fast2sms_api_key="SECRET_KEY_TEST_999",
        fast2sms_route="dlt", sender_id="CAREBR", fast2sms_dlt_message_id="1707169999999999999",
    )
    ok_19, err_19 = dlt_19digit.validate_fast2sms_config()
    assert not ok_19 and "19-digit" in err_19

    # 3. Quick SMS (route=q) + DLT SMS (route=dlt) payload checks + timeout/HTTP 400
    captured_posts = []

    def fake_post(url, headers=None, json=None, timeout=20):
        captured_posts.append({"url": url, "headers": headers, "json": json})
        if json.get("message") == "FORCE_400":
            return SimpleNamespace(
                status_code=400,
                text='{"return":false,"message":"You need to complete one transaction of 100 INR or more before using API route."}',
                json=lambda: {
                    "return": False,
                    "status_code": 412,
                    "message": "You need to complete one transaction of 100 INR or more before using API route.",
                },
            )
        if json.get("message") == "FORCE_TIMEOUT":
            raise requests.Timeout("timed out")
        return SimpleNamespace(
            status_code=200,
            text='{"return":true,"request_id":"req_abc123","message":["SMS sent successfully."]}',
            json=lambda: {
                "return": True,
                "request_id": "req_abc123",
                "message": ["SMS sent successfully."],
            },
        )

    monkeypatch.setattr("app.providers.sms.requests.post", fake_post)

    # Quick SMS accepted -> status MUST be 'sent' (NOT 'delivered'!)
    quick = SMSProviderAdapter(
        provider="fast2sms", api_key="", fast2sms_api_key="SECRET_KEY_TEST_999", fast2sms_route="q",
    )
    r_q = quick.send_sms("+919876543210", "Time for morning medicine")
    assert r_q.ok is True
    assert r_q.status == "sent"
    assert r_q.external_id == "req_abc123"
    assert captured_posts[-1]["url"] == "https://www.fast2sms.com/dev/bulkV2"
    assert captured_posts[-1]["headers"]["authorization"] == "SECRET_KEY_TEST_999"
    assert captured_posts[-1]["json"]["route"] == "q"
    assert captured_posts[-1]["json"]["numbers"] == "9876543210"

    # DLT SMS passes exact sender_id, short message ID, and pipe-ordered variables_values
    dlt_ok = SMSProviderAdapter(
        provider="fast2sms", api_key="", fast2sms_api_key="SECRET_KEY_TEST_999",
        fast2sms_route="dlt", sender_id="CAREBR", fast2sms_dlt_message_id="10042",
    )
    r_dlt = dlt_ok.send_sms("+919876543210", "ignored", dlt_variables=["Amma", "Metformin", "08:00"])
    assert r_dlt.ok is True
    assert r_dlt.status == "sent"
    assert captured_posts[-1]["json"]["route"] == "dlt"
    assert captured_posts[-1]["json"]["sender_id"] == "CAREBR"
    assert captured_posts[-1]["json"]["message"] == "10042"
    assert captured_posts[-1]["json"]["variables_values"] == "Amma|Metformin|08:00"

    # Timeout handled cleanly
    r_to = quick.send_sms("9876543210", "FORCE_TIMEOUT")
    assert r_to.ok is False and r_to.status == "failed" and "timed out" in r_to.message.lower()

    # 4. Delivery Report API distinguishes QUEUED, SENT, DELIVERED, FAILED
    dlr_mode = {"status": "Delivered", "reason": None}

    def fake_dlr_get(url, headers=None, timeout=15):
        assert "/dev/dlr/req_abc123" in url
        assert headers["authorization"] == "SECRET_KEY_TEST_999"
        return SimpleNamespace(
            status_code=200,
            text="{}",
            json=lambda: {
                "return": True,
                "data": [{
                    "number": "9876543210",
                    "status": dlr_mode["status"],
                    "reason": dlr_mode["reason"],
                    "delivery_time": "2026-12-26 18:15:00",
                }],
            },
        )

    monkeypatch.setattr("app.providers.sms.requests.get", fake_dlr_get)
    assert quick.fetch_delivery_report("req_abc123").status == "delivered"
    dlr_mode.update({"status": "Queued", "reason": None})
    assert quick.fetch_delivery_report("req_abc123").status == "queued"
    dlr_mode.update({"status": "Failed", "reason": "DND_REJECTED"})
    failed_dlr = quick.fetch_delivery_report("req_abc123")
    assert failed_dlr.status == "failed" and "DND_REJECTED" in failed_dlr.message
    dlr_mode.update({"status": "Delivered", "reason": None})

    # 5. End-to-end manual test endpoint, patient SMS log, dedupe, and DLR update
    app.config["SMS_ENABLED"] = True
    app.config["SMS_PROVIDER"] = "fast2sms"
    app.config["FAST2SMS_API_KEY"] = "SECRET_KEY_TEST_999"
    app.config["FAST2SMS_ROUTE"] = "q"
    app.config["SMS_SENDER_ID"] = ""
    app.config["FAST2SMS_DLT_MESSAGE_ID"] = ""

    reg = register_guardian_helper(client, email="guard.sms@example.com")
    gtoken = reg["access_token"]

    # HTTP 400 from Fast2SMS -> returns real error AND marks integration connection_failed (NEVER connected!)
    r_400 = client.post(
        "/api/guardians/integrations/test/sms",
        json={"to": "+919876543210", "message": "FORCE_400"},
        headers=auth_headers(gtoken),
    )
    assert r_400.status_code == 400
    body_400 = r_400.get_json()
    assert "100 INR" in body_400["failure_reason"]
    assert body_400["http_status"] == 400
    assert body_400["integrations"]["sms"]["status"] == "connection_failed"
    assert "SECRET_KEY_TEST_999" not in r_400.data.decode("utf-8")

    # Accepted test SMS -> status is 'sent' (NOT 'delivered'), request_id saved, DLR upgrades to 'delivered'
    r_test = client.post(
        "/api/guardians/integrations/test/sms",
        json={"to": "+919876543210", "message": "CareBridge Test"},
        headers=auth_headers(gtoken),
    )
    assert r_test.status_code == 200
    body_ok = r_test.get_json()
    assert body_ok["status"] == "sent"
    assert body_ok["request_id"] == "req_abc123"
    log_id = body_ok["notification_log_id"]

    r_dlr = client.post(f"/api/notifications/{log_id}/check-delivery", headers=auth_headers(gtoken))
    assert r_dlr.status_code == 200
    assert r_dlr.get_json()["status"] == "delivered"

    # 6. Patient scheduled reminder creates deduplicated NotificationLog + request_id + follow-up SMS
    p = _create_patient(
        client, gtoken, full_name="SMS Patient", email="smspat@example.com",
        mobile_number="+919822233344", device_type="keypad",
    )
    pid = p["patient"]["id"]
    med = _create_medication(client, gtoken, pid)
    with app.app_context():
        ev = MedicationEvent(
            patient_id=pid,
            medication_id=med["id"],
            schedule_id=med["schedules"][0]["id"],
            slot_label="morning",
            scheduled_for_utc=datetime.now(timezone.utc),
            scheduled_local_date=date.today().isoformat(),
            scheduled_local_time="08:00",
            status="scheduled",
        )
        db.session.add(ev)
        db.session.commit()
        ev_id = ev.id

        dispatch_event(ev)
        sms_logs = NotificationLog.query.filter_by(event_id=ev_id, alert_type="patient_reminder_sms").all()
        assert len(sms_logs) == 1
        assert sms_logs[0].provider_message_id == "req_abc123"
        assert sms_logs[0].status == "sent"

        # Calling dispatch_event again with same retry_count does NOT create duplicate SMS log!
        dispatch_event(ev)
        assert NotificationLog.query.filter_by(event_id=ev_id, alert_type="patient_reminder_sms").count() == 1

        # 15-min timeout monitor triggers follow-up SMS
        process_response_monitors(now=datetime.now(timezone.utc) + timedelta(minutes=16))
        assert NotificationLog.query.filter_by(event_id=ev_id, alert_type="patient_followup_sms").count() == 1

    # Ensure guardian /notifications endpoint exposes patient SMS log with request_id
    listed = client.get("/api/notifications?channel=sms", headers=auth_headers(gtoken)).get_json()["notifications"]
    assert any(n["alert_type"] == "patient_reminder_sms" and n["provider_message_id"] == "req_abc123" for n in listed)

    # Confirm API key NEVER leaked into logs!
    assert "SECRET_KEY_TEST_999" not in caplog.text


def test_production_config_validation_email_disabled_and_smtp_auth_errors(client, app, monkeypatch):
    import smtplib
    from app.config import validate_production_config
    from app.providers.email import EmailProviderAdapter
    from app.services.scheduler_service import dispatch_event

    # 1. Production config validation catches weak secrets, identical secrets, SQLite on Vercel, localhost URLs
    monkeypatch.setenv("VERCEL", "1")
    errs, warns = validate_production_config({
        "SECRET_KEY": "dev-only-secret-change-in-production",
        "JWT_SECRET_KEY": "dev-only-secret-change-in-production",
        "WEBHOOK_SIGNING_SECRET": "",
        "CRON_SECRET": "",
        "SQLALCHEMY_DATABASE_URI": "sqlite:////tmp/carebridge_dev.db",
        "CORS_ORIGINS": ["http://localhost:5173"],
        "PUBLIC_FRONTEND_URL": "http://localhost:5173",
        "PUBLIC_BACKEND_URL": "http://localhost:5000",
    })
    assert any("SECRET_KEY" in e for e in errs)
    assert any("distinct" in e for e in errs)
    assert any("SQLite" in e or "PostgreSQL" in e for e in errs)
    assert any("CRON_SECRET" in w for w in warns)
    assert any("CORS_ORIGINS" in w for w in warns)

    # Valid production config passes with zero errors and zero warnings
    monkeypatch.delenv("VERCEL", raising=False)
    ok_errs, ok_warns = validate_production_config({
        "SECRET_KEY": "A" * 48,
        "JWT_SECRET_KEY": "B" * 48,
        "WEBHOOK_SIGNING_SECRET": "C" * 32,
        "CRON_SECRET": "D" * 32,
        "SQLALCHEMY_DATABASE_URI": "postgresql://user:pass@db.example.com:5432/carebridge",
        "CORS_ORIGINS": ["https://carebridge.vercel.app"],
        "PUBLIC_FRONTEND_URL": "https://carebridge.vercel.app",
        "PUBLIC_BACKEND_URL": "https://carebridge.vercel.app",
    })
    assert ok_errs == [] and ok_warns == []

    # 2. EMAIL_ENABLED=false returns disabled honestly
    em_dis = EmailProviderAdapter(
        provider="smtp", api_key="", from_address="sender@example.com",
        smtp_host="smtp.gmail.com", smtp_port=587,
        smtp_username="sender@example.com", smtp_password="supersecretpassword",
        enabled=False,
    )
    r_dis = em_dis.send_email("pat@example.com", "Test", "Body")
    assert r_dis.ok is False and r_dis.status == "disabled"

    # 3. Invalid recipient email rejected before SMTP connect
    em_on = EmailProviderAdapter(
        provider="smtp", api_key="", from_address="sender@example.com",
        smtp_host="smtp.gmail.com", smtp_port=587,
        smtp_username="sender@example.com", smtp_password="supersecretpassword",
        enabled=True,
    )
    r_inv = em_on.send_email("not-an-email", "Test", "Body")
    assert r_inv.ok is False and r_inv.status == "failed"

    # 4. SMTPAuthenticationError returns clear Gmail App Password message and NEVER leaks password
    class AuthFailSMTP:
        def __init__(self, host, port, timeout=15): pass
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def ehlo(self): pass
        def starttls(self): pass
        def login(self, u, p): raise smtplib.SMTPAuthenticationError(535, b"Bad credentials")

    monkeypatch.setattr("app.providers.email.smtplib.SMTP", AuthFailSMTP)
    r_auth = em_on.send_email("pat@example.com", "Test", "Body")
    assert r_auth.ok is False and "App Password" in r_auth.message
    assert "supersecretpassword" not in r_auth.message

    # 5. TELEPHONY_ENABLED=false skips IVR call & avoids noisy TelephonyCallLog rows
    from app.models import TelephonyCallLog
    app.config["TELEPHONY_ENABLED"] = False
    app.config["VOICE_ENABLED"] = False
    app.config["SMS_ENABLED"] = False
    reg = register_guardian_helper(client, email="guard.teloff@example.com")
    gtoken = reg["access_token"]
    p = _create_patient(client, gtoken, full_name="Keypad Test", email="kp@example.com", mobile_number="+919833344455", device_type="keypad")
    pid = p["patient"]["id"]
    med = _create_medication(client, gtoken, pid)
    with app.app_context():
        ev = MedicationEvent(
            patient_id=pid, medication_id=med["id"], schedule_id=med["schedules"][0]["id"],
            slot_label="morning", scheduled_for_utc=datetime.now(timezone.utc),
            scheduled_local_date=date.today().isoformat(), scheduled_local_time="08:00", status="scheduled",
        )
        db.session.add(ev)
        db.session.commit()
        dispatch_event(ev)
        assert TelephonyCallLog.query.filter_by(event_id=ev.id).count() == 0
        assert "TELEPHONY_ENABLED=false" in (ev.delivery_detail or "")



