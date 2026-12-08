def test_MF06_mentorship_completion_and_feedback(
    client, app, admin_auth_token
):
    from app.extensions import db
    from app.models import User, StudentProfile, MentorProfile
    from app.models import Match, Feedback

    password = "Password123"

    # --------------------------------------------------
    # PHASE 1: Student registration and onboarding
    # --------------------------------------------------

    student_email = "mf06_student@test.com"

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
            "full_name": "MF06 Student",
            "goal": "job",
            "university": "IIT Madras",
            "desired_job_title": "Data Engineer",
            "target_country": "India",
            "field_of_interest": "Data Engineering",
            "questions": "How can I prepare for data engineering roles?"
        }
    )
    assert response.status_code == 200

    # --------------------------------------------------
    # PHASE 2: Mentor registration and onboarding
    # --------------------------------------------------

    mentor_email = "mf06_mentor@test.com"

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
            "full_name": "MF06 Mentor",
            "current_status": "working",
            "expertise": "Python and Data Engineering",
            "university": "IIT Delhi",
            "country": "India",
            "degree": "MS Computer Science",
            "job_title": "Data Engineer",
            "company": "Example Corp",
            "bio": "Experienced data engineering professional."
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
    # PHASE 5: Student ends the mentorship
    # --------------------------------------------------

    response = client.post(
        "/api/mentorship/end-request",
        headers=student_headers
    )

    assert response.status_code == 200
    assert response.get_json()["message"] == "Mentorship ended"
    assert response.get_json()["match_id"] == match_id
    assert response.get_json()["status"] == "ended"

    # --------------------------------------------------
    # PHASE 6: Both participants retrieve ended mentorship
    # --------------------------------------------------

    response = client.get(
        "/api/mentorship/ended",
        headers=student_headers
    )
    assert response.status_code == 200

    student_ended = response.get_json()["matches"]

    assert len(student_ended) == 1
    assert student_ended[0]["id"] == match_id
    assert student_ended[0]["ended_by"] == "student"
    assert student_ended[0]["feedback_submitted"] is False
    assert student_ended[0]["ended_at"] is not None

    response = client.get(
        "/api/mentorship/ended",
        headers=mentor_headers
    )
    assert response.status_code == 200

    mentor_ended = response.get_json()["matches"]

    assert len(mentor_ended) == 1
    assert mentor_ended[0]["id"] == match_id
    assert mentor_ended[0]["ended_by"] == "student"
    assert mentor_ended[0]["feedback_submitted"] is False

    # --------------------------------------------------
    # PHASE 7: Student submits feedback
    # --------------------------------------------------

    response = client.post(
        "/api/mentorship/feedback",
        headers=student_headers,
        json={
            "match_id": match_id,
            "rating": 5,
            "comments": "Excellent mentorship experience."
        }
    )

    assert response.status_code == 201
    assert response.get_json() == {
        "message": "Feedback submitted"
    }

    # --------------------------------------------------
    # PHASE 8: Mentor independently submits feedback
    # --------------------------------------------------

    response = client.post(
        "/api/mentorship/feedback",
        headers=mentor_headers,
        json={
            "match_id": match_id,
            "rating": 4,
            "comments": "Excellent student engagement."
        }
    )

    assert response.status_code == 201
    assert response.get_json() == {
        "message": "Feedback submitted"
    }

    # --------------------------------------------------
    # PHASE 9: Verify individual feedback status
    # --------------------------------------------------

    response = client.get(
        "/api/mentorship/ended",
        headers=student_headers
    )
    assert response.status_code == 200

    student_ended = response.get_json()["matches"]

    assert len(student_ended) == 1
    assert student_ended[0]["id"] == match_id
    assert student_ended[0]["feedback_submitted"] is True

    response = client.get(
        "/api/mentorship/ended",
        headers=mentor_headers
    )
    assert response.status_code == 200

    mentor_ended = response.get_json()["matches"]

    assert len(mentor_ended) == 1
    assert mentor_ended[0]["id"] == match_id
    assert mentor_ended[0]["feedback_submitted"] is True

    # --------------------------------------------------
    # PHASE 10: Final database audit
    # --------------------------------------------------

    with app.app_context():

        student = db.session.get(User, student_id)
        mentor = db.session.get(User, mentor_id)
        match = db.session.get(Match, match_id)

        assert student is not None
        assert mentor is not None

        assert match is not None
        assert match.student_id == student_id
        assert match.mentor_id == mentor_id
        assert match.status == "ended"
        assert match.student_end_requested is True
        assert match.mentor_end_requested is False
        assert match.ended_at is not None

        feedback_records = Feedback.query.filter_by(
            match_id=match_id
        ).all()

        assert len(feedback_records) == 2

        feedback_by_user = {
            feedback.user_id: feedback
            for feedback in feedback_records
        }

        assert set(feedback_by_user.keys()) == {
            student_id,
            mentor_id
        }

        assert feedback_by_user[student_id].rating == 5
        assert (
            feedback_by_user[student_id].comments
            == "Excellent mentorship experience."
        )

        assert feedback_by_user[mentor_id].rating == 4
        assert (
            feedback_by_user[mentor_id].comments
            == "Excellent student engagement."
        )