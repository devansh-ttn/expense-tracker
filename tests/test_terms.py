"""Public legal pages."""


def test_terms_page_ok(client):
    response = client.get("/terms")
    assert response.status_code == 200
    assert "Acceptance of Terms" in response.text
    assert "Use of Service" in response.text
    assert "User Data" in response.text
    assert "Limitations of Liability" in response.text
    assert "Changes to Terms" in response.text


def test_privacy_page_ok(client):
    response = client.get("/privacy")
    assert response.status_code == 200
    assert "Data We Collect" in response.text
    assert "How We Use Your Data" in response.text
    assert "Data Storage" in response.text
    assert "Third Party Services" in response.text
    assert "Contact Us" in response.text


def test_landing_footer_legal_hrefs(client):
    response = client.get("/")
    assert response.status_code == 200
    assert 'href="/terms"' in response.text
    assert 'href="/privacy"' in response.text
