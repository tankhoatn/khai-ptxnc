from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import Depends, HTTPException, Request, UploadFile
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import normalize as nz
from ..config import get_settings
from ..db import get_db
from ..models import CuaKhau, NguoiDung, TrangThaiDong, TrangThaiLo

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.filters["ngay"] = nz.fmt_ngay
templates.env.filters["so"] = lambda v: "" if v is None else f"{v:,.0f}".replace(",", " ")
templates.env.globals["TT_DONG"] = TrangThaiDong
templates.env.globals["TT_LO"] = TrangThaiLo

# Dung lượng tối đa một tệp tải lên (giới hạn thật của PTVTXNC chưa biết)
MAX_UPLOAD = 10 * 1024 * 1024
DUOI_CHO_PHEP = {".jpg", ".jpeg", ".png", ".pdf", ".xlsx", ".xls"}


class CanDangNhap(Exception):
    pass


def nguoi_dung_hien_tai(request: Request, db: Session = Depends(get_db)) -> NguoiDung:
    uid = request.session.get("uid")
    nd = db.get(NguoiDung, uid) if uid else None
    if nd is None or not nd.hoat_dong:
        raise CanDangNhap()
    return nd


def render(request: Request, name: str, nd: NguoiDung | None, db: Session | None = None, **ctx):
    flash = request.session.pop("flash", None)
    cua_khau = db.scalars(select(CuaKhau).order_by(CuaKhau.id)).all() if db is not None else []
    return templates.TemplateResponse(
        request, name, {"nd": nd, "flash": flash, "ds_cua_khau": cua_khau, **ctx}
    )


def flash(request: Request, msg: str, kind: str = "ok") -> None:
    request.session["flash"] = {"msg": msg, "kind": kind}


async def luu_tep(tep: UploadFile, thu_muc: str) -> tuple[str, str, int]:
    """Lưu tệp tải lên vào STORAGE_DIR/thu_muc. Trả về (đường dẫn tương đối, tên gốc, kích thước)."""
    ten = Path(tep.filename or "tep").name
    duoi = Path(ten).suffix.lower()
    if duoi not in DUOI_CHO_PHEP:
        raise HTTPException(400, f"Không nhận tệp {duoi}; chỉ nhận JPG, PNG, PDF")
    data = await tep.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(400, "Tệp quá lớn (tối đa 10 MB)")
    rel = Path(thu_muc) / f"{uuid.uuid4().hex}{duoi}"
    dich = get_settings().storage_dir / rel
    dich.parent.mkdir(parents=True, exist_ok=True)
    dich.write_bytes(data)
    return str(rel), ten, len(data)
