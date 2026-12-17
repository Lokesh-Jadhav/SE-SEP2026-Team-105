def test_MF04_mentor_availability_and_session_scheduling(
    client, app, admin_auth_token
):
    from app.extensions import db
    from app.models import User, StudentProfile, MentorProfile
    from app.models import Match, Availability, Meeting
    from datetime import datetime, timedelta, timezone

    password = "Password123"

    # --------------------------------------------------
    # PHASE 1: Register student and create profile
    # --------------------------------------------------

    student_email = "mf04_student@test.com"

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
            "full_name": "MF04 Student",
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
    # PHASE 2: Register mentor and create profile
    # --------------------------------------------------

    mentor_email = "mf04_mentor@test.com"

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
            "full_name": "MF04 Mentor",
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
    # PHASE 4: Admin assigns mentor to student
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
    # PHASE 5: Mentor publishes availability
    # --------------------------------------------------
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
        }
    )
    assert response.status_code == 201
    assert response.get_json()["message"] == "Availability added"

    # --------------------------------------------------
    # PHASE 6: Student discovers mentor availability
    # --------------------------------------------------

    response = client.get(
        f"/api/scheduling/availability/mentor/{mentor_id}",
        headers=student_headers
    )
    assert response.status_code == 200

    availability = response.get_json()["availability"]

    assert len(availability) == 1

    slot = availability[0]
    availability_id = slot["id"]

    assert slot["start_time"] == start_time.isoformat()
    assert slot["end_time"] == end_time.isoformat()
    assert slot["is_booked"] is False

    # --------------------------------------------------
    # PHASE 7: Student requests a meeting
    # --------------------------------------------------

    response = client.post(
        "/api/scheduling/request",
        headers=student_headers,
        json={"availability_id": availability_id}
    )
    assert response.status_code == 201

    request_data = response.get_json()
    assert request_data["message"] == "Meeting requested"

    meeting_id = request_data["meeting_id"]

    # --------------------------------------------------
    # PHASE 8: Both participants retrieve pending meeting
    # --------------------------------------------------

    response = client.get(
        "/api/scheduling/meetings",
        headers=student_headers
    )
    assert response.status_code == 200

    student_meetings = response.get_json()["meetings"]

    assert len(student_meetings) == 1
    assert student_meetings[0]["id"] == meeting_id
    assert student_meetings[0]["match_id"] == match_id
    assert student_meetings[0]["status"] == "pending"
    assert student_meetings[0]["meet_link"] is None

    response = client.get(
        "/api/scheduling/meetings",
        headers=mentor_headers
    )
    assert response.status_code == 200

    mentor_meetings = response.get_json()["meetings"]

    assert len(mentor_meetings) == 1
    assert mentor_meetings[0]["id"] == meeting_id
    assert mentor_meetings[0]["status"] == "pending"

    # --------------------------------------------------
    # PHASE 9: Mentor accepts the meeting
    # --------------------------------------------------

    response = client.post(
        f"/api/scheduling/meetings/{meeting_id}/decision",
        headers=mentor_headers,
        json={"decision": "accepted"}
    )
    assert response.status_code == 200

    decision_data = response.get_json()

    assert decision_data["message"] == "Meeting accepted"
    assert decision_data["meet_link"].startswith(
        "https://meet.jit.si/mentorbridge-"
    )
    assert len(decision_data["meet_link"].rsplit("-", 1)[-1]) == 12

    meet_link = decision_data["meet_link"]

    # --------------------------------------------------
    # PHASE 10: Student retrieves accepted meeting
    # --------------------------------------------------

    response = client.get(
        "/api/scheduling/meetings",
        headers=student_headers
    )
    assert response.status_code == 200

    student_meetings = response.get_json()["meetings"]

    assert len(student_meetings) == 1
    assert student_meetings[0]["id"] == meeting_id
    assert student_meetings[0]["status"] == "accepted"
    assert student_meetings[0]["meet_link"] == meet_link

    # --------------------------------------------------
    # PHASE 11: Final database audit
    # --------------------------------------------------

    with app.app_context():
        student = db.session.get(User, student_id)
        mentor = db.session.get(User, mentor_id)

        match = db.session.get(Match, match_id)
        slot = db.session.get(Availability, availability_id)
        meeting = db.session.get(Meeting, meeting_id)

        assert student.role == "student"
        assert mentor.role == "mentor"

        assert match is not None
        assert match.student_id == student_id
        assert match.mentor_id == mentor_id
        assert match.status == "active"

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
