# Mentorship API Tests
# ----------------------------------------------------
from app.extensions import db
from datetime import datetime, timezone
from app.models import MentorProfile, Match, Feedback

# ------------------------------
# 1. POST /api/mentorship/toggle-availability
# ------------------------------

# 1.1 Mentor successfully sets availability to False
def test_toggle_availability_false(client, mentor_auth_token, mentor_profile, app):
    response = client.post(
        "/api/mentorship/toggle-availability",
        headers={"Authorization": f"Bearer {mentor_auth_token}"},
        json={"available": False}
    )

    assert response.status_code == 200
    assert response.json == {"available": False}

    with app.app_context():
        profile = db.session.get(MentorProfile, mentor_profile.id)
        assert profile.available is False



# 1.2 Mentor successfully sets availability to True
def test_toggle_availability_true(client, mentor_auth_token, mentor_profile, app):
    # Use the existing fixture application context
    profile = db.session.get(MentorProfile, mentor_profile.id)
    profile.available = False
    db.session.commit()

    response = client.post(
        "/api/mentorship/toggle-availability",
        headers={"Authorization": f"Bearer {mentor_auth_token}"},
        json={"available": True}
    )

    assert response.status_code == 200
    assert response.json == {"available": True}

    # Refresh the existing ORM object from the database
    db.session.expire(profile)
    db.session.refresh(profile)

    assert profile.available is True


# 1.3 Missing availability field defaults to False
def test_toggle_availability_missing_field(client, mentor_auth_token, mentor_profile, app):
    response = client.post(
        "/api/mentorship/toggle-availability",
        headers={"Authorization": f"Bearer {mentor_auth_token}"},
        json={}
    )

    assert response.status_code == 200
    assert response.json == {"available": False}

    with app.app_context():
        profile = db.session.get(MentorProfile, mentor_profile.id)
        assert profile.available is False


# 1.4 Missing mentor profile
def test_toggle_availability_without_profile(client, mentor_auth_token, mentor_user):
    # This test needs a mentor without a MentorProfile.
    # The mentor_profile fixture is deliberately not used here.
    response = client.post(
        "/api/mentorship/toggle-availability",
        headers={"Authorization": f"Bearer {mentor_auth_token}"},
        json={"available": False}
    )

    assert response.status_code == 400
    assert response.json == {"error": "Complete your mentor profile first"}


# 1.5 Student cannot toggle mentor availability
def test_toggle_availability_student_forbidden(client, auth_token, mentor_profile):
    response = client.post(
        "/api/mentorship/toggle-availability",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"available": False}
    )

    assert response.status_code == 403


# 1.6 Admin cannot toggle mentor availability
def test_toggle_availability_admin_forbidden(client, admin_auth_token, mentor_profile):
    response = client.post(
        "/api/mentorship/toggle-availability",
        headers={"Authorization": f"Bearer {admin_auth_token}"},
        json={"available": False}
    )

    assert response.status_code == 403


# 1.7 Unauthenticated request
def test_toggle_availability_unauthenticated(client, mentor_profile):
    response = client.post(
        "/api/mentorship/toggle-availability",
        json={"available": False}
    )

    assert response.status_code == 401


# 1.8 Mentor cannot toggle availability during an active mentorship
def test_toggle_availability_during_active_mentorship(
    client, mentor_auth_token, mentor_profile, chat_match, app
):
    with app.app_context():
        profile = db.session.get(MentorProfile, mentor_profile.id)
        profile.available = False
        db.session.commit()

    response = client.post(
        "/api/mentorship/toggle-availability",
        headers={"Authorization": f"Bearer {mentor_auth_token}"},
        json={"available": True}
    )

    assert response.status_code == 409
    assert response.json == {
        "error": "Availability cannot be changed during an active mentorship"
    }

    with app.app_context():
        profile = db.session.get(MentorProfile, mentor_profile.id)
        assert profile.available is False


# ------------------------------
# 2. POST /api/mentorship/end-request
# ------------------------------

# 2.1 Student successfully ends an active mentorship

