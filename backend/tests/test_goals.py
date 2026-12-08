# --------------------------------------------------
# Goals API tests


# --------------------------------------------------
# api/goals/list goals endpoint tests


# 1) Test /api/goals/ successfully retrieves goals

def test_list_goals_successfully(client, auth_token, test_goal):
    response = client.get(
        "/api/goals/",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert len(data["goals"]) == 1
    assert data["goals"][0]["id"] == test_goal.id
    assert data["goals"][0]["title"] == test_goal.title
    assert data["goals"][0]["description"] == test_goal.description
    assert data["goals"][0]["completed"] is False

    assert data["progress"]["total"] == 1
    assert data["progress"]["completed"] == 0
    assert data["progress"]["percentage"] == 0


# 2) Test /api/goals/ with no goals in an active match

def test_list_goals_empty(client, auth_token, chat_match):
    response = client.get(
        "/api/goals/",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["goals"] == []
    assert data["progress"]["total"] == 0
    assert data["progress"]["completed"] == 0
    assert data["progress"]["percentage"] == 0


# 3) Test /api/goals/ when the user has no active match

def test_list_goals_without_active_match(client, outsider_auth_token):
    response = client.get(
        "/api/goals/",
        headers={"Authorization": f"Bearer {outsider_auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["goals"] == []
    assert data["progress"]["total"] == 0
    assert data["progress"]["completed"] == 0
    assert data["progress"]["percentage"] == 0


# 4) Test /api/goals/ when accessed by the mentor

def test_list_goals_as_mentor(client, mentor_auth_token, test_goal):
    response = client.get(
        "/api/goals/",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert len(data["goals"]) == 1
    assert data["goals"][0]["id"] == test_goal.id
    assert data["goals"][0]["title"] == test_goal.title
    assert data["progress"]["total"] == 1


# 5) Test /api/goals/ without authentication

def test_list_goals_without_authentication(client):
    response = client.get("/api/goals/")

    assert response.status_code == 401


# 6) Test /api/goals/ with an admin token

def test_list_goals_with_admin_token(client, admin_auth_token):
    response = client.get(
        "/api/goals/",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 403


# 7) Test /api/goals/ progress calculation and chronological ordering

def test_list_goals_progress_and_ordering(
    client, auth_token, chat_match, test_goal, mentor_user
):
    from app.extensions import db
    from app.models import Goal
    import datetime

    # Assign explicit creation dates to verify chronological ordering
    test_goal.created_at = datetime.datetime(2026, 1, 1)

    second_goal = Goal(
        match_id=chat_match.id,
        created_by_id=mentor_user.id,
        title="Learn SQL",
        completed=True,
        created_at=datetime.datetime(2026, 1, 2)
    )

    third_goal = Goal(
        match_id=chat_match.id,
        created_by_id=mentor_user.id,
        title="Build a Flask application",
        completed=True,
        created_at=datetime.datetime(2026, 1, 3)
    )

    db.session.add_all([second_goal, third_goal])
    db.session.commit()

    response = client.get(
        "/api/goals/",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert len(data["goals"]) == 3

    # Verify chronological ordering
    assert data["goals"][0]["title"] == test_goal.title
    assert data["goals"][1]["title"] == "Learn SQL"
    assert data["goals"][2]["title"] == "Build a Flask application"

    # Verify progress calculation: 2 out of 3 = 67%
    assert data["progress"]["total"] == 3
    assert data["progress"]["completed"] == 2
    assert data["progress"]["percentage"] == 67

 # Clean up the additional goals created by this test
    db.session.delete(second_goal)
    db.session.delete(third_goal)
    db.session.commit()



# --------------------------------------------------
# api/goals/create goal endpoint tests


# 8) Test /api/goals/ successfully creates a goal

def test_create_goal_successfully(client, mentor_auth_token, chat_match, mentor_user):
    from app.extensions import db
    from app.models import Goal

    payload = {
        "title": "Complete Python revision",
        "description": "Revise Python fundamentals"
    }

    response = client.post(
        "/api/goals/",
        json=payload,
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["message"] == "Goal created"
    assert data["goal"]["title"] == payload["title"]
    assert data["goal"]["description"] == payload["description"]
    assert data["goal"]["completed"] is False
    assert data["goal"]["due_date"] is None
    assert data["goal"]["completed_at"] is None

    # Verify that the goal was persisted correctly
    goal = db.session.get(Goal, data["goal"]["id"])

    assert goal is not None
    assert goal.match_id == chat_match.id
    assert goal.created_by_id == mentor_user.id
    assert goal.title == payload["title"]
    assert goal.description == payload["description"]
    assert goal.completed is False
   
    # Clean up the goal created by the API
    db.session.delete(goal)
    db.session.commit()


# 9) Test /api/goals/ with only the required title

def test_create_goal_with_title_only(
    client, mentor_auth_token, chat_match
):
    from app.extensions import db
    from app.models import Goal

    response = client.post(
        "/api/goals/",
        json={"title": "Learn SQL"},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["goal"]["title"] == "Learn SQL"
    assert data["goal"]["description"] is None
    assert data["goal"]["due_date"] is None

    goal = db.session.get(Goal, data["goal"]["id"])
    assert goal is not None

    db.session.delete(goal)
    db.session.commit()


# 10) Test /api/goals/ without a title

def test_create_goal_without_title(client, mentor_auth_token, chat_match):
    response = client.post(
        "/api/goals/",
        json={},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Goal title is required"


# 11) Test /api/goals/ with an empty title

def test_create_goal_with_empty_title(client, mentor_auth_token, chat_match):
    response = client.post(
        "/api/goals/",
        json={"title": ""},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Goal title is required"


# 12) Test /api/goals/ with a whitespace-only title

def test_create_goal_with_whitespace_title(
    client, mentor_auth_token, chat_match
):
    response = client.post(
        "/api/goals/",
        json={"title": "     "},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Goal title is required"


# 13) Test /api/goals/ with a valid due date

def test_create_goal_with_valid_due_date(
    client, mentor_auth_token, chat_match
):
    from app.extensions import db
    from app.models import Goal

    response = client.post(
        "/api/goals/",
        json={
            "title": "Complete project",
            "due_date": "2026-12-31"
        },
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["goal"]["due_date"] == "2026-12-31"

    goal = db.session.get(Goal, data["goal"]["id"])
    assert goal.due_date.isoformat() == "2026-12-31"

    db.session.delete(goal)
    db.session.commit()


# 14) Test /api/goals/ with an invalid due-date format

def test_create_goal_with_invalid_due_date_format(
    client, mentor_auth_token, chat_match
):
    response = client.post(
        "/api/goals/",
        json={
            "title": "Complete project",
            "due_date": "31-12-2026"
        },
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == (
        "Due date must use YYYY-MM-DD format"
    )


# 15) Test /api/goals/ with an impossible calendar date

def test_create_goal_with_impossible_due_date(
    client, mentor_auth_token, chat_match
):
    response = client.post(
        "/api/goals/",
        json={
            "title": "Complete project",
            "due_date": "2026-02-30"
        },
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == (
        "Due date must use YYYY-MM-DD format"
    )


# 16) Test /api/goals/ when the mentor has no active mentee

def test_create_goal_without_active_match(client, mentor_auth_token):
    response = client.post(
        "/api/goals/",
        json={"title": "Complete Python revision"},
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == (
        "You do not have an active mentee"
    )


# 17) Test /api/goals/ when accessed by a student

def test_create_goal_with_student_token(
    client, auth_token, chat_match
):
    response = client.post(
        "/api/goals/",
        json={"title": "Complete Python revision"},
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 403


# 18) Test /api/goals/ without authentication

def test_create_goal_without_authentication(client, chat_match):
    response = client.post(
        "/api/goals/",
        json={"title": "Complete Python revision"}
    )

    assert response.status_code == 401


# 19) Test /api/goals/ with an admin token

def test_create_goal_with_admin_token(
    client, admin_auth_token, chat_match
):
    response = client.post(
        "/api/goals/",
        json={"title": "Complete Python revision"},
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 403


# --------------------------------------------------
# api/goals/toggle goal endpoint tests


# 20) Test /api/goals/<goal_id>/toggle successfully completes a goal

def test_toggle_goal_to_completed(
    client, auth_token, test_goal
):
    from app.extensions import db

    response = client.post(
        f"/api/goals/{test_goal.id}/toggle",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["goal"]["id"] == test_goal.id
    assert data["goal"]["completed"] is True
    assert data["goal"]["completed_at"] is not None

    db.session.refresh(test_goal)

    assert test_goal.completed is True
    assert test_goal.completed_at is not None


# 21) Test /api/goals/<goal_id>/toggle uncompletes a completed goal

def test_toggle_goal_to_uncompleted(client, auth_token, test_goal):
    from app.extensions import db
    import datetime

    test_goal.completed = True
    test_goal.completed_at = datetime.datetime.now(datetime.timezone.utc)
    db.session.commit()

    response = client.post(
        f"/api/goals/{test_goal.id}/toggle",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["goal"]["completed"] is False
    assert data["goal"]["completed_at"] is None

    db.session.refresh(test_goal)

    assert test_goal.completed is False
    assert test_goal.completed_at is None


# 22) Test /api/goals/<goal_id>/toggle sets completion timestamp

def test_toggle_goal_sets_completed_at(client, auth_token, test_goal):
    response = client.post(
        f"/api/goals/{test_goal.id}/toggle",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["goal"]["completed"] is True
    assert data["goal"]["completed_at"] is not None


# 23) Test /api/goals/<goal_id>/toggle resets completion timestamp

def test_toggle_goal_resets_completed_at(client, auth_token, test_goal):
    from app.extensions import db
    import datetime

    test_goal.completed = True
    test_goal.completed_at = datetime.datetime.now(datetime.timezone.utc)
    db.session.commit()

    response = client.post(
        f"/api/goals/{test_goal.id}/toggle",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["goal"]["completed"] is False
    assert data["goal"]["completed_at"] is None


# 24) Test /api/goals/<goal_id>/toggle with a non-existent goal

def test_toggle_nonexistent_goal(client, auth_token, chat_match):
    response = client.post(
        "/api/goals/99999/toggle",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Goal not found"


# 25) Test /api/goals/<goal_id>/toggle with a goal from another match

def test_toggle_goal_from_another_match(
    client, auth_token, test_goal, app, outsider_user, mentor_user
):
    from app.extensions import db
    from app.models import Match, Goal

    # Create a separate match and goal belonging to another student
    with app.app_context():
        other_match = Match(
            student_id=outsider_user.id,
            mentor_id=mentor_user.id,
            status="active"
        )

        db.session.add(other_match)
        db.session.commit()

        other_goal = Goal(
            match_id=other_match.id,
            created_by_id=mentor_user.id,
            title="Unrelated goal"
        )

        db.session.add(other_goal)
        db.session.commit()

        other_goal_id = other_goal.id

    response = client.post(
        f"/api/goals/{other_goal_id}/toggle",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Goal not found"

    # Clean up the additional goal and match
    with app.app_context():
        db.session.delete(other_goal)
        db.session.commit()
        db.session.delete(other_match)
        db.session.commit()


# 26) Test /api/goals/<goal_id>/toggle without an active match

def test_toggle_goal_without_active_match(client, outsider_auth_token):
    response = client.post(
        "/api/goals/99999/toggle",
        headers={"Authorization": f"Bearer {outsider_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == (
        "You do not have an active mentor"
    )


# 27) Test /api/goals/<goal_id>/toggle with a mentor token

def test_toggle_goal_with_mentor_token(
    client, mentor_auth_token, test_goal
):
    response = client.post(
        f"/api/goals/{test_goal.id}/toggle",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 403


# 28) Test /api/goals/<goal_id>/toggle without authentication

def test_toggle_goal_without_authentication(client, test_goal):
    response = client.post(
        f"/api/goals/{test_goal.id}/toggle"
    )

    assert response.status_code == 401


# 29) Test /api/goals/<goal_id>/toggle with an admin token

def test_toggle_goal_with_admin_token(
    client, admin_auth_token, test_goal
):
    response = client.post(
        f"/api/goals/{test_goal.id}/toggle",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 403



# --------------------------------------------------
# api/goals/delete goal endpoint tests


# 30) Test /api/goals/<goal_id> successfully deletes a goal

def test_delete_goal_successfully(
    client, mentor_auth_token, chat_match, mentor_user
):
    from app.extensions import db
    from app.models import Goal

    goal = Goal(
        match_id=chat_match.id,
        created_by_id=mentor_user.id,
        title="Goal to be deleted"
    )

    db.session.add(goal)
    db.session.commit()

    goal_id = goal.id

    response = client.delete(
        f"/api/goals/{goal_id}",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200
    assert response.get_json()["message"] == "Goal deleted"

    # Verify that the goal no longer exists in the database
    assert db.session.get(Goal, goal_id) is None


# 31) Test /api/goals/<goal_id> with a non-existent goal

def test_delete_nonexistent_goal(client, mentor_auth_token, chat_match):
    response = client.delete(
        "/api/goals/99999",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Goal not found"


# 32) Test /api/goals/<goal_id> with a goal from another match

def test_delete_goal_from_another_match(
    client, mentor_auth_token, app, test_user, outsider_user, chat_match
):
    from app.extensions import db
    from app.models import Match, Goal

    # Create a separate match belonging to another student
    with app.app_context():
        other_match = Match(
            student_id=outsider_user.id,
            mentor_id=test_user.id,
            status="active"
        )

        db.session.add(other_match)
        db.session.commit()

        other_goal = Goal(
            match_id=other_match.id,
            created_by_id=test_user.id,
            title="Unrelated goal"
        )

        db.session.add(other_goal)
        db.session.commit()

        other_match_id = other_match.id
        other_goal_id = other_goal.id

    response = client.delete(
        f"/api/goals/{other_goal_id}",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Goal not found"

    # Verify that the unrelated goal still exists
    with app.app_context():
        assert db.session.get(Goal, other_goal_id) is not None

        # Clean up the additional goal and match
        db.session.delete(other_goal)
        db.session.commit()
        db.session.delete(other_match)
        db.session.commit()


# 33) Test /api/goals/<goal_id> without an active mentee

def test_delete_goal_without_active_match(client, mentor_auth_token):
    response = client.delete(
        "/api/goals/99999",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == (
        "You do not have an active mentee"
    )


# 34) Test /api/goals/<goal_id> with a student token

def test_delete_goal_with_student_token(
    client, auth_token, test_goal
):
    response = client.delete(
        f"/api/goals/{test_goal.id}",
        headers={"Authorization": f"Bearer {auth_token}"}
    )

    assert response.status_code == 403


# 35) Test /api/goals/<goal_id> without authentication

def test_delete_goal_without_authentication(client, test_goal):
    response = client.delete(
        f"/api/goals/{test_goal.id}"
    )

    assert response.status_code == 401


# 36) Test /api/goals/<goal_id> with an admin token

def test_delete_goal_with_admin_token(
    client, admin_auth_token, test_goal
):
    response = client.delete(
        f"/api/goals/{test_goal.id}",
        headers={"Authorization": f"Bearer {admin_auth_token}"}
    )

    assert response.status_code == 403


# 37) Test /api/goals/<goal_id> does not delete another goal

def test_delete_goal_preserves_unrelated_goals(
    client, mentor_auth_token, chat_match, mentor_user
):
    from app.extensions import db
    from app.models import Goal

    first_goal = Goal(
        match_id=chat_match.id,
        created_by_id=mentor_user.id,
        title="Goal to delete"
    )

    second_goal = Goal(
        match_id=chat_match.id,
        created_by_id=mentor_user.id,
        title="Goal to preserve"
    )

    db.session.add_all([first_goal, second_goal])
    db.session.commit()

    first_goal_id = first_goal.id
    second_goal_id = second_goal.id

    response = client.delete(
        f"/api/goals/{first_goal_id}",
        headers={"Authorization": f"Bearer {mentor_auth_token}"}
    )

    assert response.status_code == 200

    assert db.session.get(Goal, first_goal_id) is None
    assert db.session.get(Goal, second_goal_id) is not None

    # Clean up the remaining goal
    remaining_goal = db.session.get(Goal, second_goal_id)
    db.session.delete(remaining_goal)
    db.session.commit()
