"""预约路由：我的预约、创建、取消。"""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..deps import get_current_user
from ..models import Reservation, User
from ..schemas import ReservationCreate, ReservationOut
from ..services import cancel_reservation, create_reservation

router = APIRouter(prefix="/api/reservations", tags=["预约"])


@router.get("/mine", response_model=list[ReservationOut])
def my_reservations(
    db: Session = Depends(get_db), current: User = Depends(get_current_user)
):
    return (
        db.query(Reservation)
        .options(joinedload(Reservation.resource), joinedload(Reservation.user))
        .filter(Reservation.user_id == current.id)
        .order_by(Reservation.start_time.desc())
        .all()
    )


@router.post("", response_model=ReservationOut, status_code=status.HTTP_201_CREATED)
def create(
    payload: ReservationCreate,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
):
    return create_reservation(db, current, payload)


@router.post("/{reservation_id}/cancel", response_model=ReservationOut)
def cancel(
    reservation_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
):
    return cancel_reservation(db, current, reservation_id)
