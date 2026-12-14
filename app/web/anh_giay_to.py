"""Thêm tài xế, xe từ ảnh giấy tờ (mục 6.1): cắt ảnh, đọc chữ trên máy chủ, người dùng xác nhận rồi mới lưu."""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import AnhGiayTo, NguoiDung
from ..ocr.doc import LOAI, doc_giay_to
from ..ocr.tesseract import co_tesseract
from .common import MAX_UPLOAD, flash, nguoi_dung_hien_tai, render
from .danh_muc import DANH_MUC, _ds_ro_mooc

router = APIRouter()
THU_MUC = "anh-giay-to"


@router.get("/anh-giay-to")
def form(request: Request, loai: str = "cccd_vn", quay_ve: str = "", db: Session = Depends(get_db),
         nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    return render(request, "anh_giay_to.html", nd, db, ds_loai=LOAI, loai=loai, quay_ve=quay_ve,
                  co_ocr=co_tesseract())


@router.post("/anh-giay-to")
async def doc(request: Request, loai: str = Form(...), quay_ve: str = Form(""),
              tep: list[UploadFile] = File(...), db: Session = Depends(get_db),
              nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    if loai not in LOAI:
        raise HTTPException(400, "Loại giấy tờ không hỗ trợ")
    goc = get_settings().storage_dir
    du_lieu, duong_dan_goc = [], []
    for t in tep[:3]:
        if not t.filename:
            continue
        b = await t.read()
        if len(b) > MAX_UPLOAD:
            raise HTTPException(400, "Ảnh quá lớn (tối đa 10 MB)")
        du_lieu.append(b)
        rel = Path(THU_MUC) / "goc" / f"{uuid.uuid4().hex}{Path(t.filename).suffix.lower() or '.jpg'}"
        (goc / rel).parent.mkdir(parents=True, exist_ok=True)
        (goc / rel).write_bytes(b)
        duong_dan_goc.append(str(rel))
    if not du_lieu:
        flash(request, "Chưa chọn ảnh", "loi")
        return render(request, "anh_giay_to.html", nd, db, ds_loai=LOAI, loai=loai, quay_ve=quay_ve,
                      co_ocr=co_tesseract())
    try:
        kq = doc_giay_to(loai, du_lieu)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    rel_cat = Path(THU_MUC) / f"{uuid.uuid4().hex}.jpg"
    (goc / rel_cat).write_bytes(kq.anh_da_cat)
    slug = LOAI[loai][1]
    ket_qua = {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in kq.truong.items()}
    anh = AnhGiayTo(doi_tuong=slug, loai_giay_to=loai, anh_goc=duong_dan_goc, anh_da_cat=str(rel_cat),
                    ket_qua_doc={"truong": ket_qua, "canh_bao": kq.canh_bao, "chu": kq.chu_ocr[:20000]})
    db.add(anh)
    db.commit()
    dm = DANH_MUC[slug]
    ten_truong = {t.ten for t in dm.truong}
    gia_tri = {"hoat_dong": True} | {k: v for k, v in kq.truong.items() if k in ten_truong}
    # Ô đọc được nhưng chưa chắc chắn và ô chưa đọc được đều tô vàng để người dùng xem lại
    can_xem = sorted(kq.can_xem_lai | {t.ten for t in dm.truong if t.bat_buoc and t.ten not in gia_tri})
    return render(request, "danh_muc/form.html", nd, db, dm=dm, obj=None, gia_tri=gia_tri, loi=[],
                  ds_ro_mooc=_ds_ro_mooc(db), quay_ve=quay_ve, anh=anh, canh_bao_doc=kq.canh_bao,
                  can_xem_lai=can_xem)


@router.get("/anh-giay-to/{id}/anh")
def xem_anh(id: int, db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    anh = db.get(AnhGiayTo, id)
    if anh is None:
        raise HTTPException(404)
    return FileResponse(get_settings().storage_dir / anh.anh_da_cat)
