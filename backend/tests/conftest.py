import sys
from pathlib import Path
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from app.extensions import db as _db


@pytest.fixture()
def app(tmp_path):
    application = create_app("testing")
    application.config["LOCAL_STORAGE_PATH"] = str(tmp_path / "private_storage")
    with application.app_context():
        _db.create_all()
        yield application
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def register_guardian_helper(client, email="priya@example.com", phone="+919876543210", name="Priya Sharma"):
    resp = client.post(
        "/api/auth/register/guardian",
        json={
            "full_name": name,
            "email": email,
            "phone": phone,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "relationship": "Daughter",
            "terms_accepted": True,
        },
    )
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
