def test_MF04_1_mentor_student_goal_lifecycle(
    client, app, admin_auth_token
):
    from app.extensions import db
    from app.models import User, StudentProfile, MentorProfile
    from app.models import Match, Availability, Meeting, Goal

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
    # MF-04.1: Goal setting and tracking within the active mentorship cycle.
    # --------------------------------------------------
    # PHASE 5: Student and mentor verify the initial empty goal state
    # --------------------------------------------------

    response = client.get(
        "/api/goals/",
        headers=student_headers
    )
    assert response.status_code == 200

    initial_goals = response.get_json()
    assert initial_goals["goals"] == []
    assert initial_goals["progress"] == {
        "total": 0,
        "completed": 0,
        "percentage": 0
    }

    response = client.get(
        "/api/goals/",
        headers=mentor_headers
    )
    assert response.status_code == 200
    assert response.get_json()["goals"] == []

    # --------------------------------------------------
    # PHASE 6: Mentor creates two goals for the active match
    # --------------------------------------------------

    response = client.post(
        "/api/goals/",
        headers=mentor_headers,
        json={
            "title": "Complete Python fundamentals revision",
            "description": "Revise core Python concepts and solve practice problems.",
            "due_date": "2026-12-20"
        }
    )
    assert response.status_code == 201

    first_goal_data = response.get_json()
    assert first_goal_data["message"] == "Goal created"
    assert first_goal_data["goal"]["title"] == (
        "Complete Python fundamentals revision"
    )
    assert first_goal_data["goal"]["description"] == (
        "Revise core Python concepts and solve practice problems."
    )
    assert first_goal_data["goal"]["due_date"] == "2026-12-20"
    assert first_goal_data["goal"]["completed"] is False
    assert first_goal_data["goal"]["completed_at"] is None

    completed_goal_id = first_goal_data["goal"]["id"]

    response = client.post(
        "/api/goals/",
        headers=mentor_headers,
        json={
            "title": "Build a small Python project",
            "description": "Apply the revised concepts in a practical project."
        }
    )
    assert response.status_code == 201

    second_goal_data = response.get_json()
    assert second_goal_data["message"] == "Goal created"
    assert second_goal_data["goal"]["completed"] is False

    deleted_goal_id = second_goal_data["goal"]["id"]

    # --------------------------------------------------
    # PHASE 7: Student retrieves both goals and current progress
    # --------------------------------------------------

    response = client.get(
        "/api/goals/",
        headers=student_headers
    )
    assert response.status_code == 200

    student_goals = response.get_json()
    assert len(student_goals["goals"]) == 2
    assert {goal["id"] for goal in student_goals["goals"]} == {
        completed_goal_id,
        deleted_goal_id
    }
    assert student_goals["progress"] == {
        "total": 2,
        "completed": 0,
        "percentage": 0
    }

    # --------------------------------------------------
    # PHASE 8: Student completes the first goal
    # --------------------------------------------------

    response = client.post(
        f"/api/goals/{completed_goal_id}/toggle",
        headers=student_headers
    )
    assert response.status_code == 200

    toggled_goal = response.get_json()["goal"]
    assert toggled_goal["id"] == completed_goal_id
    assert toggled_goal["completed"] is True
    assert toggled_goal["completed_at"] is not None

    # --------------------------------------------------
    # PHASE 9: Mentor independently verifies goal completion
    # --------------------------------------------------

    response = client.get(
        "/api/goals/",
        headers=mentor_headers
    )
    assert response.status_code == 200

    mentor_goals = response.get_json()
    mentor_completed_goal = next(
        goal for goal in mentor_goals["goals"]
        if goal["id"] == completed_goal_id
    )
    assert mentor_completed_goal["completed"] is True
    assert mentor_completed_goal["completed_at"] is not None

    # --------------------------------------------------
    # PHASE 10: Student verifies updated progress
    # --------------------------------------------------

    response = client.get(
        "/api/goals/",
        headers=student_headers
    )
    assert response.status_code == 200

    student_goals = response.get_json()
    assert student_goals["progress"] == {
        "total": 2,
        "completed": 1,
        "percentage": 50
    }

    # --------------------------------------------------
    # PHASE 11: Mentor deletes the second goal
    # --------------------------------------------------

    response = client.delete(
        f"/api/goals/{deleted_goal_id}",
        headers=mentor_headers
    )
    assert response.status_code == 200
    assert response.get_json()["message"] == "Goal deleted"

    # --------------------------------------------------
    # PHASE 12: Student verifies remaining goal and progress
    # --------------------------------------------------

    response = client.get(
        "/api/goals/",
        headers=student_headers
    )
    assert response.status_code == 200

    final_goals = response.get_json()
    assert len(final_goals["goals"]) == 1
    assert final_goals["goals"][0]["id"] == completed_goal_id
    assert final_goals["goals"][0]["completed"] is True
    assert final_goals["progress"] == {
        "total": 1,
        "completed": 1,
        "percentage": 100
    }

    # --------------------------------------------------
    # PHASE 13: Final database audit
    # --------------------------------------------------

    with app.app_context():
        student = db.session.get(User, student_id)
        mentor = db.session.get(User, mentor_id)
        match = db.session.get(Match, match_id)

        completed_goal = db.session.get(Goal, completed_goal_id)
        deleted_goal = db.session.get(Goal, deleted_goal_id)

        assert student is not None
        assert student.role == "student"
        assert mentor is not None
        assert mentor.role == "mentor"

        assert match is not None
        assert match.student_id == student_id
        assert match.mentor_id == mentor_id
        assert match.status == "active"

        assert completed_goal is not None
        assert completed_goal.match_id == match_id
        assert completed_goal.created_by_id == mentor_id
        assert completed_goal.title == (
            "Complete Python fundamentals revision"
        )
        assert completed_goal.completed is True
        assert completed_goal.completed_at is not None

        assert deleted_goal is None