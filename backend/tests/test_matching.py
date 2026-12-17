# --------------------------------------------------
# Matching API tests

from app.models import Match, MentorProfile
# ------------------------------------------------------
# 1. GET /api/matching/recommendations/<student_user_id>


def test_recommendations_successfully(client, admin_auth_token, student_profile, mentor_profile):
    response = client.get(
        f"/api/matching/recommendations/{student_profile.user_id}",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert "top_recommendations" in data
    assert "other_available_mentors" in data

    recommendations = data["top_recommendations"]

    assert len(recommendations) == 1
    assert data["other_available_mentors"] == []

    mentor = recommendations[0]

    assert mentor["mentor_user_id"] == mentor_profile.user_id

    # Verify the complete score:
    # Field expertise: 35
    # Similar job role: 25
    # Same country: 20
    # Similar degree: 15
    # Working mentor + job goal: 5
    assert mentor["score"] == 100

    assert mentor["reasons"] == [
        "Field expertise matches student interest",
        "Mentor works in a similar role",
        "Same target/current country",
        "Similar academic background"
    ]

    # Verify serialized mentor details
    assert mentor["mentor"]["user_id"] == mentor_profile.user_id
    assert mentor["mentor"]["full_name"] == "Test Mentor"
    assert mentor["mentor"]["current_status"] == "working"
    assert mentor["mentor"]["university"] == "Test University"
    assert mentor["mentor"]["country"] == "India"
    assert mentor["mentor"]["degree"] == "MSc Data Science"
    assert mentor["mentor"]["job_title"] == "Senior Data Engineer"
    assert mentor["mentor"]["company"] == "Test Company"
    assert mentor["mentor"]["expertise"] == "Data Science, Data Engineering"
    assert mentor["mentor"]["bio"] == "Experienced data engineering mentor"


# 2. Student profile does not exist
def test_recommendations_student_profile_not_found(client, admin_auth_token, test_user):
    response = client.get(
        f"/api/matching/recommendations/{test_user.id}",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Student must be approved before matching"


# 3. Student profile is not approved
def test_recommendations_student_not_approved(client, admin_auth_token, student_profile):
    student_profile.status = "pending"

    response = client.get(
        f"/api/matching/recommendations/{student_profile.user_id}",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Student must be approved before matching"


# 4. Student has an existing match, even if ended
def test_recommendations_student_already_matched(client, app, admin_auth_token, student_profile, mentor_user):
    from app.extensions import db
    from app.models import Match

    with app.app_context():
        match = Match(
            student_id=student_profile.user_id,
            mentor_id=mentor_user.id,
            status="ended"
        )
        db.session.add(match)
        db.session.commit()

        response = client.get(
            f"/api/matching/recommendations/{student_profile.user_id}",
            headers={"Authorization": f"Bearer {admin_auth_token}"}
        )

        assert response.status_code == 409
        assert response.get_json()["error"] == "Student has already been matched previously"

        db.session.delete(match)
        db.session.commit()


# 5. No approved and available mentors
def test_recommendations_no_available_mentors(client, admin_auth_token, student_profile, mentor_profile):
    mentor_profile.available = False

    response = client.get(
        f"/api/matching/recommendations/{student_profile.user_id}",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["top_recommendations"] == []
    assert data["other_available_mentors"] == []


# 6. Unapproved mentors are excluded
def test_recommendations_excludes_unapproved_mentors(client, admin_auth_token, student_profile, mentor_profile):
    mentor_profile.status = "pending"

    response = client.get(
        f"/api/matching/recommendations/{student_profile.user_id}",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["top_recommendations"] == []
    assert data["other_available_mentors"] == []


# 7. Mentors with an active match are excluded
def test_recommendations_excludes_mentor_with_active_match(
    client, app, admin_auth_token, student_profile, mentor_profile, outsider_user
):
    from app.extensions import db
    from app.models import Match

    with app.app_context():
        match = Match(
            student_id=outsider_user.id,
            mentor_id=mentor_profile.user_id,
            status="active"
        )
        db.session.add(match)
        db.session.commit()

        response = client.get(
            f"/api/matching/recommendations/{student_profile.user_id}",
            headers={"Authorization": f"Bearer {admin_auth_token}"}
        )

        assert response.status_code == 200
        assert response.get_json()["top_recommendations"] == []
        assert response.get_json()["other_available_mentors"] == []

        db.session.delete(match)
        db.session.commit()


# 8. Mentors with a pending_end match are excluded
def test_recommendations_excludes_mentor_with_pending_end_match(
    client, app, admin_auth_token, student_profile, mentor_profile, outsider_user
):
    from app.extensions import db
    from app.models import Match

    with app.app_context():
        match = Match(
            student_id=outsider_user.id,
            mentor_id=mentor_profile.user_id,
            status="pending_end"
        )
        db.session.add(match)
        db.session.commit()

        response = client.get(
            f"/api/matching/recommendations/{student_profile.user_id}",
            headers={"Authorization": f"Bearer {admin_auth_token}"}
        )

        assert response.status_code == 200
        assert response.get_json()["top_recommendations"] == []
        assert response.get_json()["other_available_mentors"] == []

        db.session.delete(match)
        db.session.commit()


# 9. Only administrators can access recommendations
def test_recommendations_forbidden_for_student(client, auth_token, student_profile):
    response = client.get(
        f"/api/matching/recommendations/{student_profile.user_id}",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 403


# 10. Unauthenticated recommendation request is rejected
def test_recommendations_requires_authentication(client, student_profile):
    response = client.get(
        f"/api/matching/recommendations/{student_profile.user_id}"
    )

    assert response.status_code == 401


# ==========================================
# 2. POST /api/matching/assign
# ==========================================


# 11. Successful mentor assignment
def test_assign_mentor_successfully(client, app, admin_auth_token, student_profile, mentor_profile):
    from app.extensions import db
    from app.models import Match, MentorProfile

    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": student_profile.user_id,
            "mentor_id": mentor_profile.user_id
        },
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["message"] == "Mentor assigned"
    assert "match_id" in data

    with app.app_context():
        match = db.session.get(Match, data["match_id"])

        assert match is not None
        assert match.student_id == student_profile.user_id
        assert match.mentor_id == mentor_profile.user_id
        assert match.status == "active"

        mentor = db.session.get(MentorProfile, mentor_profile.id)
        assert mentor.available is False


# 12. Invalid student ID
def test_assign_invalid_student(client, admin_auth_token, mentor_profile):
    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": 999999,
            "mentor_id": mentor_profile.user_id
        },
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Invalid student or mentor"


# 13. Invalid mentor ID
def test_assign_invalid_mentor(client, admin_auth_token, student_profile):
    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": student_profile.user_id,
            "mentor_id": 999999
        },
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Invalid student or mentor"


# 14. Student ID belongs to a non-student user
def test_assign_user_with_wrong_student_role(client, admin_auth_token, mentor_user, mentor_profile):
    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": mentor_user.id,
            "mentor_id": mentor_profile.user_id
        },
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Invalid student or mentor"


# 15. Mentor ID belongs to a non-mentor user
def test_assign_user_with_wrong_mentor_role(client, admin_auth_token, student_profile, test_user):
    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": student_profile.user_id,
            "mentor_id": test_user.id
        },
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Invalid student or mentor"


# 16. Student profile does not exist
def test_assign_student_profile_missing(client, admin_auth_token, test_user, mentor_profile):
    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": test_user.id,
            "mentor_id": mentor_profile.user_id
        },
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Student is not approved"





