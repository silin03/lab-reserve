"""管理员路由：预约审核、资源管理、统计。"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..deps import require_admin
from ..models import Reservation, Resource, User
from ..schemas import (
    ReservationOut,
    ResourceCreate,
    ResourceOut,
    ResourceUpdate,
    ReviewIn,
    StatsOut,
)
from ..services import dashboard_stats, review_reservation

router = APIRouter(prefix="/api/admin", tags=["管理后台"])


@router.get("/reservations", response_model=list[ReservationOut])
def list_reservations(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    query = db.query(Reservation).options(
        joinedload(Reservation.resource), joinedload(Reservation.user)
    )
    if status_filter:
        query = query.filter(Reservation.status == status_filter)
    return query.order_by(Reservation.created_at.desc()).all()


@router.post("/reservations/{reservation_id}/approve", response_model=ReservationOut)
def approve(
    reservation_id: int,
    payload: ReviewIn | None = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    note = payload.note if payload else ""
    return review_reservation(db, admin, reservation_id, "approved", note)


@router.post("/reservations/{reservation_id}/reject", response_model=ReservationOut)
def reject(
    reservation_id: int,
    payload: ReviewIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return review_reservation(db, admin, reservation_id, "rejected", payload.note)


@router.get("/stats", response_model=StatsOut)
def stats(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return dashboard_stats(db)


@router.post("/resources", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
def create_resource(
    payload: ResourceCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    if db.query(Resource).filter(Resource.name == payload.name.strip()).first():
        raise HTTPException(status_code=409, detail="同名资源已存在")
    resource = Resource(**payload.model_dump())
    resource.name = resource.name.strip()
    db.add(resource)
    db.commit()
    db.refresh(resource)
    return resource


@router.patch("/resources/{resource_id}", response_model=ResourceOut)
def update_resource(
    resource_id: int,
    payload: ResourceUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data:
        new_name = data["name"].strip()
        duplicate = (
            db.query(Resource)
            .filter(Resource.name == new_name, Resource.id != resource_id)
            .first()
        )
        if duplicate:
            raise HTTPException(status_code=409, detail="同名资源已存在")
        data["name"] = new_name
    for field, value in data.items():
        setattr(resource, field, value)
    db.commit()
    db.refresh(resource)
    return resource


