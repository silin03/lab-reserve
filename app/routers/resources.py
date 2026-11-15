"""资源查询路由（所有登录用户可见）。"""
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Resource, User
from ..schemas import AvailabilitySlot, ResourceOut
from ..services import resource_availability

router = APIRouter(prefix="/api/resources", tags=["资源"])


@router.get("", response_model=list[ResourceOut])
def list_resources(
    status: str | None = Query(default=None),
    category: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=50),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(Resource)
    if status:
        query = query.filter(Resource.status == status)
    if category:
        query = query.filter(Resource.category == category)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(Resource.name.like(like) | Resource.location.like(like))
    return query.order_by(Resource.category, Resource.name).all()


@router.get("/{resource_id}", response_model=ResourceOut)
def get_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    return resource


@router.get("/{resource_id}/availability", response_model=list[AvailabilitySlot])
def get_availability(
    resource_id: int,
    day: date = Query(alias="date"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    bookings = resource_availability(db, resource, datetime(day.year, day.month, day.day))
    return [
        AvailabilitySlot(
            start_time=item.start_time, end_time=item.end_time, status=item.status
        )
        for item in bookings
    ]
