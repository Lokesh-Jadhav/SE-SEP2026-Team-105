def test_MF08_full_application_lifecycle(client, app, admin_user):
    """
    MF-08: Complete backend application lifecycle across Auth, Profiles,
    Admin, Matching, Scheduling, Goals, Chat, Mentorship and Feedback APIs.

    This test creates its own student and mentor through the public APIs.
    The hardcoded admin is supplied by the existing admin_user fixture and
    authenticates through the real login endpoint.
    """

    from app.extensions import db
    from datetime import datetime, timedelta, timezone
    from app.models import (
        User,
        StudentProfile,
        MentorProfile,
        Match,
        Availability,
        Meeting,
        Goal,
        Message,
        Feedback,
    )

    password = "Password123"

    # ==================================================
    # PHASE 1: Student and mentor registration + login
    # ==================================================

    student_email = "mf08_student@test.com"
    mentor_email = "mf08_mentor@test.com"

    response = client.post(
        "/api/auth/register",
        json={
            "email": student_email,
            "password": password,
            "role": "student",
        },
    )
    assert response.status_code == 201
    student_register_data = response.get_json()
    student_id = student_register_data["user"]["id"]
    assert student_register_data["user"]["role"] == "student"
    assert student_register_data["user"]["profile_completed"] is False

    response = client.post(
        "/api/auth/register",
        json={
            "email": mentor_email,
            "password": password,
            "role": "mentor",
        },
    )
    assert response.status_code == 201
    mentor_register_data = response.get_json()
    mentor_id = mentor_register_data["user"]["id"]
    assert mentor_register_data["user"]["role"] == "mentor"
    assert mentor_register_data["user"]["profile_completed"] is False

    # Student logs in and verifies authenticated identity.
    response = client.post(
        "/api/auth/login",
        json={"email": student_email, "password": password},
    )
    assert response.status_code == 200
    student_login_data = response.get_json()
    student_headers = {
        "Authorization": f"Bearer {student_login_data['token']}"
    }
    assert student_login_data["user"]["id"] == student_id
    assert student_login_data["user"]["role"] == "student"

    response = client.get("/api/auth/me", headers=student_headers)
    assert response.status_code == 200
    assert response.get_json()["user"]["email"] == student_email

    # Mentor logs in and verifies authenticated identity.
    response = client.post(
        "/api/auth/login",
        json={"email": mentor_email, "password": password},
    )
    assert response.status_code == 200
    mentor_login_data = response.get_json()
    mentor_headers = {
        "Authorization": f"Bearer {mentor_login_data['token']}"
    }
    assert mentor_login_data["user"]["id"] == mentor_id
    assert mentor_login_data["user"]["role"] == "mentor"

    response = client.get("/api/auth/me", headers=mentor_headers)
    assert response.status_code == 200
    assert response.get_json()["user"]["email"] == mentor_email

    # The admin is created by the existing fixture, then logs in normally.
    assert admin_user.email == "admin@test.com"
    response = client.post(
        "/api/auth/login",
        json={
            "email": "admin@test.com",
            "password": "password123",
        },
    )
    assert response.status_code == 200
    admin_login_data = response.get_json()
    admin_headers = {
        "Authorization": f"Bearer {admin_login_data['token']}"
    }
    assert admin_login_data["user"]["id"] == admin_user.id
    assert admin_login_data["user"]["role"] == "admin"

    response = client.get("/api/auth/me", headers=admin_headers)
    assert response.status_code == 200
    assert response.get_json()["user"]["role"] == "admin"

    # ==================================================
    # PHASE 2: Student and mentor profile onboarding
    # ==================================================

    response = client.post(
        "/api/profiles/student",
        headers=student_headers,
        json={
            "full_name": "MF08 Test Student",
            "goal": "job",
            "university": "IIT Madras",
            "desired_job_title": "Data Engineer",
            "target_country": "India",
            "field_of_interest": "Data Engineering",
            "questions": "How should I prepare for data engineering roles?",
        },
    )
    assert response.status_code == 200
    assert response.get_json()["status"] == "pending"

    response = client.get("/api/profiles/me", headers=student_headers)
    assert response.status_code == 200
    student_profile_data = response.get_json()["profile"]
    assert student_profile_data["full_name"] == "MF08 Test Student"
    assert student_profile_data["status"] == "pending"

    response = client.post(
        "/api/profiles/mentor",
        headers=mentor_headers,
        json={
            "full_name": "MF08 Test Mentor",
            "current_status": "working",
            "expertise": "Python, Data Engineering and Machine Learning",
            "university": "IIT Delhi",
            "country": "India",
            "degree": "MSc Computer Science",
            "job_title": "Senior Data Engineer",
            "company": "Example Technologies",
            "bio": "Experienced engineer mentoring aspiring data professionals.",
        },
    )
    assert response.status_code == 200
    assert response.get_json()["status"] == "pending"

    response = client.get("/api/profiles/me", headers=mentor_headers)
    assert response.status_code == 200
    mentor_profile_data = response.get_json()["profile"]
    assert mentor_profile_data["full_name"] == "MF08 Test Mentor"
    assert mentor_profile_data["status"] == "pending"
    assert mentor_profile_data["available"] is True

    # ==================================================
    # PHASE 3: Admin reviews and approves both profiles
    # ==================================================

    response = client.get("/api/admin/students", headers=admin_headers)
    assert response.status_code == 200
    student_profile_record = next(
        profile
        for profile in response.get_json()["students"]
        if profile["user_id"] == student_id
    )

    response = client.get("/api/admin/mentors", headers=admin_headers)
    assert response.status_code == 200
    mentor_profile_record = next(
        profile
        for profile in response.get_json()["mentors"]
        if profile["user_id"] == mentor_id
    )

    response = client.post(
        f"/api/admin/students/{student_profile_record['id']}/decision",
        headers=admin_headers,
        json={"decision": "approved"},
    )
    assert response.status_code == 200
    assert response.get_json()["message"] == "Student approved"

    response = client.post(
        f"/api/admin/mentors/{mentor_profile_record['id']}/decision",
        headers=admin_headers,
        json={"decision": "approved"},
    )
    assert response.status_code == 200
    assert response.get_json()["message"] == "Mentor approved"

    # ==================================================
    # PHASE 4: Admin matches student with mentor
    # ==================================================

    response = client.get(
        f"/api/matching/recommendations/{student_id}",
        headers=admin_headers,
    )
    assert response.status_code == 200
    recommendations = response.get_json()
    all_recommendations = (
        recommendations["top_recommendations"]
        + recommendations["other_available_mentors"]
    )
    recommended_mentor = next(
        item for item in all_recommendations
        if item["mentor_user_id"] == mentor_id
    )
    assert recommended_mentor["mentor"]["full_name"] == "MF08 Test Mentor"

    response = client.post(
        "/api/matching/assign",
        headers=admin_headers,
        json={
            "student_id": student_id,
            "mentor_id": mentor_id,
        },
    )
    assert response.status_code == 201
    assignment_data = response.get_json()
    assert assignment_data["message"] == "Mentor assigned"
    match_id = assignment_data["match_id"]

    response = client.get("/api/matching/my-match", headers=student_headers)
    assert response.status_code == 200
    student_match = response.get_json()["match"]
    assert student_match["id"] == match_id
    assert student_match["status"] == "active"

    response = client.get("/api/matching/my-match", headers=mentor_headers)
    assert response.status_code == 200
    mentor_match = response.get_json()["match"]
    assert mentor_match["id"] == match_id
    assert mentor_match["status"] == "active"

    # ==================================================
    # PHASE 5: Mentor availability + student session request
    # ==================================================

    start_time = (
    datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    + timedelta(days=2)
    )
    end_time = start_time + timedelta(hours=1)

    response = client.post(
        "/api/scheduling/availability",
        headers=mentor_headers,
        json={
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat()
        },
    )
    assert response.status_code == 201
    assert response.get_json()["message"] == "Availability added"

    response = client.get(
        f"/api/scheduling/availability/mentor/{mentor_id}",
        headers=student_headers,
    )
    assert response.status_code == 200
    availability = response.get_json()["availability"]
    assert len(availability) == 1
    availability_id = availability[0]["id"]
    assert availability[0]["is_booked"] is False
    assert availability[0]["start_time"] == start_time.isoformat()
    assert availability[0]["end_time"] == end_time.isoformat()

    response = client.post(
        "/api/scheduling/request",
        headers=student_headers,
        json={"availability_id": availability_id},
    )
    assert response.status_code == 201
    meeting_id = response.get_json()["meeting_id"]
    assert response.get_json()["message"] == "Meeting requested"

    # Both participants can see the pending session.
    response = client.get("/api/scheduling/meetings", headers=student_headers)
    assert response.status_code == 200
    student_meetings = response.get_json()["meetings"]
    assert len(student_meetings) == 1
    assert student_meetings[0]["id"] == meeting_id
    assert student_meetings[0]["status"] == "pending"
    assert student_meetings[0]["meet_link"] is None

    response = client.get("/api/scheduling/meetings", headers=mentor_headers)
    assert response.status_code == 200
    mentor_meetings = response.get_json()["meetings"]
    assert len(mentor_meetings) == 1
    assert mentor_meetings[0]["id"] == meeting_id
    assert mentor_meetings[0]["status"] == "pending"

    # Mentor accepts the session.
    response = client.post(
        f"/api/scheduling/meetings/{meeting_id}/decision",
        headers=mentor_headers,
        json={"decision": "accepted"},
    )
    assert response.status_code == 200
    meeting_decision = response.get_json()
    assert meeting_decision["message"] == "Meeting accepted"
    meet_link = meeting_decision["meet_link"]
    assert meet_link.startswith("https://meet.jit.si/mentorbridge-")
    assert len(meet_link.rsplit("-", 1)[-1]) == 12

    response = client.get("/api/scheduling/meetings", headers=student_headers)
    assert response.status_code == 200
    accepted_meeting = next(
        meeting
        for meeting in response.get_json()["meetings"]
        if meeting["id"] == meeting_id
    )
    assert accepted_meeting["status"] == "accepted"
    assert accepted_meeting["meet_link"] == meet_link

     # Mentor independently sees the accepted session and generated link.
    response = client.get("/api/scheduling/meetings", headers=mentor_headers)
    assert response.status_code == 200
    mentor_accepted_meeting = next(
        meeting
        for meeting in response.get_json()["meetings"]
        if meeting["id"] == meeting_id
    )
    assert mentor_accepted_meeting["status"] == "accepted"
    assert mentor_accepted_meeting["meet_link"] == meet_link

    # ==================================================
    # PHASE 6: Mentor creates goals; student completes one;
    #          mentor deletes the other
    # ==================================================

    response = client.get("/api/goals/", headers=student_headers)
    assert response.status_code == 200
    assert response.get_json()["goals"] == []
    assert response.get_json()["progress"] == {
        "total": 0,
        "completed": 0,
        "percentage": 0,
    }

    response = client.post(
        "/api/goals/",
        headers=mentor_headers,
        json={
            "title": "Complete Python revision",
            "description": "Revise Python fundamentals and solve practice problems",
            "due_date": "2026-12-20",
        },
    )
    assert response.status_code == 201
    goal_a = response.get_json()["goal"]
    goal_a_id = goal_a["id"]
    assert goal_a["title"] == "Complete Python revision"
    assert goal_a["completed"] is False

    response = client.post(
        "/api/goals/",
        headers=mentor_headers,
        json={
            "title": "Build a small data pipeline",
            "description": "Apply Python and SQL skills in a practical project",
            "due_date": "2026-12-27",
        },
    )
    assert response.status_code == 201
    goal_b = response.get_json()["goal"]
    goal_b_id = goal_b["id"]
    assert goal_b["title"] == "Build a small data pipeline"

    response = client.get("/api/goals/", headers=student_headers)
    assert response.status_code == 200
    student_goals = response.get_json()
    assert len(student_goals["goals"]) == 2
    assert student_goals["progress"] == {
        "total": 2,
        "completed": 0,
        "percentage": 0,
    }

    # Student marks Goal A as completed.
    response = client.post(
        f"/api/goals/{goal_a_id}/toggle",
        headers=student_headers,
    )
    assert response.status_code == 200
    completed_goal = response.get_json()["goal"]
    assert completed_goal["id"] == goal_a_id
    assert completed_goal["completed"] is True
    assert completed_goal["completed_at"] is not None

    # Mentor independently sees the completed state.
    response = client.get("/api/goals/", headers=mentor_headers)
    assert response.status_code == 200
    mentor_goals = response.get_json()
    mentor_goal_a = next(
        goal for goal in mentor_goals["goals"]
        if goal["id"] == goal_a_id
    )
    assert mentor_goal_a["completed"] is True
    assert mentor_goal_a["completed_at"] is not None
    assert mentor_goals["progress"]["percentage"] == 50

    # Mentor deletes Goal B.
    response = client.delete(
        f"/api/goals/{goal_b_id}",
        headers=mentor_headers,
    )
    assert response.status_code == 200
    assert response.get_json()["message"] == "Goal deleted"

    # Student sees Goal A remaining and progress at 100%.
    response = client.get("/api/goals/", headers=student_headers)
    assert response.status_code == 200
    final_goals = response.get_json()
    assert len(final_goals["goals"]) == 1
    assert final_goals["goals"][0]["id"] == goal_a_id
    assert final_goals["goals"][0]["completed"] is True
    assert final_goals["progress"] == {
        "total": 1,
        "completed": 1,
        "percentage": 100,
    }

    # ==================================================
    # PHASE 7: Student and mentor exchange chat messages
    # ==================================================

    student_message_body = (
        "Hello, mentor! I have completed my Python revision goal."
    )
    response = client.post(
        f"/api/chat/{match_id}",
        headers=student_headers,
        json={"body": student_message_body},
    )
    assert response.status_code == 201
    student_message_data = response.get_json()["data"]
    student_message_id = student_message_data["id"]
    assert student_message_data["body"] == student_message_body
    assert student_message_data["sender_id"] == student_id
    assert student_message_data["status"] == "sent"

    # Mentor retrieves the conversation; this marks the incoming message read.
    response = client.get(f"/api/chat/{match_id}", headers=mentor_headers)
    assert response.status_code == 200
    mentor_chat = response.get_json()["messages"]
    assert len(mentor_chat) == 1
    assert mentor_chat[0]["id"] == student_message_id
    assert mentor_chat[0]["status"] is None

    mentor_message_body = (
        "Excellent progress! Let's discuss your next data engineering steps."
    )
    response = client.post(
        f"/api/chat/{match_id}",
        headers=mentor_headers,
        json={"body": mentor_message_body},
    )
    assert response.status_code == 201
    mentor_message_data = response.get_json()["data"]
    mentor_message_id = mentor_message_data["id"]
    assert mentor_message_data["body"] == mentor_message_body
    assert mentor_message_data["sender_id"] == mentor_id
    assert mentor_message_data["status"] == "sent"

    # Student retrieves the reply; incoming message becomes read.
    response = client.get(f"/api/chat/{match_id}", headers=student_headers)
    assert response.status_code == 200
    student_chat = response.get_json()["messages"]
    assert len(student_chat) == 2
    assert student_chat[0]["id"] == student_message_id
    assert student_chat[0]["status"] == "read"
    assert student_chat[1]["id"] == mentor_message_id
    assert student_chat[1]["status"] is None

    # ==================================================
    # PHASE 8: Student ends the mentorship
    # ==================================================

    response = client.post(
        "/api/mentorship/end-request",
        headers=student_headers,
    )
    assert response.status_code == 200
    end_data = response.get_json()
    assert end_data["message"] == "Mentorship ended"
    assert end_data["match_id"] == match_id
    assert end_data["status"] == "ended"

    response = client.get("/api/mentorship/ended", headers=student_headers)
    assert response.status_code == 200
    student_ended = response.get_json()["matches"]
    assert len(student_ended) == 1
    assert student_ended[0]["id"] == match_id
    assert student_ended[0]["ended_by"] == "student"
    assert student_ended[0]["feedback_submitted"] is False
    assert student_ended[0]["ended_at"] is not None

    response = client.get("/api/mentorship/ended", headers=mentor_headers)
    assert response.status_code == 200
    mentor_ended = response.get_json()["matches"]
    assert len(mentor_ended) == 1
    assert mentor_ended[0]["id"] == match_id
    assert mentor_ended[0]["ended_by"] == "student"
    assert mentor_ended[0]["feedback_submitted"] is False

    # ==================================================
    # PHASE 9: Both participants submit feedback
    # ==================================================

    response = client.post(
        "/api/mentorship/feedback",
        headers=student_headers,
        json={
            "match_id": match_id,
            "rating": 5,
            "comments": "Excellent mentorship experience.",
        },
    )
    assert response.status_code == 201
    assert response.get_json() == {"message": "Feedback submitted"}

    response = client.post(
        "/api/mentorship/feedback",
        headers=mentor_headers,
        json={
            "match_id": match_id,
            "rating": 4,
            "comments": "Excellent student engagement.",
        },
    )
    assert response.status_code == 201
    assert response.get_json() == {"message": "Feedback submitted"}

    response = client.get("/api/mentorship/ended", headers=student_headers)
    assert response.status_code == 200
    assert response.get_json()["matches"][0]["feedback_submitted"] is True

    response = client.get("/api/mentorship/ended", headers=mentor_headers)
    assert response.status_code == 200
    assert response.get_json()["matches"][0]["feedback_submitted"] is True

    # ==================================================
    # PHASE 10: Admin reviews feedback and final metrics
    # ==================================================

    response = client.get("/api/admin/feedback", headers=admin_headers)
    assert response.status_code == 200
    admin_feedback = response.get_json()["feedback"]

    match_feedback = [
        item
        for item in admin_feedback
        if item["match_id"] == match_id
    ]
    assert len(match_feedback) == 2

    feedback_by_role = {
        item["user_role"]: item
        for item in match_feedback
    }
    assert feedback_by_role["student"]["rating"] == 5
    assert feedback_by_role["student"]["comments"] == (
        "Excellent mentorship experience."
    )
    assert feedback_by_role["mentor"]["rating"] == 4
    assert feedback_by_role["mentor"]["comments"] == (
        "Excellent student engagement."
    )

    response = client.get("/api/admin/metrics", headers=admin_headers)
    assert response.status_code == 200
    metrics = response.get_json()
    assert metrics["total_students"] == 1
    assert metrics["total_mentors"] == 1
    assert metrics["pending_students"] == 0
    assert metrics["pending_mentors"] == 0
    assert metrics["active_matches"] == 0
    assert metrics["ended_matches"] == 1
    assert metrics["feedback_count"] == 2

    # ==================================================
    # PHASE 11: Final database audit
    # ==================================================

    with app.app_context():
        student = db.session.get(User, student_id)
        mentor = db.session.get(User, mentor_id)
        admin = db.session.get(User, admin_user.id)

        student_profile = StudentProfile.query.filter_by(
            user_id=student_id
        ).first()
        mentor_profile = MentorProfile.query.filter_by(
            user_id=mentor_id
        ).first()
        match = db.session.get(Match, match_id)
        slot = db.session.get(Availability, availability_id)
        meeting = db.session.get(Meeting, meeting_id)

        goal_a_record = db.session.get(Goal, goal_a_id)
        goal_b_record = db.session.get(Goal, goal_b_id)

        messages = Message.query.filter_by(
            match_id=match_id
        ).order_by(Message.created_at).all()
        feedback_records = Feedback.query.filter_by(
            match_id=match_id
        ).all()

        assert student is not None
        assert student.role == "student"
        assert student.profile_completed is True
        assert mentor is not None
        assert mentor.role == "mentor"
        assert mentor.profile_completed is True
        assert admin is not None
        assert admin.role == "admin"

        assert student_profile is not None
        assert student_profile.status == "approved"
        assert mentor_profile is not None
        assert mentor_profile.status == "approved"

        assert match is not None
        assert match.student_id == student_id
        assert match.mentor_id == mentor_id
        assert match.status == "ended"
        assert match.student_end_requested is True
        assert match.mentor_end_requested is False
        assert match.ended_at is not None

        assert slot is not None
        assert slot.mentor_id == mentor_id
        assert slot.is_booked is True

        assert meeting is not None
        assert meeting.match_id == match_id
        assert meeting.availability_id == availability_id
        assert meeting.student_id == student_id
        assert meeting.mentor_id == mentor_id
        assert meeting.status == "accepted"
        assert meeting.meet_link == meet_link

        assert goal_a_record is not None
        assert goal_a_record.match_id == match_id
        assert goal_a_record.created_by_id == mentor_id
        assert goal_a_record.completed is True
        assert goal_a_record.completed_at is not None
        assert goal_b_record is None

        assert len(messages) == 2
        assert messages[0].id == student_message_id
        assert messages[0].sender_id == student_id
        assert messages[1].id == mentor_message_id
        assert messages[1].sender_id == mentor_id
        assert all(message.delivered_at is not None for message in messages)
        assert all(message.read_at is not None for message in messages)

        assert len(feedback_records) == 2
        assert {
            (feedback.user_id, feedback.rating)
            for feedback in feedback_records
        } == {
            (student_id, 5),
            (mentor_id, 4),
        }