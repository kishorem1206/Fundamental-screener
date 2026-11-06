"""Accounts and access control. The middleware (app/auth/middleware.py) signs every request in;
routes that need to know who is asking take `user: CurrentUser = Depends(current_user)`."""
from fastapi import HTTPException, Request

from app.auth.core import CurrentUser


def current_user(request: Request) -> CurrentUser:
    user = getattr(request.state, "user", None)
    if user is None:
        raise HTTPException(401, "Sign in first")
    return user


def admin_user(request: Request) -> CurrentUser:
    user = current_user(request)
    if not user.is_admin:
        raise HTTPException(403, "Only an admin can do this")
    return user


__all__ = ["CurrentUser", "admin_user", "current_user"]
