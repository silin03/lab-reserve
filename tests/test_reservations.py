"""预约创建、查询、取消的业务规则测试。"""
from datetime import datetime, timedelta

from app.models import Reservation
from tests.conftest import booking_payload, future_slot


def create_booking(client, resource_id, start, end, purpose="课程实验"):
    return client.post(
        "/api/reservations", json=booking_payload(resource_id, start, end, purpose)
    )


def test_create_reservation_pending(student_client, seeded):
    start, end = future_slot()
    response = create_booking(student_client, seeded["resource"].id, start, end)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "pending"
    assert body["resource"]["id"] == seeded["resource"].id
    assert body["user"]["id"] == seeded["student"].id


def test_rejects_invalid_time_ranges(student_client, seeded):
    start, end = future_slot()
    reversed_range = create_booking(student_client, seeded["resource"].id, end, start)
    assert reversed_range.status_code == 400

    past_start = datetime.now() - timedelta(hours=1)
    past = create_booking(
        student_client,
        seeded["resource"].id,
        past_start,
        past_start + timedelta(hours=1),
    )
    assert past.status_code == 400

    too_short = create_booking(
        student_client,
        seeded["resource"].id,
        start,
        start + timedelta(minutes=15),
    )
    assert too_short.status_code == 400

    too_long = create_booking(
        student_client,
        seeded["resource"].id,
        start,
        start + timedelta(hours=5),
    )
    assert too_long.status_code == 400


def test_rejects_unavailable_or_missing_resource(student_client, seeded):
    start, end = future_slot()
    maintenance = create_booking(
        student_client, seeded["maintenance_resource"].id, start, end
    )
    assert maintenance.status_code == 400

    missing = create_booking(student_client, 9999, start, end)
    assert missing.status_code == 404


def test_overlap_conflict_and_adjacent_booking(student_client, seeded):
    start, end = future_slot(days=3, hour=9)
    first = create_booking(student_client, seeded["resource"].id, start, end)
    assert first.status_code == 201

    overlap = create_booking(
        student_client,
        seeded["resource"].id,
        start + timedelta(hours=1),
        end + timedelta(hours=1),
    )
    assert overlap.status_code == 409

    adjacent = create_booking(
        student_client, seeded["resource"].id, end, end + timedelta(hours=2)
    )
    assert adjacent.status_code == 201, adjacent.text


def test_active_reservation_quota(student_client, seeded):
    start, _ = future_slot(days=4, hour=8)
    for offset in (0, 2, 4):
        response = create_booking(
            student_client,
            seeded["resource"].id,
            start + timedelta(hours=offset),
            start + timedelta(hours=offset + 1),
        )
        assert response.status_code == 201, response.text

    blocked = create_booking(
        student_client,
        seeded["resource"].id,
        start + timedelta(hours=6),
        start + timedelta(hours=7),
    )
    assert blocked.status_code == 409
    assert "最多" in blocked.json()["detail"]


def test_mine_only_returns_own_reservations(student_client, other_client, seeded):
    start, end = future_slot(days=3, hour=14)
    assert create_booking(student_client, seeded["resource"].id, start, end).status_code == 201

    mine = student_client.get("/api/reservations/mine")
    assert len(mine.json()) == 1
    assert other_client.get("/api/reservations/mine").json() == []


def test_cancel_own_pending_reservation(student_client, seeded):
    start, end = future_slot(days=3, hour=9)
    created = create_booking(student_client, seeded["resource"].id, start, end).json()

    response = student_client.post(f"/api/reservations/{created['id']}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"

    again = student_client.post(f"/api/reservations/{created['id']}/cancel")
    assert again.status_code == 400


def test_cannot_cancel_other_users_reservation(student_client, other_client, seeded):
    start, end = future_slot(days=3, hour=9)
    created = create_booking(student_client, seeded["resource"].id, start, end).json()

    response = other_client.post(f"/api/reservations/{created['id']}/cancel")
    assert response.status_code == 403


def test_cannot_cancel_started_or_rejected_reservation(
    student_client, seeded, db_session
):
    now = datetime.now()
    started = Reservation(
        user_id=seeded["student"].id,
        resource_id=seeded["resource"].id,
        start_time=now - timedelta(hours=1),
        end_time=now + timedelta(hours=1),
        purpose="已经开始",
        status="approved",
    )
    rejected = Reservation(
        user_id=seeded["student"].id,
        resource_id=seeded["resource"].id,
        start_time=now + timedelta(days=5),
        end_time=now + timedelta(days=5, hours=2),
        purpose="已被拒绝",
        status="rejected",
    )
    db_session.add_all([started, rejected])
    db_session.commit()

    assert student_client.post(f"/api/reservations/{started.id}/cancel").status_code == 400
    assert student_client.post(f"/api/reservations/{rejected.id}/cancel").status_code == 400
    assert student_client.post("/api/reservations/9999/cancel").status_code == 404


def test_cancelled_reservation_frees_quota(student_client, seeded):
    start, _ = future_slot(days=6, hour=8)
    ids = []
    for offset in (0, 2, 4):
        response = create_booking(
            student_client,
            seeded["resource"].id,
            start + timedelta(hours=offset),
            start + timedelta(hours=offset + 1),
        )
        ids.append(response.json()["id"])

    assert student_client.post(f"/api/reservations/{ids[0]}/cancel").status_code == 200

    replacement = create_booking(
        student_client,
        seeded["resource"].id,
        start + timedelta(hours=6),
        start + timedelta(hours=7),
    )
    assert replacement.status_code == 201, replacement.text