# 17. Student profile is not approved
def test_assign_student_not_approved(
    client, app, admin_auth_token, student_profile, mentor_profile
):
    from app.extensions import db
    from app.models import StudentProfile

    with app.app_context():
        profile = db.session.get(StudentProfile, student_profile.id)
        profile.status = "pending"
        db.session.commit()

        # Verify that the change was actually persisted.
        db.session.refresh(profile)
        assert profile.status == "pending"

    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": student_profile.user_id,
            "mentor_id": mentor_profile.user_id
        },
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Student is not approved"



# 18. Mentor profile does not exist
def test_assign_mentor_profile_missing(client, admin_auth_token, student_profile, mentor_user):
    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": student_profile.user_id,
            "mentor_id": mentor_user.id
        },
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Mentor is not approved"


# 19. Mentor profile is not approved
def test_assign_mentor_not_approved(client, admin_auth_token, student_profile, mentor_profile):
    mentor_profile.status = "pending"

    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": student_profile.user_id,
            "mentor_id": mentor_profile.user_id
        },
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Mentor is not approved"


# 20. Mentor is unavailable
def test_assign_unavailable_mentor(client, admin_auth_token, student_profile, mentor_profile):
    mentor_profile.available = False

    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": student_profile.user_id,
            "mentor_id": mentor_profile.user_id
        },
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Mentor is currently unavailable"


# 21. Mentor already has an active match
def test_assign_mentor_already_matched(
    client, app, admin_auth_token, student_profile, mentor_profile, outsider_user
):
    from app.extensions import db
    from app.models import Match

    with app.app_context():
        existing_match = Match(
            student_id=outsider_user.id,
            mentor_id=mentor_profile.user_id,
            status="active"
        )
        db.session.add(existing_match)
        db.session.commit()

        response = client.post(
            "/api/matching/assign",
            json={
                "student_id": student_profile.user_id,
                "mentor_id": mentor_profile.user_id
            },
            headers={"Authorization": f"Bearer {admin_auth_token}"}
        )

        assert response.status_code == 409
        assert response.get_json()["error"] == "Mentor already has an active mentee"

        db.session.delete(existing_match)
        db.session.commit()


