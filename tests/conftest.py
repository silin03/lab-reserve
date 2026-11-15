"""测试夹具：内存数据库、独立客户端与预置用户/资源。"""
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Resource, User
from app.security import hash_password

STUDENT_PASSWORD = "Student123!"
ADMIN_PASSWORD = "Admin123!"


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


@pytest.fixture()
def make_client(db_session):
    """每次调用返回一个独立 Cookie 容器的客户端，便于模拟多用户。"""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    clients: list[TestClient] = []

    def factory() -> TestClient:
        test_client = TestClient(app)
        clients.append(test_client)
        return test_client

    try:
        yield factory
    finally:
        for test_client in clients:
            test_client.close()
        app.dependency_overrides.clear()


@pytest.fixture()
def client(make_client):
    return make_client()


@pytest.fixture()
def seeded(db_session):
    admin = User(
        name="测试管理员",
        email="admin@test.local",
        password_hash=hash_password(ADMIN_PASSWORD),
        role="admin",
    )
    student = User(
        name="测试学生",
        email="student@test.local",
        password_hash=hash_password(STUDENT_PASSWORD),
        role="student",
    )
    other = User(
        name="其他学生",
        email="other@test.local",
        password_hash=hash_password(STUDENT_PASSWORD),
        role="student",
    )
    resource = Resource(
        name="光学实验台",
        category="工位",
        location="实验楼 A-201",
        capacity=8,
        description="测试用资源",
        status="available",
    )
    maintenance_resource = Resource(
        name="维护中的设备",
        category="设备",
        location="实验楼 B-101",
        capacity=2,
        status="maintenance",
    )
    db_session.add_all([admin, student, other, resource, maintenance_resource])
    db_session.commit()
    for item in (admin, student, other, resource, maintenance_resource):
        db_session.refresh(item)
    return {
        "admin": admin,
        "student": student,
        "other": other,
        "resource": resource,
        "maintenance_resource": maintenance_resource,
    }


def login(client: TestClient, email: str, password: str):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response


@pytest.fixture()
def student_client(make_client, seeded):
    test_client = make_client()
    login(test_client, seeded["student"].email, STUDENT_PASSWORD)
    return test_client


@pytest.fixture()
def admin_client(make_client, seeded):
    test_client = make_client()
    login(test_client, seeded["admin"].email, ADMIN_PASSWORD)
    return test_client


@pytest.fixture()
def other_client(make_client, seeded):
    test_client = make_client()
    login(test_client, seeded["other"].email, STUDENT_PASSWORD)
    return test_client


def future_slot(days: int = 2, hour: int = 9, duration_hours: int = 2):
    start = (datetime.now() + timedelta(days=days)).replace(
        hour=hour, minute=0, second=0, microsecond=0
    )
    return start, start + timedelta(hours=duration_hours)


def booking_payload(resource_id: int, start: datetime, end: datetime, purpose: str = "课程实验"):
    return {
        "resource_id": resource_id,
        "start_time": start.isoformat(timespec="minutes"),
        "end_time": end.isoformat(timespec="minutes"),
        "purpose": purpose,
    }
