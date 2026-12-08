def test_MF03_student_mentor_matching_and_assignment(client, app, admin_auth_token):
    from app.extensions import db
    from app.models import User, StudentProfile, MentorProfile, Match

    # --------------------------------------------------
    # PHASE 1: Student registration and profile creation
    # --------------------------------------------------

    student_email = "mf03_student@test.com"
    password = "Password123"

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
    student_headers = {"Authorization": f"Bearer {student_token}"}

    response = client.post(
        "/api/profiles/student",
        headers=student_headers,
        json={
            "full_name": "MF03 Student",
            "goal": "job",
            "university": "IIT Madras",
            "desired_job_title": "Software Engineer",
            "target_country": "USA",
            "field_of_interest": "Python",
            "questions": "How do I prepare for software engineering roles?"
        }
    )
    assert response.status_code == 200
    assert response.get_json()["status"] == "pending"

    # --------------------------------------------------
    # PHASE 2: Mentor registration and profile creation
    # --------------------------------------------------

    mentor_email = "mf03_mentor@test.com"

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
    mentor_headers = {"Authorization": f"Bearer {mentor_token}"}

    response = client.post(
        "/api/profiles/mentor",
        headers=mentor_headers,
        json={
            "full_name": "MF03 Mentor",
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
    assert response.get_json()["status"] == "pending"

    # --------------------------------------------------
    # PHASE 3: Admin retrieves profiles and approves them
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
        p for p in student_profiles if p["user_id"] == student_id
    )
    student_profile_id = student_profile["id"]

    response = client.get(
        "/api/admin/mentors",
        headers=admin_headers
    )
    assert response.status_code == 200

    mentor_profiles = response.get_json()["mentors"]
    mentor_profile = next(
        p for p in mentor_profiles if p["user_id"] == mentor_id
    )
    mentor_profile_id = mentor_profile["id"]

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
    # PHASE 4: Admin requests mentor recommendations
    # --------------------------------------------------

    response = client.get(
        f"/api/matching/recommendations/{student_id}",
        headers=admin_headers
    )
    assert response.status_code == 200

    recommendations = response.get_json()
    all_recommendations = (
        recommendations["top_recommendations"]
        + recommendations["other_available_mentors"]
    )

    recommended_mentor = next(
        m for m in all_recommendations
        if m["mentor_user_id"] == mentor_id
    )
    
    assert recommended_mentor["mentor_user_id"] == mentor_id
    assert recommended_mentor["mentor"]["full_name"] == "MF03 Mentor"

    # --------------------------------------------------
    # PHASE 5: Admin assigns the mentor to the student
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

    assignment_data = response.get_json()
    assert assignment_data["message"] == "Mentor assigned"
    match_id = assignment_data["match_id"]

    # --------------------------------------------------
    # PHASE 6: Both participants retrieve their match
    # --------------------------------------------------

    response = client.get(
        "/api/matching/my-match",
        headers=student_headers
    )
    assert response.status_code == 200

    student_match = response.get_json()["match"]
    assert student_match is not None
    assert student_match["id"] == match_id
    assert student_match["status"] == "active"

    response = client.get(
        "/api/matching/my-match",
        headers=mentor_headers
    )
    assert response.status_code == 200

    mentor_match = response.get_json()["match"]
    assert mentor_match is not None
    assert mentor_match["id"] == match_id
    assert mentor_match["status"] == "active"

    # --------------------------------------------------
    # PHASE 7: Final database audit
    # --------------------------------------------------

    with app.app_context():
        student = db.session.get(User, student_id)
        mentor = db.session.get(User, mentor_id)

        student_profile = StudentProfile.query.filter_by(
            user_id=student_id
        ).first()

        mentor_profile = MentorProfile.query.filter_by(
            user_id=mentor_id
        ).first()

        match = db.session.get(Match, match_id)

        assert student.role == "student"
        assert mentor.role == "mentor"
        assert student_profile.status == "approved"
        assert mentor_profile.status == "approved"

        assert match is not None
        assert match.student_id == student_id
        assert match.mentor_id == mentor_id
        assert match.status == "active"