# 22. Student already has an active match
def test_assign_student_already_matched(
    client, app, admin_auth_token, student_profile, mentor_profile, outsider_user
):
    from app.extensions import db
    from app.models import Match

    with app.app_context():
        existing_match = Match(
            student_id=student_profile.user_id,
            mentor_id=outsider_user.id,
            status="active"
        )
        db.session.add(existing_match)
        db.session.commit()

        response = client.post(
            "/api/matching/assign",
            json={
                "student_id": student_profile.user_id,
                "mentor_id": mentor_profile.user_id
            },
            headers={"Authorization": f"Bearer {admin_auth_token}"}
        )

        assert response.status_code == 409
        assert response.get_json()["error"] == "Student already has an active mentor"

        db.session.delete(existing_match)
        db.session.commit()


# 23. Only administrators can assign mentors
def test_assign_forbidden_for_student(client, auth_token, student_profile, mentor_profile):
    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": student_profile.user_id,
            "mentor_id": mentor_profile.user_id
        },
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 403


# 24. Unauthenticated assignment request is rejected
def test_assign_requires_authentication(client, student_profile, mentor_profile):
    response = client.post(
        "/api/matching/assign",
        json={
            "student_id": student_profile.user_id,
            "mentor_id": mentor_profile.user_id
        }
    )

    assert response.status_code == 401



# ==========================================
# 3. GET /api/matching/my-match
# ==========================================

# 25. Student has no match
def test_my_match_student_without_match(client, auth_token):
    response = client.get(
        "/api/matching/my-match",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json() == {"match": None}


# 26. Mentor has no match
def test_my_match_mentor_without_match(client, mentor_auth_token):
    response = client.get(
        "/api/matching/my-match",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json() == {"match": None}


# 27. Student retrieves their active match
def test_my_match_student_successfully(
    client, auth_token, chat_match, student_profile, mentor_profile, mentor_user
):
    response = client.get(
        "/api/matching/my-match",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()
    match = data["match"]

    assert match["id"] == chat_match.id
    assert match["status"] == "active"
    assert match["student_end_requested"] is False
    assert match["mentor_end_requested"] is False
    assert match["feedback_submitted"] is False

    assert match["other_user"]["id"] == mentor_profile.user_id
    assert match["other_user"]["email"] == mentor_user.email
    assert match["other_user"]["full_name"] == "Test Mentor"


# 28. Mentor retrieves their active match
def test_my_match_mentor_successfully(
    client, mentor_auth_token, chat_match, student_profile, mentor_profile,test_user
):
    response = client.get(
        "/api/matching/my-match",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()
    match = data["match"]

    assert match["id"] == chat_match.id
    assert match["status"] == "active"
    assert match["feedback_submitted"] is False

    assert match["other_user"]["id"] == student_profile.user_id
    assert match["other_user"]["email"] == test_user.email
    assert match["other_user"]["full_name"] == "Test Student"


# 29. Pending-end match is returned
def test_my_match_returns_pending_end_match(client, auth_token, chat_match):
    chat_match.status = "pending_end"
    chat_match.student_end_requested = True

    response = client.get(
        "/api/matching/my-match",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    match = response.get_json()["match"]

    assert match["id"] == chat_match.id
    assert match["status"] == "pending_end"
    assert match["student_end_requested"] is True
    assert match["mentor_end_requested"] is False


# 30. Ended match is returned
def test_my_match_returns_ended_match(client, auth_token, chat_match):
    chat_match.status = "ended"

    response = client.get(
        "/api/matching/my-match",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    match = response.get_json()["match"]

    assert match["id"] == chat_match.id
    assert match["status"] == "ended"


# 31. Email is used when the other user's profile is missing
def test_my_match_uses_email_when_other_profile_missing(
    client, auth_token, chat_match, mentor_user
):
    response = client.get(
        "/api/matching/my-match",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    other_user = response.get_json()["match"]["other_user"]

    assert other_user["id"] == mentor_user.id
    assert other_user["email"] == mentor_user.email
    assert other_user["full_name"] == mentor_user.email


# 32. Feedback is reported as submitted for the logged-in user
def test_my_match_feedback_submitted(
    client, app, auth_token, chat_match
):
    from app.extensions import db
    from app.models import Feedback

    with app.app_context():
        feedback = Feedback(
            match_id=chat_match.id,
            user_id=chat_match.student_id,
            rating=5,
            comments="Very helpful mentoring experience"
        )

        db.session.add(feedback)
        db.session.commit()

        response = client.get(
            "/api/matching/my-match",
            headers={"Authorization": f"Bearer {auth_token}"}
        )

        assert response.status_code == 200
        assert response.get_json()["match"]["feedback_submitted"] is True

        # Feedback has no cascade delete relationship on Match.
        db.session.delete(feedback)
        db.session.commit()


# 33. Only students and mentors can access my-match
def test_my_match_forbidden_for_admin(client, admin_auth_token):
    response = client.get(
        "/api/matching/my-match",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 403


# 34. Unauthenticated my-match request is rejected
def test_my_match_requires_authentication(client):
    response = client.get("/api/matching/my-match")

    assert response.status_code == 401
