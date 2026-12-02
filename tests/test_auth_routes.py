
def test_resend_verification_keeps_old_token_valid(
    client,
    monkeypatch,
):
    sent_emails = []

    monkeypatch.setattr(
        auth_router,
        "send_verification_email",
        lambda user, token: sent_emails.append(token),
    )

    register_user(client)

    old_token = sent_emails[0]

    resend_response = client.post(
        "/auth/resend-verification",
        json={"email": "test@example.com"},
    )

    assert resend_response.status_code == 202
    assert len(sent_emails) == 2

    new_token = sent_emails[1]

    old_token_response = client.post(
        "/auth/verify-email",
        json={"token": old_token},
    )

    assert old_token_response.status_code == 200

    new_token_response = client.post(
        "/auth/verify-email",
        json={"token": new_token},
    )

    assert new_token_response.status_code == 200

    old_token_reuse = client.post(
        "/auth/verify-email",
        json={"token": old_token},
    )

    assert old_token_reuse.status_code == 400

    new_token_reuse = client.post(
        "/auth/verify-email",
        json={"token": new_token},
    )

    assert new_token_reuse.status_code == 400
