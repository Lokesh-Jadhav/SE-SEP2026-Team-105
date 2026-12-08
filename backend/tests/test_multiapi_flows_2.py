
def test_MF02_mentor_registration_and_onboarding(client, app):
    """
    MF-02: Mentor registration, authentication, profile creation
    and profile retrieval across multiple APIs.
    """

    # --------------------------------------------------
    # Phase 1: Mentor registration
    # --------------------------------------------------

    register_response = client.post(
        "/api/auth/register",
        json={
            "email": "mf02_mentor@test.com",
            "password": "Password123",
            "role": "mentor"
        }
    )

    assert register_response.status_code == 201

    register_data = register_response.get_json()

    assert register_data["user"]["email"] == "mf02_mentor@test.com"
    assert register_data["user"]["role"] == "mentor"
    assert register_data["user"]["profile_completed"] is False
    assert "token" in register_data

    # --------------------------------------------------
    # Phase 2: Mentor login
    # --------------------------------------------------

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "mf02_mentor@test.com",
            "password": "Password123"
        }
    )

    assert login_response.status_code == 200

    login_data = login_response.get_json()
    mentor_token = login_data["token"]

    assert login_data["user"]["email"] == "mf02_mentor@test.com"
    assert login_data["user"]["role"] == "mentor"

    mentor_headers = {
        "Authorization": f"Bearer {mentor_token}"
    }

    # --------------------------------------------------
    # Phase 3: Verify authenticated identity
    # --------------------------------------------------

    me_response = client.get(
        "/api/auth/me",
        headers=mentor_headers
    )

    assert me_response.status_code == 200

    me_data = me_response.get_json()

    assert me_data["user"]["email"] == "mf02_mentor@test.com"
    assert me_data["user"]["role"] == "mentor"
    assert me_data["user"]["profile_completed"] is False

    # --------------------------------------------------
    # Phase 4: Create mentor profile
    # --------------------------------------------------

    profile_response = client.post(
        "/api/profiles/mentor",
        json={
            "full_name": "MF02 Test Mentor",
            "current_status": "working",
            "expertise": "Python, Data Engineering and Machine Learning",
            "university": "IIT Madras",
            "country": "India",
            "degree": "MSc Computer Science",
            "job_title": "Senior Data Engineer",
            "company": "Example Technologies",
            "bio": "Experienced engineer mentoring aspiring data professionals."
        },
        headers=mentor_headers
    )

    assert profile_response.status_code == 200

    profile_data = profile_response.get_json()

    assert profile_data["message"] == "Mentor profile submitted for review"
    assert profile_data["status"] == "pending"

    # --------------------------------------------------
    # Phase 5: Retrieve mentor profile
    # --------------------------------------------------

    retrieve_response = client.get(
        "/api/profiles/me",
        headers=mentor_headers
    )

    assert retrieve_response.status_code == 200

    retrieved_profile = retrieve_response.get_json()["profile"]

    assert retrieved_profile is not None
    assert retrieved_profile["full_name"] == "MF02 Test Mentor"
    assert retrieved_profile["current_status"] == "working"
    assert retrieved_profile["expertise"] == (
        "Python, Data Engineering and Machine Learning"
    )
    assert retrieved_profile["university"] == "IIT Madras"
    assert retrieved_profile["country"] == "India"
    assert retrieved_profile["job_title"] == "Senior Data Engineer"
    assert retrieved_profile["status"] == "pending"
    assert retrieved_profile["available"] is True

    # --------------------------------------------------
    # Phase 6: Verify final database state
    # --------------------------------------------------

    from app.models import User, MentorProfile
    from app.extensions import db

    with app.app_context():
        user = db.session.get(
            User,
            register_data["user"]["id"]
        )

        assert user is not None
        assert user.profile_completed is True

        profile = MentorProfile.query.filter_by(
            user_id=user.id
        ).first()

        assert profile is not None
        assert profile.full_name == "MF02 Test Mentor"
        assert profile.current_status == "working"
        assert profile.expertise == (
            "Python, Data Engineering and Machine Learning"
        )
        assert profile.status == "pending"
        assert profile.available is True
