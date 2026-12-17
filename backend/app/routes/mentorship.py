from datetime import datetime, timezone

from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Match, Feedback, MentorProfile
from app.utils import login_required

mentorship_bp = Blueprint("mentorship", __name__)



@mentorship_bp.route("/toggle-availability", methods=["POST"])
@login_required(roles=["mentor"])
def toggle_availability(user):
    profile = MentorProfile.query.filter_by(user_id=user.id).first()

    if not profile:
        return jsonify({"error": "Complete your mentor profile first"}), 400

    active_match = Match.query.filter(
        Match.mentor_id == user.id,
        Match.status.in_(["active", "pending_end"])
    ).first()

    if active_match:
        return jsonify({
            "error": "Availability cannot be changed during an active mentorship"
        }), 409

    profile.available = bool((request.get_json() or {}).get("available"))
    db.session.commit()

    return jsonify({"available": profile.available})


@mentorship_bp.route("/end-request", methods=["POST"])
@login_required(roles=["student", "mentor"])
def end_mentorship(user):
    match = Match.query.filter(
        (Match.student_id == user.id) | (Match.mentor_id == user.id),
        Match.status.in_(["active", "pending_end"])
    ).first()

    if not match:
        return jsonify({"error": "No active mentorship found"}), 404

    match.status = "ended"
    match.ended_at = datetime.now(timezone.utc)

    mentor_profile = MentorProfile.query.filter_by(
        user_id=match.mentor_id
    ).first()

    if mentor_profile:
        mentor_profile.available = True

    if user.role == "student":
        match.student_end_requested = True
    else:
        match.mentor_end_requested = True

    db.session.commit()

    return jsonify({
        "message": "Mentorship ended",
        "match_id": match.id,
        "status": match.status
    })


@mentorship_bp.route("/feedback", methods=["POST"])
@login_required(roles=["student", "mentor"])
def submit_feedback(user):
    data = request.get_json() or {}
    match_id = data.get("match_id")
    rating = data.get("rating")
    
    match = db.session.get(Match, match_id) if match_id is not None else None

    if not match or user.id not in [match.student_id, match.mentor_id]:
        return jsonify({"error": "Invalid mentorship"}), 404

    if match.status != "ended":
        return jsonify({"error": "Feedback can only be submitted after mentorship ends"}), 400

    if not isinstance(rating, int) or not 1 <= rating <= 5:
        return jsonify({"error": "Rating must be between 1 and 5"}), 400

    existing = Feedback.query.filter_by(match_id=match_id, user_id=user.id).first()

    if existing:
        return jsonify({"error": "Feedback already submitted"}), 409

    feedback = Feedback(
        match_id=match_id,
        user_id=user.id,
        rating=rating,
        comments=data.get("comments")
    )

    db.session.add(feedback)
    db.session.commit()

    return jsonify({"message": "Feedback submitted"}), 201


@mentorship_bp.route("/ended", methods=["GET"])
@login_required(roles=["student", "mentor"])
def ended_mentorships(user):
    if user.role == "student":
        matches = Match.query.filter_by(student_id=user.id, status="ended").all()
    else:
        matches = Match.query.filter_by(mentor_id=user.id, status="ended").all()

    return jsonify({"matches": [{
        "id": match.id,
        "ended_at": match.ended_at.isoformat() if match.ended_at else None,
        "ended_by": (
            "student" if match.student_end_requested else
            "mentor" if match.mentor_end_requested else
            None
        ),
        "feedback_submitted": Feedback.query.filter_by(
            match_id=match.id,
            user_id=user.id
        ).first() is not None
    } for match in matches]})