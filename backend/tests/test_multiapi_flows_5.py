def test_MF05_mentorship_participants_chat_communication(
    client, app, admin_auth_token
):
    from app.extensions import db
    from app.models import User, StudentProfile, MentorProfile
    from app.models import Match, Message

    password = "Password123"

    # --------------------------------------------------
    # PHASE 1: Student registration and onboarding
    # --------------------------------------------------

    student_email = "mf05_student@test.com"

    response = client.post(
        "/api/auth/register",
        json={
            "email": student_email,
            "password": password,
            "role": "student"
        }
    )
    assert response.status_code == 201
    student_id = response.get_json()["user"]["id"]

    response = client.post(
        "/api/auth/login",
        json={"email": student_email, "password": password}
    )
    assert response.status_code == 200

    student_token = response.get_json()["token"]
    student_headers = {
        "Authorization": f"Bearer {student_token}"
    }

    response = client.post(
        "/api/profiles/student",
        headers=student_headers,
        json={
            "full_name": "MF05 Student",
            "goal": "job",
            "university": "IIT Madras",
            "desired_job_title": "Software Engineer",
            "target_country": "USA",
            "field_of_interest": "Python",
            "questions": "How do I prepare for software engineering roles?"
        }
    )
    assert response.status_code == 200

    # --------------------------------------------------
    # PHASE 2: Mentor registration and onboarding
    # --------------------------------------------------

    mentor_email = "mf05_mentor@test.com"

    response = client.post(
        "/api/auth/register",
        json={
            "email": mentor_email,
            "password": password,
            "role": "mentor"
        }
    )
    assert response.status_code == 201
    mentor_id = response.get_json()["user"]["id"]

    response = client.post(
        "/api/auth/login",
        json={"email": mentor_email, "password": password}
    )
    assert response.status_code == 200

    mentor_token = response.get_json()["token"]
    mentor_headers = {
        "Authorization": f"Bearer {mentor_token}"
    }

    response = client.post(
        "/api/profiles/mentor",
        headers=mentor_headers,
        json={
            "full_name": "MF05 Mentor",
            "current_status": "working",
            "expertise": "Python and Data Science",
            "university": "IIT Delhi",
            "country": "USA",
            "degree": "MS Computer Science",
            "job_title": "Software Engineer",
            "company": "Example Corp",
            "bio": "Experienced software engineer."
        }
    )
    assert response.status_code == 200

    # --------------------------------------------------
    # PHASE 3: Admin approves both profiles
    # --------------------------------------------------

    admin_headers = {
        "Authorization": f"Bearer {admin_auth_token}"
    }

    response = client.get(
        "/api/admin/students",
        headers=admin_headers
    )
    assert response.status_code == 200

    student_profile = next(
        p for p in response.get_json()["students"]
        if p["user_id"] == student_id
    )

    response = client.get(
        "/api/admin/mentors",
        headers=admin_headers
    )
    assert response.status_code == 200

    mentor_profile = next(
        p for p in response.get_json()["mentors"]
        if p["user_id"] == mentor_id
    )

    response = client.post(
        f"/api/admin/students/{student_profile['id']}/decision",
        json={"decision": "approved"},
        headers=admin_headers
    )
    assert response.status_code == 200

    response = client.post(
        f"/api/admin/mentors/{mentor_profile['id']}/decision",
        json={"decision": "approved"},
        headers=admin_headers
    )
    assert response.status_code == 200

    # --------------------------------------------------
    # PHASE 4: Admin establishes mentorship
    # --------------------------------------------------

    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": student_id,
            "mentor_id": mentor_id
        },
        headers=admin_headers
    )
    assert response.status_code == 201

    match_id = response.get_json()["match_id"]

    # --------------------------------------------------
    # PHASE 5: Student sends the first message
    # --------------------------------------------------

    response = client.post(
        f"/api/chat/{match_id}",
        headers=student_headers,
        json={"body": "Hello, mentor! I would like to discuss my career goals."}
    )
    assert response.status_code == 201

    student_message_data = response.get_json()

    assert student_message_data["message"] == "Message sent"
    assert student_message_data["data"]["body"] == (
        "Hello, mentor! I would like to discuss my career goals."
    )
    assert student_message_data["data"]["sender_id"] == student_id
    assert student_message_data["data"]["status"] == "sent"

    student_message_id = student_message_data["data"]["id"]

    # --------------------------------------------------
    # PHASE 6: Mentor retrieves and reads the message
    # --------------------------------------------------

    response = client.get(
        f"/api/chat/{match_id}",
        headers=mentor_headers
    )
    assert response.status_code == 200

    mentor_chat = response.get_json()["messages"]

    assert len(mentor_chat) == 1
    assert mentor_chat[0]["id"] == student_message_id
    assert mentor_chat[0]["body"] == (
        "Hello, mentor! I would like to discuss my career goals."
    )
    assert mentor_chat[0]["sender_id"] == student_id
    assert mentor_chat[0]["status"] is None

    # --------------------------------------------------
    # PHASE 7: Verify delivery and read receipts
    # --------------------------------------------------

    with app.app_context():
        student_message = db.session.get(Message, student_message_id)

        assert student_message is not None
        assert student_message.delivered_at is not None
        assert student_message.read_at is not None

    # --------------------------------------------------
    # PHASE 8: Mentor sends a reply
    # --------------------------------------------------

    response = client.post(
        f"/api/chat/{match_id}",
        headers=mentor_headers,
        json={"body": "Hello! Let's start by discussing your technical skills."}
    )
    assert response.status_code == 201

    mentor_message_data = response.get_json()

    assert mentor_message_data["message"] == "Message sent"
    assert mentor_message_data["data"]["body"] == (
        "Hello! Let's start by discussing your technical skills."
    )
    assert mentor_message_data["data"]["sender_id"] == mentor_id
    assert mentor_message_data["data"]["status"] == "sent"

    mentor_message_id = mentor_message_data["data"]["id"]

    # --------------------------------------------------
    # PHASE 9: Student retrieves the conversation
    # --------------------------------------------------

    response = client.get(
        f"/api/chat/{match_id}",
        headers=student_headers
    )
    assert response.status_code == 200

    student_chat = response.get_json()["messages"]

    assert len(student_chat) == 2

    assert student_chat[0]["id"] == student_message_id
    assert student_chat[0]["body"] == (
        "Hello, mentor! I would like to discuss my career goals."
    )
    assert student_chat[0]["sender_id"] == student_id
    assert student_chat[0]["status"] == "read"

    assert student_chat[1]["id"] == mentor_message_id
    assert student_chat[1]["body"] == (
        "Hello! Let's start by discussing your technical skills."
    )
    assert student_chat[1]["sender_id"] == mentor_id
    assert student_chat[1]["status"] is None

    # --------------------------------------------------
    # PHASE 10: Verify mentor reply delivery and read state
    # --------------------------------------------------

    with app.app_context():
        student_message = db.session.get(Message, student_message_id)
        mentor_message = db.session.get(Message, mentor_message_id)

        assert student_message.delivered_at is not None
        assert student_message.read_at is not None

        assert mentor_message is not None
        assert mentor_message.delivered_at is not None
        assert mentor_message.read_at is not None

    # --------------------------------------------------
    # PHASE 11: Final database audit
    # --------------------------------------------------

    with app.app_context():
        student = db.session.get(User, student_id)
        mentor = db.session.get(User, mentor_id)
        match = db.session.get(Match, match_id)

        messages = Message.query.filter_by(
            match_id=match_id
        ).order_by(Message.created_at).all()

        assert student.role == "student"
        assert mentor.role == "mentor"

        assert match is not None
        assert match.student_id == student_id
        assert match.mentor_id == mentor_id
        assert match.status == "active"

        assert len(messages) == 2
        assert messages[0].sender_id == student_id
        assert messages[1].sender_id == mentor_id

        assert all(message.delivered_at is not None for message in messages)
        assert all(message.read_at is not None for message in messages)