from tests.conftest import csrf_for


def _register(client, email: str) -> None:
    csrf = csrf_for(client, "/register")
    client.post(
        "/register",
        data={
            "csrf_token": csrf,
            "name": "Tester",
            "email": email,
            "password": "password123",
        },
        follow_redirects=True,
    )


def test_add_list_edit_delete_expense(client):
    _register(client, "exp@example.com")

    csrf = csrf_for(client, "/expenses/add")
    res = client.post(
        "/expenses/add",
        data={
            "csrf_token": csrf,
            "amount": "99.50",
            "category": "Food",
            "description": "Lunch",
            "spent_at": "2026-05-01",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Lunch" in res.content
    assert b"99.50" in res.content or b"99.5" in res.content

    res = client.get("/dashboard?year=2026&month=5", follow_redirects=True)
    assert res.status_code == 200

    res = client.get("/dashboard?year=2099", follow_redirects=True)
    assert b"No expenses match" in res.content

    res = client.get("/dashboard", follow_redirects=True)
    assert b"Lunch" in res.content

    res = client.get("/expenses/1/edit")
    assert res.status_code == 200

    csrf3 = csrf_for(client, "/expenses/1/edit")
    res = client.post(
        "/expenses/1/edit",
        data={
            "csrf_token": csrf3,
            "amount": "120",
            "category": "Transport",
            "description": "Updated",
            "spent_at": "2026-05-02",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Updated" in res.content

    csrf4 = csrf_for(client, "/dashboard")
    res = client.post(
        "/expenses/1/delete",
        data={"csrf_token": csrf4},
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Lunch" not in res.content and b"Updated" not in res.content


def test_cannot_edit_other_users_expense(client):
    _register(client, "user-a@example.com")
    csrf = csrf_for(client, "/expenses/add")
    client.post(
        "/expenses/add",
        data={
            "csrf_token": csrf,
            "amount": "10",
            "category": "Bills",
            "description": "Mine",
            "spent_at": "2026-01-01",
        },
        follow_redirects=True,
    )

    csrf_out = csrf_for(client, "/dashboard")
    client.post("/logout", data={"csrf_token": csrf_out}, follow_redirects=True)
    _register(client, "user-b@example.com")
    res = client.get("/expenses/1/edit")
    assert res.status_code == 404
