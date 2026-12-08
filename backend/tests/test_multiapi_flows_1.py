
def test_MF01_student_registration_and_onboarding(client, app):
    """
    MF-01: Student registration, authentication, profile creation
    and profile retrieval across multiple APIs.
    """

    # --------------------------------------------------
    # Phase 1: Student registration
    # --------------------------------------------------

    register_response = client.post(
        "/api/auth/register",
        json={
            "email": "mf01_student@test.com",
            "password": "Password123",
            "role": "student"
        }
    )

    assert register_response.status_code == 201

    register_data = register_response.get_json()

    assert register_data["user"]["email"] == "mf01_student@test.com"
    assert register_data["user"]["role"] == "student"
    assert register_data["user"]["profile_completed"] is False
    assert "token" in register_data

    # --------------------------------------------------
    # Phase 2: Student login
    # --------------------------------------------------

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "mf01_student@test.com",
            "password": "Password123"
        }
    )

    assert login_response.status_code == 200

    login_data = login_response.get_json()
    student_token = login_data["token"]

    assert login_data["user"]["email"] == "mf01_student@test.com"
    assert login_data["user"]["role"] == "student"

    student_headers = {
        "Authorization": f"Bearer {student_token}"
    }

    # --------------------------------------------------
    # Phase 3: Verify authenticated identity
    # --------------------------------------------------

    me_response = client.get(
        "/api/auth/me",
        headers=student_headers
    )

    assert me_response.status_code == 200

    me_data = me_response.get_json()

    assert me_data["user"]["email"] == "mf01_student@test.com"
    assert me_data["user"]["role"] == "student"
    assert me_data["user"]["profile_completed"] is False

    # --------------------------------------------------
    # Phase 4: Create student profile
    # --------------------------------------------------

    profile_response = client.post(
        "/api/profiles/student",
        json={
            "full_name": "MF01 Test Student",
            "goal": "job",
            "university": "IIT Madras",
            "desired_job_title": "Data Engineer",
            "target_country": "India",
            "field_of_interest": "Data Engineering",
            "questions": "How should I prepare for data engineering roles?"
        },
        headers=student_headers
    )

    assert profile_response.status_code == 200

    profile_data = profile_response.get_json()

    assert profile_data["message"] == "Student profile saved"
    assert profile_data["status"] == "pending"

    # --------------------------------------------------
    # Phase 5: Retrieve student profile
    # --------------------------------------------------

    retrieve_response = client.get(
        "/api/profiles/me",
        headers=student_headers
    )

    assert retrieve_response.status_code == 200

    retrieved_profile = retrieve_response.get_json()["profile"]

    assert retrieved_profile is not None
    assert retrieved_profile["full_name"] == "MF01 Test Student"
    assert retrieved_profile["goal"] == "job"
    assert retrieved_profile["university"] == "IIT Madras"
    assert retrieved_profile["desired_job_title"] == "Data Engineer"
    assert retrieved_profile["status"] == "pending"

    # --------------------------------------------------
    # Phase 6: Verify final database state
    # --------------------------------------------------

    from app.models import User, StudentProfile
    from app.extensions import db

    with app.app_context():
        user = db.session.get(
            User,
            register_data["user"]["id"]
        )

        assert user is not None
        assert user.profile_completed is True

        profile = StudentProfile.query.filter_by(
            user_id=user.id
        ).first()

        assert profile is not None
        assert profile.full_name == "MF01 Test Student"
        assert profile.status == "pending"



