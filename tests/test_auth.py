import os

from starlette.testclient import TestClient

from app import create_app
from config.settings import Settings
from tests.conftest import DEFAULT_TEST_DB, csrf_for


def test_register_login_logout_flow(client):
    csrf = csrf_for(client, "/register")
    res = client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "name": "Test User",
            "email": "tester@example.com",
            "password": "password123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Your expenses" in res.content

    csrf_out = csrf_for(client, "/dashboard")
    client.post("/logout", data={"csrf_token": csrf_out}, follow_redirects=True)
    csrf2 = csrf_for(client, "/login")
    res = client.post(
        "/login",
        data={
            "csrf_token": csrf2,
            "email": "tester@example.com",
            "password": "password123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Your expenses" in res.content

    csrf3 = csrf_for(client, "/dashboard")
    res = client.post("/logout", data={"csrf_token": csrf3}, follow_redirects=True)
    assert res.status_code == 200
    assert b"Know where your" in res.content or b"money goes" in res.content


def test_login_invalid_password(client):
    csrf = csrf_for(client, "/register")
    client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "name": "A",
            "email": "a@example.com",
            "password": "password123",
        },
        follow_redirects=True,
    )
    csrf_out = csrf_for(client, "/dashboard")
    client.post("/logout", data={"csrf_token": csrf_out}, follow_redirects=True)
    csrf2 = csrf_for(client, "/login")
    res = client.post(
        "/login",
        data={
            "csrf_token": csrf2,
            "email": "a@example.com",
            "password": "wrong-password",
        },
        follow_redirects=True,
    )
    assert b"Invalid email or password" in res.content


def test_register_duplicate_email(client):
    csrf = csrf_for(client, "/register")
    client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "name": "One",
            "email": "dup@example.com",
            "password": "password123",
        },
        follow_redirects=True,
    )
    csrf_out = csrf_for(client, "/dashboard")
    client.post("/logout", data={"csrf_token": csrf_out}, follow_redirects=True)
    csrf2 = csrf_for(client, "/register")
    res = client.post(
        "/register",
        data={
            "csrf_token": csrf2,
            "name": "Two",
            "email": "dup@example.com",
            "password": "password123",
        },
        follow_redirects=True,
    )
    assert b"already exists" in res.content


def test_post_without_csrf_returns_400(client):
    database_url = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DB)
    settings = Settings(
        database_url=database_url,
        secret_key="csrf-test-secret",
        skip_csrf=False,
        testing=True,
    )
    application = create_app(settings)
    with TestClient(application) as strict_client:
        strict_client.get("/register")
        res = strict_client.post(
            "/register",
            data={
                "name": "X",
                "email": "strict-csrf@example.com",
                "password": "password123",
            },
        )
        assert res.status_code == 400
