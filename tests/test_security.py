"""口令哈希与会话令牌的单元测试。"""
import base64
import hashlib
import hmac
import json
import time

from app import config
from app.security import (
    create_session_token,
    hash_password,
    verify_password,
    verify_session_token,
)


def test_password_hash_roundtrip_and_rejects_bad_input():
    stored = hash_password("Secret123")
    assert stored.startswith("pbkdf2_sha256$")
    assert verify_password("Secret123", stored) is True
    assert verify_password("Wrong123", stored) is False
    assert verify_password("Secret123", "not-a-valid-hash") is False
    assert verify_password("Secret123", "md5$1$aa$bb") is False


def test_session_token_roundtrip_and_rejects_tampering():
    token = create_session_token(7)
    assert verify_session_token(token) == 7
    assert verify_session_token(None) is None
    assert verify_session_token("no-dot") is None
    assert verify_session_token(token + "0") is None


def test_session_token_expiry_and_malformed_payload(monkeypatch):
    token = create_session_token(1)
    far_future = time.time() + 10**9
    monkeypatch.setattr("app.security.time.time", lambda: far_future)
    assert verify_session_token(token) is None

    payload = base64.urlsafe_b64encode(b"not-json").decode("ascii").rstrip("=")
    signature = hmac.new(
        config.SECRET_KEY.encode("utf-8"), payload.encode("ascii"), hashlib.sha256
    ).hexdigest()
    assert verify_session_token(f"{payload}.{signature}") is None

    missing_uid = base64.urlsafe_b64encode(
        json.dumps({"exp": int(time.time()) + 60}).encode("utf-8")
    ).decode("ascii").rstrip("=")
    signature = hmac.new(
        config.SECRET_KEY.encode("utf-8"), missing_uid.encode("ascii"), hashlib.sha256
    ).hexdigest()
    assert verify_session_token(f"{missing_uid}.{signature}") is None
