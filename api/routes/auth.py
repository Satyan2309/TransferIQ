from __future__ import annotations

import os
import urllib.parse

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from api.services.auth_service import (
    OAUTH_STATE_COOKIE_NAME,
    OAUTH_STATE_TTL_SECONDS,
    _extract_token,
    authenticate_local_user,
    build_google_login_redirect,
    change_user_password,
    clear_session_cookie,
    exchange_google_callback,
    get_current_user,
    get_google_oauth_config,
    is_google_oauth_enabled,
    register_local_user,
    revoke_token,
    set_session_cookie,
    update_user_profile,
)
from api.services.workspace_service import workspace_service


router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Authentication"],
)


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=100)
    role: str = Field("scout", max_length=32)
    preferred_club: str = Field("Global Market", max_length=80)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=100)
    preferred_club: str | None = Field(None, max_length=80)
    role: str | None = Field(None, max_length=32)


class ChangePasswordRequest(BaseModel):
    current_password: str | None = None
    new_password: str = Field(..., min_length=8, max_length=128)


@router.get("/providers")
def auth_providers():
    return {
        "success": True,
        "data": {
            "password": True,
            "google": is_google_oauth_enabled(),
        },
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(request_body: RegisterRequest, response: Response):
    if "@" not in request_body.email or "." not in request_body.email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")

    try:
        user = register_local_user(
            email=request_body.email,
            password=request_body.password,
            full_name=request_body.full_name,
            role=request_body.role,
            preferred_club=request_body.preferred_club,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    set_session_cookie(response, user)
    stats = workspace_service.get_user_summary(user["id"])
    return {"success": True, "data": {"user": user, "stats": stats}}


@router.post("/login")
def login(request_body: LoginRequest, request: Request, response: Response):
    client_ip = request.client.host if request.client else "unknown"
    user = authenticate_local_user(
        email=request_body.email,
        password=request_body.password,
        client_ip=client_ip,
    )
    set_session_cookie(response, user)
    stats = workspace_service.get_user_summary(user["id"])
    return {"success": True, "data": {"user": user, "stats": stats}}


@router.post("/logout")
def logout(request: Request, response: Response):
    token = _extract_token(request)
    if token:
        revoke_token(token)
    clear_session_cookie(response)
    return {"success": True, "message": "Signed out cleanly."}


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    stats = workspace_service.get_user_summary(user["id"])
    return {"success": True, "data": {"user": user, "stats": stats}}


@router.patch("/me")
def patch_me(
    body: UpdateProfileRequest,
    user: dict = Depends(get_current_user),
):
    updated = update_user_profile(
        user_id=user["id"],
        full_name=body.full_name,
        preferred_club=body.preferred_club,
        role=body.role,
    )
    stats = workspace_service.get_user_summary(updated["id"])
    return {"success": True, "data": {"user": updated, "stats": stats}}


@router.post("/change-password")
def change_password(
    body: ChangePasswordRequest,
    user: dict = Depends(get_current_user),
):
    try:
        change_user_password(
            user_id=user["id"],
            new_password=body.new_password,
            current_password=body.current_password,
        )
        return {"success": True, "message": "Password updated."}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/google/login")
def google_login(next_path: str = "/hub"):
    cfg = get_google_oauth_config()
    frontend_url = cfg["frontend_url"]
    if not is_google_oauth_enabled():
        err = urllib.parse.quote(
            "Google OAuth is not configured yet. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env."
        )
        return RedirectResponse(url=f"{frontend_url}/login?error={err}", status_code=302)

    auth_url, signed_state = build_google_login_redirect()
    redirect = RedirectResponse(url=auth_url, status_code=302)
    is_prod = os.getenv("TRANSFERIQ_ENV", "dev").lower() == "production"
    redirect.set_cookie(
        key=OAUTH_STATE_COOKIE_NAME,
        value=signed_state,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        max_age=OAUTH_STATE_TTL_SECONDS,
        path="/",
    )
    return redirect


@router.get("/google/callback")
def google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    cfg = get_google_oauth_config()
    frontend_url = cfg["frontend_url"]

    if error or not code or not state:
        msg = urllib.parse.quote(error or "Google sign-in was cancelled or incomplete.")
        return RedirectResponse(url=f"{frontend_url}/login?error={msg}", status_code=302)

    try:
        state_cookie = request.cookies.get(OAUTH_STATE_COOKIE_NAME)
        user = exchange_google_callback(
            code=code,
            state=state,
            state_cookie=state_cookie,
        )
        redirect = RedirectResponse(url=f"{frontend_url}/hub", status_code=302)
        redirect.delete_cookie(key=OAUTH_STATE_COOKIE_NAME, path="/")
        set_session_cookie(redirect, user)
        return redirect
    except HTTPException as exc:
        msg = urllib.parse.quote(str(exc.detail))
        redirect = RedirectResponse(url=f"{frontend_url}/login?error={msg}", status_code=302)
        redirect.delete_cookie(key=OAUTH_STATE_COOKIE_NAME, path="/")
        return redirect

