import jwt

CREDS = {"email": "Alice@Example.com", "password": "correct-horse-battery"}


def test_health_and_ready(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").json() == {"status": "ready"}


def test_register_login_me_flow(client):
    r = client.post("/api/v1/auth/register", json=CREDS)
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["email"] == "alice@example.com"  # normalised
    assert "password" not in str(body)

    r = client.post("/api/v1/auth/login", json=CREDS)
    assert r.status_code == 200
    token = r.json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["email"] == "alice@example.com"


def test_duplicate_email_conflict(client):
    client.post("/api/v1/auth/register", json=CREDS)
    r = client.post("/api/v1/auth/register", json={**CREDS, "email": "alice@example.com"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"


def test_wrong_password_and_unknown_user_look_identical(client):
    client.post("/api/v1/auth/register", json=CREDS)
    a = client.post("/api/v1/auth/login", json={**CREDS, "password": "wrong-password-1"})
    b = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong-password-1"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_validation_errors(client):
    r = client.post("/api/v1/auth/register", json={"email": "not-an-email", "password": "short"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    r = client.post("/api/v1/auth/register", json={"email": "a@b.co", "password": "x" * 80})
    assert r.status_code == 422


def test_protected_route_rejects_bad_tokens(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401

    reg = client.post("/api/v1/auth/register", json=CREDS).json()
    # tampered signature
    forged = jwt.encode({"sub": reg["user"]["id"], "exp": 9999999999}, "other-secret-other-secret-other-12", "HS256")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    # expired
    expired = jwt.encode(
        {"sub": reg["user"]["id"], "exp": 1}, "test-secret-not-for-production-use-0123456789", "HS256"
    )
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    # alg=none
    none_tok = jwt.encode({"sub": reg["user"]["id"], "exp": 9999999999}, None, algorithm="none")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {none_tok}"}).status_code == 401
