
# api/chat/send message endpoint tests

# 1) Test /api/chat/<match_id> successful message submission

def test_send_message_successfully(client, auth_token, chat_match, test_user):
    response = client.post(
        f"/api/chat/{chat_match.id}",
        json={
            "body": "Hello, mentor!"
        },
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["message"] == "Message sent"
    assert data["data"]["body"] == "Hello, mentor!"
    assert data["data"]["sender_id"] == test_user.id
    assert data["data"]["sender_email"] == test_user.email
    assert data["data"]["status"] == "sent"

    from app.models import Message

    message = Message.query.filter_by(match_id=chat_match.id).first()

    assert message is not None
    assert message.body == "Hello, mentor!"
    assert message.sender_id == test_user.id
    assert message.delivered_at is None
    assert message.read_at is None



# 2) Test /api/chat/<match_id> with leading and trailing whitespace

def test_send_message_with_whitespace(client, auth_token, chat_match):
    response = client.post(
        f"/api/chat/{chat_match.id}",
        json={
            "body": "   Hello, mentor!   "
        },
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 201

    data = response.get_json()

    # The API should remove leading and trailing whitespace.
    assert data["data"]["body"] == "Hello, mentor!"

    from app.models import Message

    message = Message.query.filter_by(match_id=chat_match.id).first()

    assert message.body == "Hello, mentor!"


# 3) Test /api/chat/<match_id> with missing message body

def test_send_message_without_body(client, auth_token, chat_match):
    response = client.post(
        f"/api/chat/{chat_match.id}",
        json={},
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Message cannot be empty"


# 4) Test /api/chat/<match_id> with empty message body

def test_send_message_with_empty_body(client, auth_token, chat_match):
    response = client.post(
        f"/api/chat/{chat_match.id}",
        json={
            "body": ""
        },
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Message cannot be empty"


# 5) Test /api/chat/<match_id> with whitespace-only message body

def test_send_message_with_whitespace_only_body(client, auth_token, chat_match):
    response = client.post(
        f"/api/chat/{chat_match.id}",
        json={
            "body": "     "
        },
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Message cannot be empty"


# 6) Test /api/chat/<match_id> without authentication

def test_send_message_without_authentication(client, chat_match):
    response = client.post(
        f"/api/chat/{chat_match.id}",
        json={
            "body": "Hello, mentor!"
        }
    )

    assert response.status_code == 401
    assert response.get_json()["error"] == "Authentication required"


# 7) Test /api/chat/<match_id> with admin authentication

def test_send_message_with_admin_token(client, admin_auth_token, chat_match):
    response = client.post(
        f"/api/chat/{chat_match.id}",
        json={
            "body": "Hello!"
        },
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 403
    assert response.get_json()["error"] == "Unauthorized"


# 8) Test /api/chat/<match_id> with an unrelated student account

def test_send_message_with_unrelated_student(
    client, outsider_auth_token, chat_match
):
    response = client.post(
        f"/api/chat/{chat_match.id}",
        json={
            "body": "Hello!"
        },
        headers={"Authorization": f"Bearer {outsider_auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Chat not found"


# 9) Test /api/chat/<match_id> with a nonexistent match ID

def test_send_message_with_nonexistent_match(client, auth_token):
    response = client.post(
        "/api/chat/99999",
        json={
            "body": "Hello!"
        },
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Chat not found"



# --------------------------------------------------

# api/chat/get messages endpoint tests

# 10) Test /api/chat/<match_id> successfully retrieve messages

def test_get_messages_successfully(client, auth_token, chat_match, test_user, mentor_user):
    from app.extensions import db
    from app.models import Message
    import datetime

    # Create two messages, one from the student and one from the mentor.
    student_message = Message(
        match_id=chat_match.id,
        sender_id=test_user.id,
        body="Hello, mentor!",
        created_at=datetime.datetime(2026, 12, 1, tzinfo=datetime.timezone.utc)
    )

    mentor_message = Message(
        match_id=chat_match.id,
        sender_id=mentor_user.id,
        body="Hello, student!",
        created_at=datetime.datetime(2026, 12, 2, tzinfo=datetime.timezone.utc)
    )

    db.session.add_all([student_message, mentor_message])
    db.session.commit()

    response = client.get(
        f"/api/chat/{chat_match.id}",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert len(data["messages"]) == 2

    # Messages should be returned in chronological order.
    assert data["messages"][0]["body"] == "Hello, mentor!"
    assert data["messages"][1]["body"] == "Hello, student!"

    # Verify sender information.
    assert data["messages"][0]["sender_id"] == test_user.id
    assert data["messages"][0]["sender_email"] == test_user.email

    assert data["messages"][1]["sender_id"] == mentor_user.id
    assert data["messages"][1]["sender_email"] == mentor_user.email

    # The student's own message should have sent status.
    assert data["messages"][0]["status"] == "sent"

    # Incoming messages should have no status from the current user's perspective.
    assert data["messages"][1]["status"] is None

    # Retrieving the chat should mark incoming messages as delivered and read.
    db.session.refresh(mentor_message)

    assert mentor_message.delivered_at is not None
    assert mentor_message.read_at is not None

    # The student's own message should remain unchanged.
    db.session.refresh(student_message)

    assert student_message.delivered_at is None
    assert student_message.read_at is None

# 11) Test /api/chat/<match_id> with no messages

def test_get_messages_empty_chat(client, auth_token, chat_match):
    response = client.get(
        f"/api/chat/{chat_match.id}",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json()["messages"] == []


# 12) Test /api/chat/<match_id> when accessed by the mentor

def test_get_messages_as_mentor(client, mentor_auth_token, chat_match, test_user):
    from app.extensions import db
    from app.models import Message

    message = Message(
        match_id=chat_match.id,
        sender_id=test_user.id,
        body="Hello, mentor!"
    )
    db.session.add(message)
    db.session.commit()

    response = client.get(
        f"/api/chat/{chat_match.id}",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["messages"]) == 1
    assert data["messages"][0]["body"] == "Hello, mentor!"
    assert data["messages"][0]["sender_id"] == test_user.id
    assert data["messages"][0]["status"] is None


# 13) Test /api/chat/<match_id> without authentication

def test_get_messages_without_authentication(client, chat_match):
    response = client.get(f"/api/chat/{chat_match.id}")

    assert response.status_code == 401


# 14) Test /api/chat/<match_id> with an admin token

def test_get_messages_with_admin_token(client, admin_auth_token, chat_match):
    response = client.get(
        f"/api/chat/{chat_match.id}",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 403


# 15) Test /api/chat/<match_id> with an unrelated student

def test_get_messages_with_unrelated_student(
    client, outsider_auth_token, chat_match
):
    response = client.get(
        f"/api/chat/{chat_match.id}",
        headers={"Authorization": f"Bearer {outsider_auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Chat not found"


# 16) Test /api/chat/<match_id> with a non-existent match ID

def test_get_messages_with_nonexistent_match(client, auth_token):
    response = client.get(
        "/api/chat/99999",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Chat not found"



# --------------------------------------------------
# api/chat/mark delivered endpoint tests


# 17) Test /api/chat/<match_id>/delivered successfully

def test_mark_delivered_successfully(
    client, auth_token, chat_match, test_user, mentor_user
):
    from app.extensions import db
    from app.models import Message

    student_message = Message(
        match_id=chat_match.id,
        sender_id=test_user.id,
        body="Hello, mentor!"
    )
    mentor_message = Message(
        match_id=chat_match.id,
        sender_id=mentor_user.id,
        body="Hello, student!"
    )

    db.session.add_all([student_message, mentor_message])
    db.session.commit()

    response = client.post(
        f"/api/chat/{chat_match.id}/delivered",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json()["message"] == "Messages marked as delivered"

    db.session.refresh(student_message)
    db.session.refresh(mentor_message)

    # Only the mentor's incoming message should be marked delivered
    assert mentor_message.delivered_at is not None
    assert student_message.delivered_at is None

    # Delivery marking should not automatically mark messages as read
    assert mentor_message.read_at is None
    assert student_message.read_at is None


# 18) Test /api/chat/<match_id>/delivered when accessed by the mentor

def test_mark_delivered_as_mentor(
    client, mentor_auth_token, chat_match, test_user
):
    from app.extensions import db
    from app.models import Message

    message = Message(
        match_id=chat_match.id,
        sender_id=test_user.id,
        body="Hello, mentor!"
    )
    db.session.add(message)
    db.session.commit()

    response = client.post(
        f"/api/chat/{chat_match.id}/delivered",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200

    db.session.refresh(message)
    assert message.delivered_at is not None


# 19) Test /api/chat/<match_id>/delivered with an empty chat

def test_mark_delivered_empty_chat(client, auth_token, chat_match):
    response = client.post(
        f"/api/chat/{chat_match.id}/delivered",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json()["message"] == "Messages marked as delivered"


# 20) Test /api/chat/<match_id>/delivered without authentication

def test_mark_delivered_without_authentication(client, chat_match):
    response = client.post(
        f"/api/chat/{chat_match.id}/delivered"
    )

    assert response.status_code == 401


# 21) Test /api/chat/<match_id>/delivered with an admin token

def test_mark_delivered_with_admin_token(
    client, admin_auth_token, chat_match
):
    response = client.post(
        f"/api/chat/{chat_match.id}/delivered",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 403


# 22) Test /api/chat/<match_id>/delivered with an unrelated student

def test_mark_delivered_with_unrelated_student(
    client, outsider_auth_token, chat_match
):
    response = client.post(
        f"/api/chat/{chat_match.id}/delivered",
        headers={"Authorization": f"Bearer {outsider_auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Chat not found"


# 23) Test /api/chat/<match_id>/delivered with a non-existent match ID

def test_mark_delivered_with_nonexistent_match(client, auth_token):
    response = client.post(
        "/api/chat/99999/delivered",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Chat not found"



# --------------------------------------------------
# api/chat/mark read endpoint tests


# 24) Test /api/chat/<match_id>/read successfully

def test_mark_read_successfully(
    client, auth_token, chat_match, test_user, mentor_user
):
    from app.extensions import db
    from app.models import Message

    student_message = Message(
        match_id=chat_match.id,
        sender_id=test_user.id,
        body="Hello, mentor!"
    )
    mentor_message = Message(
        match_id=chat_match.id,
        sender_id=mentor_user.id,
        body="Hello, student!"
    )

    db.session.add_all([student_message, mentor_message])
    db.session.commit()

    response = client.post(
        f"/api/chat/{chat_match.id}/read",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json()["message"] == "Messages marked as read"

    db.session.refresh(student_message)
    db.session.refresh(mentor_message)

    # Only the mentor's incoming message should be marked as read
    assert mentor_message.read_at is not None
    assert student_message.read_at is None

    # Reading a message should not remove its delivery timestamp
    assert mentor_message.delivered_at is None
    assert student_message.delivered_at is None


# 25) Test /api/chat/<match_id>/read when accessed by the mentor

def test_mark_read_as_mentor(
    client, mentor_auth_token, chat_match, test_user
):
    from app.extensions import db
    from app.models import Message

    message = Message(
        match_id=chat_match.id,
        sender_id=test_user.id,
        body="Hello, mentor!"
    )
    db.session.add(message)
    db.session.commit()

    response = client.post(
        f"/api/chat/{chat_match.id}/read",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200

    db.session.refresh(message)
    assert message.read_at is not None


# 26) Test /api/chat/<match_id>/read with an empty chat

def test_mark_read_empty_chat(client, auth_token, chat_match):
    response = client.post(
        f"/api/chat/{chat_match.id}/read",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json()["message"] == "Messages marked as read"


# 27) Test /api/chat/<match_id>/read without authentication

def test_mark_read_without_authentication(client, chat_match):
    response = client.post(
        f"/api/chat/{chat_match.id}/read"
    )

    assert response.status_code == 401


# 28) Test /api/chat/<match_id>/read with an admin token

def test_mark_read_with_admin_token(
    client, admin_auth_token, chat_match
):
    response = client.post(
        f"/api/chat/{chat_match.id}/read",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 403


# 29) Test /api/chat/<match_id>/read with an unrelated student

def test_mark_read_with_unrelated_student(
    client, outsider_auth_token, chat_match
):
    response = client.post(
        f"/api/chat/{chat_match.id}/read",
        headers={"Authorization": f"Bearer {outsider_auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Chat not found"


# 30) Test /api/chat/<match_id>/read with a non-existent match ID

def test_mark_read_with_nonexistent_match(client, auth_token):
    response = client.post(
        "/api/chat/99999/read",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Chat not found"
