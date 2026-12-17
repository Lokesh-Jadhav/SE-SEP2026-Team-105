from datetime import datetime, timedelta, timezone
from app.extensions import db
from app.models import Availability, Match, Meeting
from app.utils import create_token


# 1. POST /api/scheduling/availability
# -----------------------------------------------

# 1. Mentor successfully adds an availability slot
def test_add_availability_successfully(client, mentor_auth_token, app):
    
    

    response = client.post(
        "/api/scheduling/availability",
        json={
            "start_time": "2026-12-12T10:00:00",
            "end_time": "2026-12-12T11:00:00"
        },
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 201
    assert response.get_json()["message"] == "Availability added"

    with app.app_context():
        slot = Availability.query.filter_by(
            start_time=datetime(2026, 12, 12, 10, 0)
        ).first()

        assert slot is not None
        assert slot.end_time == datetime(2026, 12, 12, 11, 0)
        assert slot.is_booked is False

        db.session.delete(slot)
        db.session.commit()


# 2. Missing start_time
def test_add_availability_missing_start_time(client, mentor_auth_token):
    response = client.post(
        "/api/scheduling/availability",
        json={"end_time": "2026-12-12T11:00:00"},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Valid start_time and end_time are required"


# 3. Invalid datetime format
def test_add_availability_invalid_datetime(client, mentor_auth_token):
    response = client.post(
        "/api/scheduling/availability",
        json={
            "start_time": "not-a-date",
            "end_time": "2026-12-12T11:00:00"
        },
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Valid start_time and end_time are required"


# 4. End time is before start time
def test_add_availability_end_before_start(client, mentor_auth_token):
    response = client.post(
        "/api/scheduling/availability",
        json={
            "start_time": "2026-12-12T11:00:00",
            "end_time": "2026-12-12T10:00:00"
        },
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "End time must be after start time"


# 5. End time equals start time
def test_add_availability_equal_start_and_end(client, mentor_auth_token):
    response = client.post(
        "/api/scheduling/availability",
        json={
            "start_time": "2026-12-12T10:00:00",
            "end_time": "2026-12-12T10:00:00"
        },
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "End time must be after start time"


# 6. Mentor can add availability using a UTC timestamp
def test_add_availability_utc_timestamp(client, app, mentor_auth_token, mentor_user):
    
    

    response = client.post(
        "/api/scheduling/availability",
        json={
            "start_time": "2026-12-12T10:00:00Z",
            "end_time": "2026-12-12T11:00:00Z"
        },
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 201

    with app.app_context():
        slot = Availability.query.filter_by(mentor_id=mentor_user.id).first()

        assert slot is not None

        db.session.delete(slot)
        db.session.commit()


# 7. Only mentors can add availability
def test_add_availability_forbidden_for_student(client, auth_token):
    response = client.post(
        "/api/scheduling/availability",
        json={
            "start_time": "2026-12-12T10:00:00",
            "end_time": "2026-12-12T11:00:00"
        },
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 403


# 8. Unauthenticated availability creation is rejected
def test_add_availability_requires_authentication(client):
    response = client.post(
        "/api/scheduling/availability",
        json={
            "start_time": "2026-12-12T10:00:00",
            "end_time": "2026-12-12T11:00:00"
        }
    )

    assert response.status_code == 401



# 9. Overlapping availability slot is rejected
def test_add_availability_overlapping_slot(
    client, app, mentor_auth_token, availability_slot
):
    existing_start = availability_slot.start_time
    existing_end = availability_slot.end_time
    midpoint = existing_start + (existing_end - existing_start) / 2

    response = client.post(
        "/api/scheduling/availability",
        json={
            "start_time": midpoint.isoformat(),
            "end_time": (existing_end + timedelta(minutes=30)).isoformat()
        },
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == (
        "Availability overlaps with an existing slot"
    )

    with app.app_context():
        slots = Availability.query.filter_by(
            mentor_id=availability_slot.mentor_id
        ).all()

        assert len(slots) == 1


# 10. New availability slot cannot contain an existing slot
def test_add_availability_containing_existing_slot(
    client, mentor_auth_token, availability_slot
):
    response = client.post(
        "/api/scheduling/availability",
        json={
            "start_time": (
                availability_slot.start_time - timedelta(hours=1)
            ).isoformat(),
            "end_time": (
                availability_slot.end_time + timedelta(hours=1)
            ).isoformat()
        },
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == (
        "Availability overlaps with an existing slot"
    )


# 11. Consecutive availability slots are allowed
def test_add_availability_adjacent_to_existing_slot(
    client, app, mentor_auth_token, availability_slot
):
    response = client.post(
        "/api/scheduling/availability",
        json={
            "start_time": availability_slot.end_time.isoformat(),
            "end_time": (
                availability_slot.end_time + timedelta(hours=1)
            ).isoformat()
        },
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 201
    assert response.get_json()["message"] == "Availability added"

    with app.app_context():
        slots = Availability.query.filter_by(
            mentor_id=availability_slot.mentor_id
        ).all()

        assert len(slots) == 2

        new_slot = Availability.query.filter_by(
            start_time=availability_slot.end_time
        ).first()

        assert new_slot is not None
        assert new_slot.end_time == (
            availability_slot.end_time + timedelta(hours=1)
        )


# ==========================================
# 2. GET /api/scheduling/availability/mentor/<mentor_id>
# ==========================================

# 12. Retrieve mentor availability successfully
def test_get_mentor_availability_successfully(
    client, auth_token, mentor_user, availability_slot
):
    response = client.get(
        f"/api/scheduling/availability/mentor/{mentor_user.id}",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert len(data["availability"]) == 1

    slot = data["availability"][0]

    assert slot["id"] == availability_slot.id
    assert slot["start_time"] == availability_slot.start_time.isoformat()
    assert slot["end_time"] == availability_slot.end_time.isoformat()
    assert slot["is_booked"] is False



# 13. Availability is returned in chronological order
def test_get_mentor_availability_chronological_order(
    client, app, auth_token, mentor_user, availability_slot
):
    
    
    

    with app.app_context():
        base_time = availability_slot.start_time

        later_slot = Availability(
            mentor_id=mentor_user.id,
            start_time=base_time + timedelta(days=5),
            end_time=base_time + timedelta(days=5, hours=1)
        )

        earlier_slot = Availability(
            mentor_id=mentor_user.id,
            start_time=base_time - timedelta(days=5),
            end_time=base_time - timedelta(days=5) + timedelta(hours=1)
        )

        db.session.add_all([later_slot, earlier_slot])
        db.session.commit()

        later_id = later_slot.id
        earlier_id = earlier_slot.id

        response = client.get(
            f"/api/scheduling/availability/mentor/{mentor_user.id}",
            headers={"Authorization": f"Bearer {auth_token}"}
        )

        assert response.status_code == 200

        slots = response.get_json()["availability"]

        assert [slot["id"] for slot in slots] == [
            earlier_id,
            availability_slot.id,
            later_id
        ]

        db.session.delete(later_slot)
        db.session.delete(earlier_slot)
        db.session.commit()



# 14. No availability slots exist for the mentor
def test_get_mentor_availability_empty(client, auth_token, mentor_user):
    response = client.get(
        f"/api/scheduling/availability/mentor/{mentor_user.id}",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json()["availability"] == []


# 15. Booked status is included in availability response
def test_get_mentor_availability_includes_booked_status(
    client, app, auth_token, mentor_user, availability_slot
):
    
    

    with app.app_context():
        slot = db.session.get(Availability, availability_slot.id)
        slot.is_booked = True
        db.session.commit()

        response = client.get(
            f"/api/scheduling/availability/mentor/{mentor_user.id}",
            headers={"Authorization": f"Bearer {auth_token}"}
        )

        assert response.status_code == 200
        assert response.get_json()["availability"][0]["is_booked"] is True


# 16. Mentor can retrieve their own availability
def test_mentor_gets_own_availability(
    client, mentor_auth_token, mentor_user, availability_slot
):
    response = client.get(
        f"/api/scheduling/availability/mentor/{mentor_user.id}",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200
    assert len(response.get_json()["availability"]) == 1


# 17. Admin can retrieve mentor availability
def test_admin_gets_mentor_availability(
    client, admin_auth_token, mentor_user, availability_slot
):
    response = client.get(
        f"/api/scheduling/availability/mentor/{mentor_user.id}",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 200
    assert len(response.get_json()["availability"]) == 1


# 18. Unauthenticated availability retrieval is rejected
def test_get_mentor_availability_requires_authentication(client, mentor_user):
    response = client.get(
        f"/api/scheduling/availability/mentor/{mentor_user.id}"
    )

    assert response.status_code == 401


# ==========================================
# 3. POST /api/scheduling/request
# ==========================================

# 19. Student successfully requests a meeting
def test_request_meeting_successfully(
    client, app, auth_token, chat_match, availability_slot
):
    
    

    response = client.post(
        "/api/scheduling/request",
        json={"availability_id": availability_slot.id},
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["message"] == "Meeting requested"
    assert "meeting_id" in data

    with app.app_context():
        meeting = db.session.get(Meeting, data["meeting_id"])

        assert meeting is not None
        assert meeting.match_id == chat_match.id
        assert meeting.availability_id == availability_slot.id
        assert meeting.student_id == chat_match.student_id
        assert meeting.mentor_id == chat_match.mentor_id
        assert meeting.status == "pending"

        db.session.delete(meeting)
        db.session.commit()


# 20. Expired availability cannot be requested
def test_request_meeting_with_expired_slot(
    client, app, auth_token, chat_match, availability_slot
):
    
    
    

    with app.app_context():
        slot = db.session.get(Availability, availability_slot.id)
        slot.start_time = (
            datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=1)
        )
        slot.end_time = slot.start_time + timedelta(hours=1)
        db.session.commit()

        response = client.post(
            "/api/scheduling/request",
            json={"availability_id": availability_slot.id},
            headers={"Authorization": f"Bearer {auth_token}"}
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "Selected time is unavailable"


# 21. Future availability can still be requested
def test_request_meeting_with_future_slot(
    client, app, auth_token, chat_match, availability_slot
):

    with app.app_context():
        slot = db.session.get(Availability, availability_slot.id)
        slot.start_time = (
            datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=1)
        )
        slot.end_time = slot.start_time + timedelta(hours=1)
        db.session.commit()

        response = client.post(
            "/api/scheduling/request",
            json={"availability_id": availability_slot.id},
            headers={"Authorization": f"Bearer {auth_token}"}
        )

        assert response.status_code == 201

        meeting = db.session.get(Meeting, response.get_json()["meeting_id"])
        assert meeting is not None
        assert meeting.status == "pending"

        db.session.delete(meeting)
        db.session.commit()



# 22. Student without an active mentor cannot request a meeting
def test_request_meeting_without_active_match(
    client, auth_token, availability_slot
):
    response = client.post(
        "/api/scheduling/request",
        json={"availability_id": availability_slot.id},
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "You do not have an active mentor"


# 23. Missing availability ID
def test_request_meeting_without_availability_id(
    client, auth_token, chat_match
):
    response = client.post(
        "/api/scheduling/request",
        json={},
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Selected time is unavailable"


# 24. Nonexistent availability ID
def test_request_meeting_with_invalid_availability_id(
    client, auth_token, chat_match
):
    response = client.post(
        "/api/scheduling/request",
        json={"availability_id": 999999},
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Selected time is unavailable"


# 25. Availability belonging to another mentor is rejected
def test_request_meeting_with_wrong_mentor_availability(
    client, app, auth_token, chat_match, outsider_user
):
    
    

    with app.app_context():
        slot = Availability(
            mentor_id=outsider_user.id,
            start_time=datetime(2026, 12, 20, 10, 0),
            end_time=datetime(2026, 12, 20, 11, 0)
        )

        db.session.add(slot)
        db.session.commit()

        response = client.post(
            "/api/scheduling/request",
            json={"availability_id": slot.id},
            headers={"Authorization": f"Bearer {auth_token}"}
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "Selected time is unavailable"

        db.session.delete(slot)
        db.session.commit()


# 26. Already-booked availability is rejected
def test_request_meeting_with_booked_slot(
    client, app, auth_token, chat_match, availability_slot
):
    
    

    with app.app_context():
        slot = db.session.get(Availability, availability_slot.id)
        slot.is_booked = True
        db.session.commit()

        response = client.post(
            "/api/scheduling/request",
            json={"availability_id": availability_slot.id},
            headers={"Authorization": f"Bearer {auth_token}"}
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "Selected time is unavailable"



# 27. Student can request a meeting with a pending-end match
def test_request_meeting_with_pending_end_match(
    client, app, auth_token, chat_match, availability_slot
):
    
    

    with app.app_context():
        match = db.session.get(Match, chat_match.id)
        match.status = "pending_end"
        db.session.commit()

        response = client.post(
            "/api/scheduling/request",
            json={"availability_id": availability_slot.id},
            headers={"Authorization": f"Bearer {auth_token}"}
        )

        assert response.status_code == 201

        meeting = db.session.get(Meeting, response.get_json()["meeting_id"])
        assert meeting is not None

        db.session.delete(meeting)
        db.session.commit()



# 28. Only students can request meetings
def test_request_meeting_forbidden_for_mentor(
    client, mentor_auth_token, availability_slot
):
    response = client.post(
        "/api/scheduling/request",
        json={"availability_id": availability_slot.id},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 403


# 29. Unauthenticated meeting request is rejected
def test_request_meeting_requires_authentication(client, availability_slot):
    response = client.post(
        "/api/scheduling/request",
        json={"availability_id": availability_slot.id}
    )

    assert response.status_code == 401


# ==========================================
# 4. GET /api/scheduling/meetings
# ==========================================

# 30. Student retrieves their meetings
def test_student_gets_own_meetings(
    client, auth_token, test_meeting, chat_match, availability_slot
):
    response = client.get(
        "/api/scheduling/meetings",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    meetings = response.get_json()["meetings"]

    assert len(meetings) == 1

    meeting = meetings[0]

    assert meeting["id"] == test_meeting.id
    assert meeting["match_id"] == chat_match.id
    assert meeting["status"] == "pending"
    assert meeting["meet_link"] is None
    assert meeting["start_time"] == test_meeting.availability.start_time.isoformat()
    assert meeting["end_time"] == test_meeting.availability.end_time.isoformat()


# 31. Mentor retrieves their meetings
def test_mentor_gets_own_meetings(
    client, mentor_auth_token, test_meeting, chat_match, availability_slot
):
    response = client.get(
        "/api/scheduling/meetings",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200

    meetings = response.get_json()["meetings"]

    assert len(meetings) == 1

    meeting = meetings[0]

    assert meeting["id"] == test_meeting.id
    assert meeting["match_id"] == chat_match.id
    assert meeting["status"] == "pending"
    assert meeting["start_time"] == test_meeting.availability.start_time.isoformat()
    assert meeting["end_time"] == test_meeting.availability.end_time.isoformat()


# 32. Student with no meetings receives an empty list
def test_student_gets_empty_meetings(client, auth_token):
    response = client.get(
        "/api/scheduling/meetings",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json()["meetings"] == []


# 33. Mentor with no meetings receives an empty list
def test_mentor_gets_empty_meetings(client, mentor_auth_token):
    response = client.get(
        "/api/scheduling/meetings",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json()["meetings"] == []


# 34. Only students and mentors can retrieve meetings
def test_get_meetings_forbidden_for_admin(client, admin_auth_token):
    response = client.get(
        "/api/scheduling/meetings",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 403


# 35. Unauthenticated meeting retrieval is rejected
def test_get_meetings_requires_authentication(client):
    response = client.get("/api/scheduling/meetings")

    assert response.status_code == 401



# ==========================================
# 5. POST /api/scheduling/meetings/<meeting_id>/decision
# ==========================================

# 36. Mentor accepts a meeting successfully
def test_mentor_accepts_meeting(
    client, app, mentor_auth_token, test_meeting, availability_slot
):
    
    response = client.post(
        f"/api/scheduling/meetings/{test_meeting.id}/decision",
        json={"decision": "accepted"},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["message"] == "Meeting accepted"
    assert data["meet_link"].startswith("https://meet.jit.si/mentorbridge-")
    assert len(data["meet_link"].rsplit("-", 1)[-1]) == 12

    with app.app_context():
        meeting = db.session.get(Meeting, test_meeting.id)
        slot = db.session.get(Availability, availability_slot.id)

        assert meeting.status == "accepted"
        assert meeting.meet_link == data["meet_link"]
        assert slot.is_booked is True


# 37. Mentor rejects a meeting successfully
def test_mentor_rejects_meeting(
    client, app, mentor_auth_token, test_meeting, availability_slot
):
    
    response = client.post(
        f"/api/scheduling/meetings/{test_meeting.id}/decision",
        json={"decision": "rejected"},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["message"] == "Meeting rejected"
    assert data["meet_link"] is None

    with app.app_context():
        meeting = db.session.get(Meeting, test_meeting.id)
        slot = db.session.get(Availability, availability_slot.id)

        assert meeting.status == "rejected"
        assert meeting.meet_link is None
        assert slot.is_booked is False


# 38. Invalid meeting decision
def test_mentor_submits_invalid_meeting_decision(
    client, mentor_auth_token, test_meeting
):
    response = client.post(
        f"/api/scheduling/meetings/{test_meeting.id}/decision",
        json={"decision": "cancelled"},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Decision must be accepted or rejected"


# 39. Missing meeting decision
def test_mentor_submits_missing_meeting_decision(
    client, mentor_auth_token, test_meeting
):
    response = client.post(
        f"/api/scheduling/meetings/{test_meeting.id}/decision",
        json={},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Decision must be accepted or rejected"


# 40. Meeting does not exist
def test_meeting_decision_not_found(client, mentor_auth_token):
    response = client.post(
        "/api/scheduling/meetings/999999/decision",
        json={"decision": "accepted"},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Meeting not found"


# 41. Mentor cannot decide another mentor's meeting
def test_mentor_cannot_decide_another_mentors_meeting(
    client, app, mentor_auth_token, chat_match, availability_slot, outsider_user
):
    with app.app_context():
        meeting = Meeting(
            match_id=chat_match.id,
            availability_id=availability_slot.id,
            student_id=chat_match.student_id,
            mentor_id=outsider_user.id,
            status="pending"
        )

        db.session.add(meeting)
        db.session.commit()

        response = client.post(
            f"/api/scheduling/meetings/{meeting.id}/decision",
            json={"decision": "accepted"},
            headers={"Authorization": f"Bearer {mentor_auth_token}"}
        )

        assert response.status_code == 403
        assert response.get_json()["error"] == "Unauthorized"

        db.session.delete(meeting)
        db.session.commit()


# 42. Only mentors can make meeting decisions
def test_meeting_decision_forbidden_for_student(
    client, auth_token, test_meeting
):
    response = client.post(
        f"/api/scheduling/meetings/{test_meeting.id}/decision",
        json={"decision": "accepted"},
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 403


# 43. Unauthenticated meeting decision is rejected
def test_meeting_decision_requires_authentication(client, test_meeting):
    response = client.post(
        f"/api/scheduling/meetings/{test_meeting.id}/decision",
        json={"decision": "accepted"}
    )

    assert response.status_code == 401

# ==========================================
# 6. DELETE /api/scheduling/availability/<slot_id>
# ==========================================

# 44. Mentor successfully deletes their own unused slot
def test_mentor_deletes_own_availability(
    client, app, mentor_auth_token, availability_slot
):
    
    

    response = client.delete(
        f"/api/scheduling/availability/{availability_slot.id}",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json()["message"] == "Availability deleted"

    with app.app_context():
        assert db.session.get(Availability, availability_slot.id) is None


# 45. Mentor cannot delete another mentor's slot
def test_mentor_cannot_delete_another_mentors_availability(
    client, app, outsider_user, availability_slot
):
    
    
    

    with app.app_context():
        user = db.session.get(type(outsider_user), outsider_user.id)
        user.role = "mentor"
        db.session.commit()
        token = create_token(user)

        response = client.delete(
            f"/api/scheduling/availability/{availability_slot.id}",
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 403
        assert response.get_json()["error"] == "Unauthorized"
        assert db.session.get(Availability, availability_slot.id) is not None


# 46. Students cannot delete availability
def test_student_cannot_delete_availability(
    client, auth_token, availability_slot
):
    response = client.delete(
        f"/api/scheduling/availability/{availability_slot.id}",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 403


# 47. Unauthenticated deletion is rejected
def test_delete_availability_requires_authentication(
    client, availability_slot
):
    response = client.delete(
        f"/api/scheduling/availability/{availability_slot.id}"
    )

    assert response.status_code == 401


# 48. Availability with meeting history cannot be deleted
def test_mentor_cannot_delete_availability_with_meeting_history(
    client, app, mentor_auth_token, availability_slot, test_meeting
):
    
    response = client.delete(
        f"/api/scheduling/availability/{availability_slot.id}",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == (
        "This availability slot has meeting history and cannot be deleted"
    )

    with app.app_context():
        assert db.session.get(Availability, availability_slot.id) is not None