def test_end_mentorship_by_student(
    client, auth_token, chat_match, mentor_profile, app
):
    assert mentor_profile.user_id == chat_match.mentor_id

    response = client.post(
        "/api/mentorship/end-request",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert response.json["message"] == "Mentorship ended"
    assert response.json["match_id"] == chat_match.id
    assert response.json["status"] == "ended"

    with app.app_context():
        match = db.session.get(Match, chat_match.id)

        assert match.status == "ended"
        assert match.student_end_requested is True
        assert match.mentor_end_requested is False
        assert match.ended_at is not None

        profile = MentorProfile.query.filter_by(
            user_id=chat_match.mentor_id
        ).first()

        assert profile is not None
        assert profile.available is True


# 2.2 Mentor successfully ends an active mentorship


def test_end_mentorship_by_mentor(
    client, mentor_auth_token, chat_match, mentor_profile, app
):
    assert mentor_profile.user_id == chat_match.mentor_id

    response = client.post(
        "/api/mentorship/end-request",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200
    assert response.json["message"] == "Mentorship ended"
    assert response.json["match_id"] == chat_match.id
    assert response.json["status"] == "ended"

    with app.app_context():
        match = db.session.get(Match, chat_match.id)

        assert match.status == "ended"
        assert match.student_end_requested is False
        assert match.mentor_end_requested is True
        assert match.ended_at is not None

        profile = MentorProfile.query.filter_by(
            user_id=chat_match.mentor_id
        ).first()

        assert profile is not None
        assert profile.available is True


# 2.3 Student ends a mentorship already marked pending_end
def test_end_pending_mentorship_by_student(client, auth_token, chat_match, app):
    with app.app_context():
        match = db.session.get(Match, chat_match.id)
        match.status = "pending_end"
        db.session.commit()

    response = client.post(
        "/api/mentorship/end-request",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert response.json["status"] == "ended"

    with app.app_context():
        match = db.session.get(Match, chat_match.id)
        assert match.status == "ended"
        assert match.student_end_requested is True
        assert match.ended_at is not None


# 2.4 Mentor ends a mentorship already marked pending_end
def test_end_pending_mentorship_by_mentor(client, mentor_auth_token, chat_match, app):
    with app.app_context():
        match = db.session.get(Match, chat_match.id)
        match.status = "pending_end"
        db.session.commit()

    response = client.post(
        "/api/mentorship/end-request",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200
    assert response.json["status"] == "ended"

    with app.app_context():
        match = db.session.get(Match, chat_match.id)
        assert match.status == "ended"
        assert match.mentor_end_requested is True
        assert match.ended_at is not None


# 2.5 Student without a mentorship
def test_end_mentorship_without_match(client, outsider_auth_token):
    response = client.post(
        "/api/mentorship/end-request",
        headers={"Authorization": f"Bearer {outsider_auth_token}"}
    )

    assert response.status_code == 404
    assert response.json == {"error": "No active mentorship found"}


# 2.6 Cannot end a mentorship that has already ended
def test_end_already_ended_mentorship(client, auth_token, chat_match, app):
    with app.app_context():
        match = db.session.get(Match, chat_match.id)
        match.status = "ended"
        db.session.commit()

    response = client.post(
        "/api/mentorship/end-request",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 404
    assert response.json == {"error": "No active mentorship found"}


# 2.7 Admin cannot end a mentorship
def test_end_mentorship_admin_forbidden(client, admin_auth_token):
    response = client.post(
        "/api/mentorship/end-request",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 403


# 2.8 Unauthenticated request
def test_end_mentorship_unauthenticated(client):
    response = client.post("/api/mentorship/end-request")

    assert response.status_code == 401


# ------------------------------
# 3. POST /api/mentorship/feedback
# ------------------------------


# 3.1 Student successfully submits feedback
def test_submit_feedback_by_student(client, auth_token, chat_match, app):
    # Update the match using the existing fixture application context
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    db.session.commit()

    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "match_id": chat_match.id,
            "rating": 5,
            "comments": "Excellent mentorship experience"
        }
    )

    assert response.status_code == 201
    assert response.json == {"message": "Feedback submitted"}

    with app.app_context():
        feedback = Feedback.query.filter_by(
            match_id=chat_match.id,
            user_id=chat_match.student_id
        ).first()

        assert feedback is not None
        assert feedback.rating == 5
        assert feedback.comments == "Excellent mentorship experience"

        db.session.delete(feedback)
        db.session.commit()



# 3.2 Mentor successfully submits feedback
def test_submit_feedback_by_mentor(client, mentor_auth_token, chat_match, app):
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    db.session.commit()

    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {mentor_auth_token}"},
        json={
            "match_id": chat_match.id,
            "rating": 4,
            "comments": "Good student engagement"
        }
    )

    assert response.status_code == 201
    assert response.json == {"message": "Feedback submitted"}

    with app.app_context():
        feedback = Feedback.query.filter_by(
            match_id=chat_match.id,
            user_id=chat_match.mentor_id
        ).first()

        assert feedback is not None
        assert feedback.rating == 4
        assert feedback.comments == "Good student engagement"

        db.session.delete(feedback)
        db.session.commit()


# 3.3 Feedback without comments
def test_submit_feedback_without_comments(client, auth_token, chat_match, app):
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    db.session.commit()

    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "match_id": chat_match.id,
            "rating": 3
        }
    )

    assert response.status_code == 201

    with app.app_context():
        feedback = Feedback.query.filter_by(
            match_id=chat_match.id,
            user_id=chat_match.student_id
        ).first()

        assert feedback is not None
        assert feedback.rating == 3
        assert feedback.comments is None

        db.session.delete(feedback)
        db.session.commit()


# 3.4 Invalid match ID
def test_submit_feedback_invalid_match(client, auth_token):
    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"match_id": 99999, "rating": 5}
    )

    assert response.status_code == 404
    assert response.json == {"error": "Invalid mentorship"}


