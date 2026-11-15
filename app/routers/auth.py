"""认证相关路由：注册、登录、登出、当前用户。"""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import LoginIn, MessageOut, RegisterIn, UserOut
from ..security import create_session_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["认证"])


def _set_session_cookie(response: Response, user_id: int) -> None:
    response.set_cookie(
        key=config.COOKIE_NAME,
        value=create_session_token(user_id),
        max_age=config.SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
    )


@router.post("/register", response_model=UserOut, status_code=201)
def register(payload: RegisterIn, response: Response, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first() is not None:
        raise HTTPException(status_code=409, detail="该邮箱已注册")
    user = User(
        name=payload.name.strip(),
        email=payload.email,
        password_hash=hash_password(payload.password),
        role="student",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    _set_session_cookie(response, user.id)
    return user


@router.post("/login", response_model=UserOut)
def login(payload: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="邮箱或密码错误")
    _set_session_cookie(response, user.id)
    return user


@router.post("/logout", response_model=MessageOut)
def logout(response: Response):
    response.delete_cookie(config.COOKIE_NAME)
    return {"message": "已退出登录"}


@router.get("/me", response_model=UserOut)
def me(current: User = Depends(get_current_user)):
    return current
