"""管理后台接口测试：鉴权、审核、统计、管理员取消。"""
from datetime import timedelta

from tests.conftest import future_slot
from tests.test_reservations import create_booking


def test_admin_endpoints_require_admin(student_client):
    assert student_client.get("/api/admin/reservations").status_code == 403
    assert student_client.get("/api/admin/stats").status_code == 403
    assert student_client.post("/api/admin/reservations/1/approve").status_code == 403


def test_admin_lists_and_filters_reservations(
    student_client, admin_client, seeded
):
    start, end = future_slot(days=3, hour=9)
    created = create_booking(student_client, seeded["resource"].id, start, end).json()

    response = admin_client.get("/api/admin/reservations")
    assert response.status_code == 200
    assert len(response.json()) == 1

    pending = admin_client.get(
        "/api/admin/reservations", params={"status": "pending"}
    ).json()
    assert [item["id"] for item in pending] == [created["id"]]

    approved = admin_client.get(
        "/api/admin/reservations", params={"status": "approved"}
    ).json()
    assert approved == []


def test_admin_approves_and_rejects(student_client, admin_client, seeded):
    start, end = future_slot(days=3, hour=9)
    first = create_booking(student_client, seeded["resource"].id, start, end).json()
    second = create_booking(
        student_client,
        seeded["resource"].id,
        end,
        end + timedelta(hours=1),
    ).json()

    approved = admin_client.post(
        f"/api/admin/reservations/{first['id']}/approve", json={"note": "设备可用"}
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["review_note"] == "设备可用"

    rejected = admin_client.post(
        f"/api/admin/reservations/{second['id']}/reject",
        json={"note": "同一时段设备检修"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["review_note"] == "同一时段设备检修"

    again = admin_client.post(f"/api/admin/reservations/{first['id']}/approve")
    assert again.status_code == 400
    assert admin_client.post("/api/admin/reservations/9999/approve").status_code == 404


def test_admin_can_cancel_students_reservation(
    student_client, admin_client, seeded
):
    start, end = future_slot(days=3, hour=9)
    created = create_booking(student_client, seeded["resource"].id, start, end).json()

    response = admin_client.post(f"/api/reservations/{created['id']}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


def test_dashboard_stats(student_client, admin_client, seeded):
    stats_before = admin_client.get("/api/admin/stats")
    assert stats_before.status_code == 200
    assert stats_before.json()["pending_count"] == 0
    assert stats_before.json()["approval_rate"] == 0.0

    start, end = future_slot(days=3, hour=9)
    created = create_booking(student_client, seeded["resource"].id, start, end).json()
    admin_client.post(f"/api/admin/reservations/{created['id']}/approve")

    stats = admin_client.get("/api/admin/stats").json()
    assert stats["pending_count"] == 0
    assert stats["total_reservations"] == 1
    assert stats["approval_rate"] == 100.0
    assert stats["total_resources"] == 2
    assert stats["active_resources"] == 1
    assert stats["top_resources"][0]["name"] == "光学实验台"
    assert stats["top_resources"][0]["count"] == 1


def test_non_admin_cannot_access_other_admin_routes(student_client):
    assert student_client.post(
        "/api/admin/resources",
        json={"name": "越权资源", "category": "工位", "location": "X-1"},
    ).status_code == 403
