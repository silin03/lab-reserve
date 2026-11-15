"""初始化演示数据：python -m app.seed

脚本可重复执行；已有数据时不会重复写入。
演示账号仅用于本地验收，请勿用于真实环境。
"""
from datetime import datetime, timedelta

from .db import SessionLocal, init_db
from .models import Reservation, Resource, User
from .security import hash_password


def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            print("数据库已有数据，跳过初始化。")
            return

        admin = User(
            name="实验室管理员",
            email="admin@lab.local",
            password_hash=hash_password("Admin123!"),
            role="admin",
        )
        student = User(
            name="林小满",
            email="student@lab.local",
            password_hash=hash_password("Student123!"),
            role="student",
        )
        student2 = User(
            name="陈知行",
            email="student2@lab.local",
            password_hash=hash_password("Student123!"),
            role="student",
        )
        db.add_all([admin, student, student2])
        db.flush()

        resources = [
            Resource(
                name="光学实验台 A-201",
                category="工位",
                location="实验楼 A 座 201",
                capacity=8,
                description="配有光学平台、激光器与基础测量工具，适合光学课程实验。",
                status="available",
            ),
            Resource(
                name="嵌入式开发台 B-105",
                category="工位",
                location="实验楼 B 座 105",
                capacity=12,
                description="示波器、逻辑分析仪、焊接台，支持单片机与嵌入式课程项目。",
                status="available",
            ),
            Resource(
                name="高性能计算节点 C-301",
                category="设备",
                location="信息楼 C 座 301",
                capacity=4,
                description="双卡 GPU 工作站，用于模型训练与数据分析任务。",
                status="available",
            ),
            Resource(
                name="创新工坊 D-102",
                category="场地",
                location="创新创业中心 D 座 102",
                capacity=16,
                description="开放讨论区，可进行小组研讨、项目路演与原型制作。",
                status="available",
            ),
            Resource(
                name="精密仪器室 E-204",
                category="设备",
                location="实验楼 E 座 204",
                capacity=2,
                description="高精度测量仪器，当前处于维护状态，暂不开放预约。",
                status="maintenance",
            ),
        ]
        db.add_all(resources)
        db.flush()

        now = datetime.now().replace(minute=0, second=0, microsecond=0)
        today_start = now + timedelta(hours=2)
        tomorrow = (now + timedelta(days=1)).replace(hour=10)
        approved_slot = (now + timedelta(days=1)).replace(hour=14)

        db.add_all(
            [
                Reservation(
                    user_id=student.id,
                    resource_id=resources[0].id,
                    start_time=tomorrow,
                    end_time=tomorrow + timedelta(hours=2),
                    purpose="光学干涉实验预习",
                    status="pending",
                ),
                Reservation(
                    user_id=student2.id,
                    resource_id=resources[1].id,
                    start_time=approved_slot,
                    end_time=approved_slot + timedelta(hours=2),
                    purpose="嵌入式课程设计联调",
                    status="approved",
                    reviewed_by=admin.id,
                    reviewed_at=datetime.now(),
                    review_note="已确认设备可用",
                ),
                Reservation(
                    user_id=student.id,
                    resource_id=resources[2].id,
                    start_time=today_start,
                    end_time=today_start + timedelta(hours=1),
                    purpose="课程项目数据分析",
                    status="pending",
                ),
            ]
        )
        db.commit()
        print("演示数据初始化完成。")
        print("学生账号：student@lab.local / Student123!")
        print("管理员账号：admin@lab.local / Admin123!")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