# 3.5 Missing match ID
def test_submit_feedback_missing_match_id(client, auth_token):
    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"rating": 5}
    )

    assert response.status_code == 404
    assert response.json == {"error": "Invalid mentorship"}


# 3.6 Outsider cannot submit feedback for another mentorship
def test_submit_feedback_by_non_participant(
    client, outsider_auth_token, chat_match
):
    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {outsider_auth_token}"},
        json={"match_id": chat_match.id, "rating": 5}
    )

    assert response.status_code == 404
    assert response.json == {"error": "Invalid mentorship"}


# 3.7 Feedback cannot be submitted before mentorship ends
def test_submit_feedback_before_mentorship_ends(
    client, auth_token, chat_match
):
    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"match_id": chat_match.id, "rating": 5}
    )

    assert response.status_code == 400
    assert response.json == {
        "error": "Feedback can only be submitted after mentorship ends"
    }


# 3.8 Rating below minimum
def test_submit_feedback_rating_below_minimum(
    client, auth_token, chat_match, app
):
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    db.session.commit()

    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"match_id": chat_match.id, "rating": 0}
    )

    assert response.status_code == 400
    assert response.json == {"error": "Rating must be between 1 and 5"}


# 3.9 Rating above maximum
def test_submit_feedback_rating_above_maximum(
    client, auth_token, chat_match, app
):
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    db.session.commit()

    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"match_id": chat_match.id, "rating": 6}
    )

    assert response.status_code == 400
    assert response.json == {"error": "Rating must be between 1 and 5"}


# 3.10 Missing rating
def test_submit_feedback_missing_rating(
    client, auth_token, chat_match, app
):
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    db.session.commit()

    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"match_id": chat_match.id}
    )

    assert response.status_code == 400
    assert response.json == {"error": "Rating must be between 1 and 5"}


# 3.11 Non-integer rating
def test_submit_feedback_non_integer_rating(
    client, auth_token, chat_match, app
):
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    db.session.commit()

    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"match_id": chat_match.id, "rating": "5"}
    )

    assert response.status_code == 400
    assert response.json == {"error": "Rating must be between 1 and 5"}


# 3.12 Duplicate feedback submission
def test_submit_duplicate_feedback(
    client, auth_token, chat_match, test_feedback, app
):
    with app.app_context():
        match = db.session.get(Match, chat_match.id)
        match.status = "ended"
        db.session.commit()

    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={"match_id": chat_match.id, "rating": 4}
    )

    assert response.status_code == 409
    assert response.json == {"error": "Feedback already submitted"}


# 3.13 Admin cannot submit feedback
def test_submit_feedback_admin_forbidden(
    client, admin_auth_token, chat_match
):
    response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {admin_auth_token}"},
        json={"match_id": chat_match.id, "rating": 5}
    )

    assert response.status_code == 403


# 3.14 Unauthenticated feedback submission
def test_submit_feedback_unauthenticated(client, chat_match):
    response = client.post(
        "/api/mentorship/feedback",
        json={"match_id": chat_match.id, "rating": 5}
    )

    assert response.status_code == 401


