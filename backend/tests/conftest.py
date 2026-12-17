import pytest
import datetime
import jwt
from app import create_app
from app.extensions import db
from app.config import Config
from app.utils import create_token
from werkzeug.security import generate_password_hash
from app.models import User, Match, Goal, StudentProfile, MentorProfile, Feedback, Availability, Meeting

class TestingConfig(Config):
    TESTING = True
    SECRET_KEY = "pytest-test-secret-key-2026-long-enough"   #change to env variable hex key in prod.
    JWT_EXPIRY_HOURS = 1
    SQLALCHEMY_TRACK_MODIFICATIONS = False

@pytest.fixture
def app(tmp_path):
    TestingConfig.SQLALCHEMY_DATABASE_URI = (f"sqlite:///{tmp_path / 'test.db'}")

    app = create_app(TestingConfig)
    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


# Admin API test fixtures
@pytest.fixture
def admin_user(app):
    with app.app_context():
        user = User(
            email="admin@test.com",
            password_hash=generate_password_hash("password123"),
            role="admin"
        )
        db.session.add(user)
        db.session.commit()

        yield user

        db.session.delete(user)
        db.session.commit()


# Create a JWT for the admin
@pytest.fixture
def admin_auth_token(app, admin_user):
    with app.app_context():
        return create_token(admin_user)


# Login and student/mentor profile test fixtures
@pytest.fixture
def test_user(app):
    with app.app_context():
        user = User(
            email="student@test.com",
            password_hash=generate_password_hash("password123"),
            role="student"
        )

        db.session.add(user)
        db.session.commit()

        yield user

        db.session.delete(user)
        db.session.commit()

#create JWT for student
@pytest.fixture
def auth_token(app, test_user):
    with app.app_context():
        return create_token(test_user)

# Create an expired JWT
@pytest.fixture
def expired_auth_token(app, test_user):
    payload = {
        "user_id": test_user.id,
        "role": test_user.role,
        "exp": datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=1)
    }

    return jwt.encode(
        payload,
        app.config["SECRET_KEY"],
        algorithm="HS256"
    )

# Create a mentor user for mentor profile tests
@pytest.fixture
def mentor_user(app):
    with app.app_context():
        user = User(
            email="mentor@test.com",
            password_hash=generate_password_hash("password123"),
            role="mentor"
        )
        db.session.add(user)
        db.session.commit()

        yield user

        db.session.delete(user)
        db.session.commit()


# Create a JWT for the mentor
@pytest.fixture
def mentor_auth_token(app, mentor_user):
    with app.app_context():
        return create_token(mentor_user)


# Create a match between a student and mentor for chat API tests
@pytest.fixture
def chat_match(app, test_user, mentor_user):
    with app.app_context():
        match = Match(
            student_id=test_user.id,
            mentor_id=mentor_user.id,
            status="active"
        )

        db.session.add(match)
        db.session.commit()

        yield match

        db.session.delete(match)
        db.session.commit()


# Create an unrelated student user for access-control tests
@pytest.fixture
def outsider_user(app):
    with app.app_context():
        user = User(
            email="outsider@test.com",
            password_hash=generate_password_hash("password123"),
            role="student"
        )

        db.session.add(user)
        db.session.commit()

        yield user

        db.session.delete(user)
        db.session.commit()


# Create a JWT for the unrelated student
@pytest.fixture
def outsider_auth_token(app, outsider_user):
    with app.app_context():
        return create_token(outsider_user)


# Create a goal for the active student-mentor match
@pytest.fixture
def test_goal(app, chat_match, mentor_user):
    with app.app_context():
        goal = Goal(
            match_id=chat_match.id,
            created_by_id=mentor_user.id,
            title="Complete Python revision",
            description="Revise Python fundamentals and solve practice problems"
        )

        db.session.add(goal)
        db.session.commit()

        yield goal

        db.session.delete(goal)
        db.session.commit()

# Create an approved student profile for matching tests
@pytest.fixture
def student_profile(app, test_user):
    with app.app_context():
        profile = StudentProfile(
            user_id=test_user.id,
            full_name="Test Student",
            goal="job",
            desired_job_title="Data Engineer",
            target_country="India",
            target_degree="MSc Data Science",
            field_of_interest="Data Science",
            status="approved"
        )

        db.session.add(profile)
        db.session.commit()

        yield profile

        db.session.delete(profile)
        db.session.commit()

# Create an approved and available mentor profile for matching tests
@pytest.fixture
def mentor_profile(app, mentor_user):
    with app.app_context():
        profile = MentorProfile(
            user_id=mentor_user.id,
            full_name="Test Mentor",
            current_status="working",
            university="Test University",
            country="India",
            degree="MSc Data Science",
            job_title="Senior Data Engineer",
            company="Test Company",
            expertise="Data Science, Data Engineering",
            bio="Experienced data engineering mentor",
            status="approved",
            available=True
        )

        db.session.add(profile)
        db.session.commit()

        yield profile

        db.session.delete(profile)
        db.session.commit()


# Create an availability slot for the mentor

@pytest.fixture
def availability_slot(app, mentor_user):
    from datetime import datetime, timedelta, timezone

    with app.app_context():
        start = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=2)

        slot = Availability(
            mentor_id=mentor_user.id,
            start_time=start,
            end_time=start + timedelta(hours=1),
            is_booked=False
        )

        db.session.add(slot)
        db.session.commit()

        yield slot

        if db.session.get(Availability, slot.id):
            db.session.delete(slot)
            db.session.commit()



# Create a meeting associated with the existing chat_match
@pytest.fixture
def test_meeting(app, chat_match, availability_slot):
    with app.app_context():
        meeting = Meeting(
            match_id=chat_match.id,
            availability_id=availability_slot.id,
            student_id=chat_match.student_id,
            mentor_id=chat_match.mentor_id,
            status="pending"
        )

        db.session.add(meeting)
        db.session.commit()

        yield meeting

        db.session.delete(meeting)
        db.session.commit()

@pytest.fixture
def test_feedback(app, chat_match, test_user):
    with app.app_context():
        feedback = Feedback(
            match_id=chat_match.id,
            user_id=test_user.id,
            rating=5,
            comments="Excellent mentorship experience"
        )

        db.session.add(feedback)
        db.session.commit()

        yield feedback

        db.session.delete(feedback)
        db.session.commit()