import jwt

CREDS = {"email": "Alice@Example.com", "password": "correct-horse-battery"}
SECRET = "test-secret-not-for-production-use-0123456789"


def test_health_and_ready(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").json() == {"status": "ready"}


def test_register_login_me(client):
    r = client.post("/api/v1/auth/register", json=CREDS)
    assert r.status_code == 201 and r.json()["user"]["email"] == "alice@example.com"
    token = client.post("/api/v1/auth/login", json=CREDS).json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "alice@example.com"


def test_credential_errors(client):
    client.post("/api/v1/auth/register", json=CREDS)
    assert client.post("/api/v1/auth/register", json={**CREDS, "email": "alice@example.com"}).status_code == 409
    wrong = client.post("/api/v1/auth/login", json={**CREDS, "password": "wrong-password-1"})
    unknown = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong-password-1"})
    assert wrong.status_code == unknown.status_code == 401 and wrong.json() == unknown.json()  # no user enumeration
    assert client.post("/api/v1/auth/register", json={"email": "bad", "password": "short"}).status_code == 422


def test_forged_expired_and_missing_tokens_are_rejected(client):
    uid = client.post("/api/v1/auth/register", json=CREDS).json()["user"]["id"]
    tokens = [
        None, "garbage",
        jwt.encode({"sub": uid, "exp": 9999999999}, "another-secret-another-secret-123456", "HS256"),
        jwt.encode({"sub": uid, "exp": 1}, SECRET, "HS256"),
        jwt.encode({"sub": uid, "exp": 9999999999}, None, algorithm="none"),
    ]
    for t in tokens:
        headers = {"Authorization": f"Bearer {t}"} if t else {}
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 401, t
