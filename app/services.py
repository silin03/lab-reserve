"""业务规则：预约创建/取消/审核与统计。

把规则集中在服务层，路由只做鉴权与参数传递，便于单元测试和后续替换存储。
"""
from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from . import config
from .models import Reservation, Resource, User
from .schemas import ReservationCreate


class BusinessError(Exception):
    """可预期的业务异常，由全局处理器转换为 JSON 响应。"""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _overlapping_query(db: Session, resource_id: int, start: datetime, end: datetime):
    return db.query(Reservation).filter(
        Reservation.resource_id == resource_id,
        Reservation.status.in_(("pending", "approved")),
        Reservation.start_time < end,
        Reservation.end_time > start,
    )


def create_reservation(db: Session, user: User, payload: ReservationCreate) -> Reservation:
    resource = db.get(Resource, payload.resource_id)
    if resource is None:
        raise BusinessError("资源不存在", 404)
    if resource.status != "available":
        raise BusinessError("该资源当前不可预约（维护或停用中）")

    start, end = payload.start_time, payload.end_time
    if end <= start:
        raise BusinessError("结束时间必须晚于开始时间")
    if start <= datetime.now():
        raise BusinessError("预约开始时间必须晚于当前时间")

    duration = end - start
    if duration < timedelta(minutes=config.RESERVATION_MIN_MINUTES):
        raise BusinessError(f"单次预约不得少于 {config.RESERVATION_MIN_MINUTES} 分钟")
    if duration > timedelta(hours=config.RESERVATION_MAX_HOURS):
        raise BusinessError(f"单次预约不得超过 {config.RESERVATION_MAX_HOURS:g} 小时")

    conflict = _overlapping_query(db, resource.id, start, end).first()
    if conflict is not None:
        raise BusinessError("该时间段已被预约，请选择其他时间", 409)

    active_count = (
        db.query(func.count(Reservation.id))
        .filter(
            Reservation.user_id == user.id,
            Reservation.status.in_(("pending", "approved")),
            Reservation.end_time > datetime.now(),
        )
        .scalar()
    )
    if active_count >= config.RESERVATION_MAX_ACTIVE:
        raise BusinessError(
            f"每位用户最多同时保留 {config.RESERVATION_MAX_ACTIVE} 个有效预约", 409
        )

    reservation = Reservation(
        user_id=user.id,
        resource_id=resource.id,
        start_time=start,
        end_time=end,
        purpose=payload.purpose.strip(),
        status="pending",
    )
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    return reservation


def cancel_reservation(db: Session, user: User, reservation_id: int) -> Reservation:
    reservation = db.get(Reservation, reservation_id)
    if reservation is None:
        raise BusinessError("预约不存在", 404)
    if reservation.user_id != user.id and user.role != "admin":
        raise BusinessError("无权取消他人的预约", 403)
    if reservation.status not in ("pending", "approved"):
        raise BusinessError("当前状态的预约不可取消")
    if reservation.start_time <= datetime.now():
        raise BusinessError("预约已开始或已结束，无法取消")

    reservation.status = "cancelled"
    reservation.cancelled_at = datetime.now()
    db.commit()
    db.refresh(reservation)
    return reservation


def review_reservation(
    db: Session, admin: User, reservation_id: int, action: str, note: str
) -> Reservation:
    reservation = db.get(Reservation, reservation_id)
    if reservation is None:
        raise BusinessError("预约不存在", 404)
    if reservation.status != "pending":
        raise BusinessError("仅待审核的预约可以审核")

    reservation.status = action  # approved / rejected
    reservation.review_note = note.strip()
    reservation.reviewed_by = admin.id
    reservation.reviewed_at = datetime.now()
    db.commit()
    db.refresh(reservation)
    return reservation


def resource_availability(
    db: Session, resource: Resource, day: datetime
) -> list[Reservation]:
    day_start = datetime(day.year, day.month, day.day)
    day_end = day_start + timedelta(days=1)
    return (
        _overlapping_query(db, resource.id, day_start, day_end)
        .order_by(Reservation.start_time)
        .all()
    )


def dashboard_stats(db: Session) -> dict:
    now = datetime.now()
    today_start = datetime(now.year, now.month, now.day)
    today_end = today_start + timedelta(days=1)

    pending_count = (
        db.query(func.count(Reservation.id))
        .filter(Reservation.status == "pending")
        .scalar()
    )
    today_reservations = (
        db.query(func.count(Reservation.id))
        .filter(
            Reservation.status.in_(("pending", "approved")),
            Reservation.start_time >= today_start,
            Reservation.start_time < today_end,
        )
        .scalar()
    )
    total_reservations = db.query(func.count(Reservation.id)).scalar()
    approved = (
        db.query(func.count(Reservation.id))
        .filter(Reservation.status == "approved")
        .scalar()
    )
    rejected = (
        db.query(func.count(Reservation.id))
        .filter(Reservation.status == "rejected")
        .scalar()
    )
    reviewed = approved + rejected
    approval_rate = round(approved * 100.0 / reviewed, 1) if reviewed else 0.0

    top_rows = (
        db.query(Resource.name, func.count(Reservation.id).label("cnt"))
        .join(Reservation, Reservation.resource_id == Resource.id)
        .filter(Reservation.status == "approved")
        .group_by(Resource.id)
        .order_by(func.count(Reservation.id).desc())
        .limit(5)
        .all()
    )

    return {
        "pending_count": pending_count,
        "today_reservations": today_reservations,
        "total_reservations": total_reservations,
        "active_resources": db.query(func.count(Resource.id))
        .filter(Resource.status == "available")
        .scalar(),
        "total_resources": db.query(func.count(Resource.id)).scalar(),
        "approval_rate": approval_rate,
        "top_resources": [{"name": name, "count": count} for name, count in top_rows],
    }
