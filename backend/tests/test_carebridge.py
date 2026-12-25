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

