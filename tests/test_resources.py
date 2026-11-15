"""资源查询与管理接口测试。"""
from tests.conftest import booking_payload, future_slot


def test_resources_require_login(client):
    assert client.get("/api/resources").status_code == 401


def test_list_resources_and_filters(student_client):
    response = student_client.get("/api/resources")
    assert response.status_code == 200
    assert len(response.json()) == 2

    available = student_client.get("/api/resources", params={"status": "available"})
    assert len(available.json()) == 1

    by_category = student_client.get("/api/resources", params={"category": "工位"})
    assert len(by_category.json()) == 1
    assert by_category.json()[0]["name"] == "光学实验台"

    matched = student_client.get("/api/resources", params={"q": "A-201"})
    assert len(matched.json()) == 1
    assert matched.json()[0]["name"] == "光学实验台"

    missing = student_client.get("/api/resources", params={"q": "不存在的关键词"})
    assert missing.json() == []


def test_get_resource_detail_and_404(student_client, seeded):
    ok = student_client.get(f"/api/resources/{seeded['resource'].id}")
    assert ok.status_code == 200
    assert student_client.get("/api/resources/9999").status_code == 404


def test_availability_lists_bookings(student_client, seeded):
    start, end = future_slot(days=3, hour=10)
    created = student_client.post(
        "/api/reservations",
        json=booking_payload(seeded["resource"].id, start, end),
    )
    assert created.status_code == 201, created.text

    response = student_client.get(
        f"/api/resources/{seeded['resource'].id}/availability",
        params={"date": start.date().isoformat()},
    )
    assert response.status_code == 200
    slots = response.json()
    assert len(slots) == 1
    assert slots[0]["status"] == "pending"

    empty_day = student_client.get(
        f"/api/resources/{seeded['resource'].id}/availability",
        params={"date": "2030-01-01"},
    )
    assert empty_day.json() == []

    not_found = student_client.get(
        "/api/resources/9999/availability", params={"date": "2030-01-01"}
    )
    assert not_found.status_code == 404


def test_student_cannot_manage_resources(student_client, seeded):
    response = student_client.post(
        "/api/admin/resources",
        json={"name": "越权资源", "category": "工位", "location": "X-1"},
    )
    assert response.status_code == 403


def test_admin_creates_and_updates_resource(admin_client):
    created = admin_client.post(
        "/api/admin/resources",
        json={
            "name": "机器人实验台 F-101",
            "category": "工位",
            "location": "实验楼 F-101",
            "capacity": 6,
            "description": "六轴机械臂",
            "status": "available",
        },
    )
    assert created.status_code == 201, created.text
    resource_id = created.json()["id"]

    duplicate = admin_client.post(
        "/api/admin/resources",
        json={"name": "机器人实验台 F-101", "category": "工位", "location": "F-101"},
    )
    assert duplicate.status_code == 409

    updated = admin_client.patch(
        f"/api/admin/resources/{resource_id}",
        json={"status": "maintenance", "capacity": 4},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "maintenance"
    assert updated.json()["capacity"] == 4

    renamed = admin_client.patch(
        f"/api/admin/resources/{resource_id}", json={"name": "机器人实验台 F-102"}
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "机器人实验台 F-102"

    duplicate_name = admin_client.patch(
        f"/api/admin/resources/{resource_id}", json={"name": "维护中的设备"}
    )
    assert duplicate_name.status_code == 409

    assert admin_client.patch("/api/admin/resources/9999", json={"status": "disabled"}).status_code == 404


def test_health_and_index_page(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    page = client.get("/")
    assert page.status_code == 200
    assert "LabReserve" in page.text
