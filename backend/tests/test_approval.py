"""The safety rule: no email leaves without a person approving it."""


def test_fetching_an_email_creates_a_draft_without_sending(client, sent):
    session = client.get("/api/email/fetch").json()["session"]

    assert session["status"] == "pending_review"
    assert sent == []


def test_approving_sends_the_draft_to_the_original_sender(client, draft, sent):
    response = client.post(f"/api/drafts/{draft['id']}/approve")

    assert response.json()["session"]["status"] == "sent"
    assert len(sent) == 1
    assert sent[0]["to"] == "sam@example.com"
    assert sent[0]["body"] == "Hi Sam, Friday works."


def test_human_edits_are_what_gets_sent(client, draft, sent):
    client.patch(f"/api/drafts/{draft['id']}", json={"human_draft": "Monday is better."})
    client.post(f"/api/drafts/{draft['id']}/approve")

    assert sent[0]["body"] == "Monday is better."


def test_approving_twice_sends_only_once(client, draft, sent):
    client.post(f"/api/drafts/{draft['id']}/approve")
    second = client.post(f"/api/drafts/{draft['id']}/approve")

    assert second.status_code == 409
    assert len(sent) == 1


def test_a_discarded_draft_cannot_be_sent(client, draft, sent):
    client.delete(f"/api/drafts/{draft['id']}")
    response = client.post(f"/api/drafts/{draft['id']}/approve")

    assert response.status_code == 409
    assert sent == []


def test_approving_an_unknown_draft_sends_nothing(client, sent):
    response = client.post("/api/drafts/does-not-exist/approve")

    assert response.status_code == 404
    assert sent == []


def test_fetching_the_same_email_twice_runs_the_model_once(client, drafts_generated):
    first = client.get("/api/email/fetch").json()["session"]
    second = client.get("/api/email/fetch").json()["session"]

    assert first["id"] == second["id"]
    assert drafts_generated == ["gmail-1"]
