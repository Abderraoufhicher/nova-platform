
def test_new_verification_token_keeps_previous_token_valid(
    db,
    test_user,
):
    first_token = create_action_token(
        db=db,
        user_id=test_user.id,
        purpose="email_verification",
        expires_minutes=30,
    )
    db.commit()

    second_token = create_action_token(
        db=db,
        user_id=test_user.id,
        purpose="email_verification",
        expires_minutes=30,
    )
    db.commit()

    first_result = consume_action_token(
        db=db,
        raw_token=first_token,
        purpose="email_verification",
    )

    second_result = consume_action_token(
        db=db,
        raw_token=second_token,
        purpose="email_verification",
    )

    assert first_result is not None
    assert second_result is not None

    db.commit()

    first_reuse = consume_action_token(
        db=db,
        raw_token=first_token,
        purpose="email_verification",
    )

    second_reuse = consume_action_token(
        db=db,
        raw_token=second_token,
        purpose="email_verification",
    )

    assert first_reuse is None
    assert second_reuse is None