# 3.15 Both participants can independently submit feedback
def test_both_participants_submit_feedback(
    client, auth_token, mentor_auth_token, chat_match, app
):
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    db.session.commit()

    student_response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "match_id": chat_match.id,
            "rating": 5,
            "comments": "Excellent mentorship"
        }
    )

    assert student_response.status_code == 201

    # Student cannot submit feedback twice
    duplicate_response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {auth_token}"},
        json={
            "match_id": chat_match.id,
            "rating": 4,
            "comments": "Second submission"
        }
    )

    assert duplicate_response.status_code == 409

    # Mentor can independently submit feedback
    mentor_response = client.post(
        "/api/mentorship/feedback",
        headers={"Authorization": f"Bearer {mentor_auth_token}"},
        json={
            "match_id": chat_match.id,
            "rating": 4,
            "comments": "Good student engagement"
        }
    )

    assert mentor_response.status_code == 201

    feedback_records = Feedback.query.filter_by(
        match_id=chat_match.id
    ).all()

    assert len(feedback_records) == 2
    assert {feedback.user_id for feedback in feedback_records} == {
        chat_match.student_id,
        chat_match.mentor_id
    }

    for feedback in feedback_records:
        db.session.delete(feedback)

    db.session.commit()



# ------------------------------
# 4. GET /api/mentorship/ended
# ------------------------------


# 4.1 Student retrieves ended mentorships
def test_get_ended_mentorships_student(client, auth_token, chat_match, app):
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    match.student_end_requested = True
    match.ended_at = datetime.now(timezone.utc)
    db.session.commit()

    response = client.get(
        "/api/mentorship/ended",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert len(response.json["matches"]) == 1

    ended_match = response.json["matches"][0]
    assert ended_match["id"] == chat_match.id
    assert ended_match["ended_by"] == "student"
    assert ended_match["feedback_submitted"] is False
    assert ended_match["ended_at"] is not None



# 4.2 Mentor retrieves ended mentorships
def test_get_ended_mentorships_mentor(
    client, mentor_auth_token, chat_match, app
):
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    match.mentor_end_requested = True
    match.ended_at = datetime.now(timezone.utc)
    db.session.commit()

    response = client.get(
        "/api/mentorship/ended",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200
    assert len(response.json["matches"]) == 1

    ended_match = response.json["matches"][0]
    assert ended_match["id"] == chat_match.id
    assert ended_match["ended_by"] == "mentor"
    assert ended_match["feedback_submitted"] is False
    assert ended_match["ended_at"] is not None


# 4.3 Student with no ended mentorships
def test_get_ended_mentorships_student_empty(client, auth_token):
    response = client.get(
        "/api/mentorship/ended",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert response.json == {"matches": []}


# 4.4 Mentor with no ended mentorships
def test_get_ended_mentorships_mentor_empty(client, mentor_auth_token):
    response = client.get(
        "/api/mentorship/ended",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200
    assert response.json == {"matches": []}


# 4.5 Student retrieves ended mentorship with feedback submitted
def test_get_ended_mentorship_with_feedback(
    client, auth_token, chat_match, app
):
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    match.student_end_requested = True
    db.session.commit()

    feedback = Feedback(
        match_id=chat_match.id,
        user_id=chat_match.student_id,
        rating=5,
        comments="Excellent mentorship"
    )
    db.session.add(feedback)
    db.session.commit()

    response = client.get(
        "/api/mentorship/ended",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert len(response.json["matches"]) == 1
    assert response.json["matches"][0]["feedback_submitted"] is True

    db.session.delete(feedback)
    db.session.commit()


# 4.6 Student sees feedback status as false when only mentor submitted
def test_get_ended_mentorship_feedback_from_other_participant(
    client, auth_token, chat_match, app
):
    match = db.session.get(Match, chat_match.id)
    match.status = "ended"
    match.mentor_end_requested = True
    db.session.commit()

    feedback = Feedback(
        match_id=chat_match.id,
        user_id=chat_match.mentor_id,
        rating=4,
        comments="Good experience"
    )
    db.session.add(feedback)
    db.session.commit()

    response = client.get(
        "/api/mentorship/ended",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert len(response.json["matches"]) == 1
    assert response.json["matches"][0]["feedback_submitted"] is False
    assert response.json["matches"][0]["ended_by"] == "mentor"

    db.session.delete(feedback)
    db.session.commit()


# 4.7 Unauthenticated request
def test_get_ended_mentorships_unauthenticated(client):
    response = client.get("/api/mentorship/ended")

    assert response.status_code == 401


