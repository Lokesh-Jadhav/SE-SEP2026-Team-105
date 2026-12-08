def test_MF07_admin_oversight_and_feedback_review(
    client, app, admin_auth_token
):
    from app.extensions import db
    from app.models import User, StudentProfile, MentorProfile
    from app.models import Match, Feedback

    password = "Password123"

    # --------------------------------------------------
    # PHASE 1: Student registration and profile creation
    # --------------------------------------------------

    student_email = "mf07_student@test.com"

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
    student_headers = {
        "Authorization": f"Bearer {response.get_json()['token']}"
    }

    response = client.post(
        "/api/profiles/student",
        headers=student_headers,
        json={
            "full_name": "MF07 Student",
            "goal": "job",
            "university": "IIT Madras",
            "desired_job_title": "Data Engineer",
            "target_country": "India",
            "field_of_interest": "Data Engineering",
            "questions": "How can I prepare for data engineering roles?"
        }
    )
    assert response.status_code == 200
    assert response.get_json()["status"] == "pending"

    # --------------------------------------------------
    # PHASE 2: Mentor registration and profile creation
    # --------------------------------------------------

    mentor_email = "mf07_mentor@test.com"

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
    mentor_headers = {
        "Authorization": f"Bearer {response.get_json()['token']}"
    }

    response = client.post(
        "/api/profiles/mentor",
        headers=mentor_headers,
        json={
            "full_name": "MF07 Mentor",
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
    assert response.get_json()["status"] == "pending"

    # --------------------------------------------------
    # PHASE 3: Admin retrieves pending student and mentor profiles
    # --------------------------------------------------

    admin_headers = {
        "Authorization": f"Bearer {admin_auth_token}"
    }

    response = client.get(
        "/api/admin/students",
        headers=admin_headers
    )
    assert response.status_code == 200

    student_profiles = response.get_json()["students"]
    student_profile = next(
        profile for profile in student_profiles
        if profile["user_id"] == student_id
    )
    student_profile_id = student_profile["id"]

    assert student_profile["email"] == student_email
    assert student_profile["full_name"] == "MF07 Student"
    assert student_profile["status"] == "pending"

    response = client.get(
        "/api/admin/mentors",
        headers=admin_headers
    )
    assert response.status_code == 200

    mentor_profiles = response.get_json()["mentors"]
    mentor_profile = next(
        profile for profile in mentor_profiles
        if profile["user_id"] == mentor_id
    )
    mentor_profile_id = mentor_profile["id"]

    assert mentor_profile["email"] == mentor_email
    assert mentor_profile["full_name"] == "MF07 Mentor"
    assert mentor_profile["status"] == "pending"
    assert mentor_profile["available"] is True

    # --------------------------------------------------
    # PHASE 4: Admin approves both profiles
    # --------------------------------------------------

    response = client.post(
        f"/api/admin/students/{student_profile_id}/decision",
        json={"decision": "approved"},
        headers=admin_headers
    )
    assert response.status_code == 200
    assert response.get_json()["message"] == "Student approved"

    response = client.post(
        f"/api/admin/mentors/{mentor_profile_id}/decision",
        json={"decision": "approved"},
        headers=admin_headers
    )
    assert response.status_code == 200
    assert response.get_json()["message"] == "Mentor approved"

    # --------------------------------------------------
    # PHASE 5: Admin reviews platform metrics
    # --------------------------------------------------

    response = client.get(
        "/api/admin/metrics",
        headers=admin_headers
    )
    assert response.status_code == 200

    metrics = response.get_json()
    assert metrics["total_students"] == 1
    assert metrics["total_mentors"] == 1
    assert metrics["pending_students"] == 0
    assert metrics["pending_mentors"] == 0
    assert metrics["active_matches"] == 0
    assert metrics["ended_matches"] == 0
    assert metrics["feedback_count"] == 0

    # --------------------------------------------------
    # PHASE 6: Admin establishes the mentorship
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
    # PHASE 7: Student ends the mentorship
    # --------------------------------------------------

    response = client.post(
        "/api/mentorship/end-request",
        headers=student_headers
    )
    assert response.status_code == 200
    assert response.get_json()["match_id"] == match_id
    assert response.get_json()["status"] == "ended"

    # --------------------------------------------------
    # PHASE 8: Both participants submit feedback
    # --------------------------------------------------

    response = client.post(
        "/api/mentorship/feedback",
        headers=student_headers,
        json={
            "match_id": match_id,
            "rating": 5,
            "comments": "Helpful guidance throughout the mentorship."
        }
    )
    assert response.status_code == 201
    assert response.get_json() == {"message": "Feedback submitted"}

    response = client.post(
        "/api/mentorship/feedback",
        headers=mentor_headers,
        json={
            "match_id": match_id,
            "rating": 4,
            "comments": "A motivated and engaged student."
        }
    )
    assert response.status_code == 201
    assert response.get_json() == {"message": "Feedback submitted"}

    # --------------------------------------------------
    # PHASE 9: Admin reviews submitted feedback
    # --------------------------------------------------

    response = client.get(
        "/api/admin/feedback",
        headers=admin_headers
    )
    assert response.status_code == 200

    feedback_records = response.get_json()["feedback"]
    feedback_by_email = {
        feedback["user_email"]: feedback
        for feedback in feedback_records
        if feedback["match_id"] == match_id
    }

    assert len(feedback_by_email) == 2
    assert feedback_by_email[student_email]["user_role"] == "student"
    assert feedback_by_email[student_email]["rating"] == 5
    assert feedback_by_email[student_email]["comments"] == (
        "Helpful guidance throughout the mentorship."
    )
    assert feedback_by_email[mentor_email]["user_role"] == "mentor"
    assert feedback_by_email[mentor_email]["rating"] == 4
    assert feedback_by_email[mentor_email]["comments"] == (
        "A motivated and engaged student."
    )

    # --------------------------------------------------
    # PHASE 10: Admin verifies updated platform metrics
    # --------------------------------------------------

    response = client.get(
        "/api/admin/metrics",
        headers=admin_headers
    )
    assert response.status_code == 200

    metrics = response.get_json()
    assert metrics["total_students"] == 1
    assert metrics["total_mentors"] == 1
    assert metrics["pending_students"] == 0
    assert metrics["pending_mentors"] == 0
    assert metrics["active_matches"] == 0
    assert metrics["ended_matches"] == 1
    assert metrics["feedback_count"] == 2

    # --------------------------------------------------
    # PHASE 11: Final database audit
    # --------------------------------------------------

    with app.app_context():
        student = db.session.get(User, student_id)
        mentor = db.session.get(User, mentor_id)
        student_profile = db.session.get(StudentProfile, student_profile_id)
        mentor_profile = db.session.get(MentorProfile, mentor_profile_id)
        match = db.session.get(Match, match_id)

        feedback_records = Feedback.query.filter_by(
            match_id=match_id
        ).all()

        assert student is not None
        assert student.role == "student"
        assert mentor is not None
        assert mentor.role == "mentor"

        assert student_profile.status == "approved"
        assert mentor_profile.status == "approved"

        assert match is not None
        assert match.student_id == student_id
        assert match.mentor_id == mentor_id
        assert match.status == "ended"

        assert len(feedback_records) == 2
        assert {feedback.user_id for feedback in feedback_records} == {
            student_id,
            mentor_id
        }