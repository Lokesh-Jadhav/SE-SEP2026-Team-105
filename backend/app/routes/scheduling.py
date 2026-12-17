import uuid
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Availability, Match, Meeting
from app.utils import login_required

scheduling_bp = Blueprint("scheduling", __name__)


def parse_dt(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))



@scheduling_bp.route("/availability", methods=["POST"])
@login_required(roles=["mentor"])
def add_availability(user):
    data = request.get_json() or {}

    try:
        start = parse_dt(data["start_time"])
        end = parse_dt(data["end_time"])
    except Exception:
        return jsonify({"error": "Valid start_time and end_time are required"}), 400

    if end <= start:
        return jsonify({"error": "End time must be after start time"}), 400

    overlapping_slot = Availability.query.filter(
        Availability.mentor_id == user.id,
        Availability.start_time < end,
        Availability.end_time > start
    ).first()

    if overlapping_slot:
        return jsonify({"error": "Availability overlaps with an existing slot"}), 409

    slot = Availability(
        mentor_id=user.id,
        start_time=start,
        end_time=end
    )

    db.session.add(slot)
    db.session.commit()

    return jsonify({"message": "Availability added"}), 201


@scheduling_bp.route("/availability/mentor/<int:mentor_id>", methods=["GET"])
@login_required(roles=["student", "mentor", "admin"])
def get_availability(user, mentor_id):
    slots = Availability.query.filter_by(mentor_id=mentor_id).order_by(Availability.start_time).all()

    return jsonify({"availability": [{
        "id": s.id,
        "start_time": s.start_time.isoformat(),
        "end_time": s.end_time.isoformat(),
        "is_booked": s.is_booked,
        "has_meeting": Meeting.query.filter_by(
            availability_id=s.id
        ).first() is not None,
        "meeting_status": (
            latest.status if (latest := Meeting.query.filter_by(
                availability_id=s.id
            ).order_by(Meeting.created_at.desc(), Meeting.id.desc()).first()) else None
        )
    } for s in slots]})



@scheduling_bp.route("/request", methods=["POST"])
@login_required(roles=["student"])
def request_meeting(user):
    data = request.get_json() or {}
    availability_id = data.get("availability_id")

    match = Match.query.filter(
        Match.student_id == user.id,
        Match.status.in_(["active", "pending_end"])
    ).first()

    if not match:
        return jsonify({"error": "You do not have an active mentor"}), 400

    slot = db.session.get(Availability, availability_id) if availability_id is not None else None

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    if (
        not slot
        or slot.mentor_id != match.mentor_id
        or slot.is_booked
        or slot.start_time <= now
    ):
        return jsonify({"error": "Selected time is unavailable"}), 400

    meeting = Meeting(
        match_id=match.id,
        availability_id=slot.id,
        student_id=user.id,
        mentor_id=match.mentor_id
    )

    db.session.add(meeting)
    db.session.commit()

    return jsonify({"message": "Meeting requested", "meeting_id": meeting.id}), 201


@scheduling_bp.route("/meetings", methods=["GET"])
@login_required(roles=["student", "mentor"])
def my_meetings(user):
    if user.role == "student":
        meetings = Meeting.query.filter_by(student_id=user.id).all()
    else:
        meetings = Meeting.query.filter_by(mentor_id=user.id).all()

    return jsonify({"meetings": [{
        "id": m.id,
        "match_id": m.match_id,
        "status": m.status,
        "meet_link": m.meet_link,
        "start_time": m.availability.start_time.isoformat(),
        "end_time": m.availability.end_time.isoformat()
    } for m in meetings]})


@scheduling_bp.route("/meetings/<int:meeting_id>/decision", methods=["POST"])
@login_required(roles=["mentor"])
def meeting_decision(user, meeting_id):
    meeting = db.session.get(Meeting, meeting_id)

    if not meeting:
        return jsonify({"error": "Meeting not found"}), 404

    if meeting.mentor_id != user.id:
        return jsonify({"error": "Unauthorized"}), 403

    decision = (request.get_json() or {}).get("decision")

    if decision not in ["accepted", "rejected"]:
        return jsonify({"error": "Decision must be accepted or rejected"}), 400

    meeting.status = decision
    slot = meeting.availability

    if decision == "accepted":
        slot.is_booked = True
        meeting.meet_link = f"https://meet.jit.si/mentorbridge-{uuid.uuid4().hex[:12]}"
    else:
        slot.is_booked = False

    db.session.commit()

    return jsonify({"message": f"Meeting {decision}", "meet_link": meeting.meet_link})


@scheduling_bp.route("/availability/<int:slot_id>", methods=["DELETE"])
@login_required(roles=["mentor"])
def delete_availability(user, slot_id):
    slot = db.session.get(Availability, slot_id)

    if not slot:
        return jsonify({"error": "Availability slot not found"}), 404

    if slot.mentor_id != user.id:
        return jsonify({"error": "Unauthorized"}), 403

    if Meeting.query.filter_by(availability_id=slot.id).first():
        return jsonify({"error": "This availability slot has meeting history and cannot be deleted"}), 409

    db.session.delete(slot)
    db.session.commit()

    return jsonify({"message": "Availability deleted"})