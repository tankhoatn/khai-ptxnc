"""Ứng dụng web. Chạy: uvicorn app.main:app"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .config import get_settings
from .web import anh_giay_to, danh_muc, lo, tai_khoan
from .web.common import CanDangNhap


def create_app() -> FastAPI:
    app = FastAPI(title="Khai tờ khai PTXNC", docs_url=None, redoc_url=None)
    app.add_middleware(
        SessionMiddleware,
        secret_key=get_settings().session_secret,
        session_cookie="ptxnc_session",
        max_age=12 * 3600,
        same_site="lax",
        https_only=False,  # bật True khi chạy sau HTTPS
    )
    app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")

    @app.exception_handler(CanDangNhap)
    async def _can_dang_nhap(request: Request, exc: CanDangNhap):
        return RedirectResponse("/dang-nhap", status_code=303)

    app.include_router(tai_khoan.router)
    app.include_router(lo.router)
    app.include_router(danh_muc.router)
    app.include_router(anh_giay_to.router)
    return app


app = create_app()
