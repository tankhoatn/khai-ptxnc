"""Đăng nhập website và khai báo tài khoản PTVTXNC (mục 2, 9)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import normalize as nz
from ..db import get_db
from ..models import NguoiDung
from ..security import bam_mat_khau, kiem_mat_khau, ma_hoa
from .common import flash, nguoi_dung_hien_tai, render

router = APIRouter()


@router.get("/dang-nhap")
def form_dang_nhap(request: Request):
    return render(request, "dang_nhap.html", None, loi=None)


@router.post("/dang-nhap")
def dang_nhap(request: Request, ten_dang_nhap: str = Form(...), mat_khau: str = Form(...),
              db: Session = Depends(get_db)):
    nd = db.scalar(select(NguoiDung).where(NguoiDung.ten_dang_nhap == nz.gon(ten_dang_nhap)))
    if nd is None or not nd.hoat_dong or not kiem_mat_khau(mat_khau, nd.mat_khau_bam):
        return render(request, "dang_nhap.html", None, loi="Sai tên đăng nhập hoặc mật khẩu")
    request.session.clear()
    request.session["uid"] = nd.id
    return RedirectResponse("/lo", status_code=303)


@router.post("/dang-xuat")
def dang_xuat(request: Request):
    request.session.clear()
    return RedirectResponse("/dang-nhap", status_code=303)


@router.get("/tai-khoan")
def tai_khoan(request: Request, db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    return render(request, "tai_khoan.html", nd, db)


@router.post("/tai-khoan/hai-quan")
def luu_tai_khoan_hq(request: Request, hq_ten_dang_nhap: str = Form(""), hq_mat_khau: str = Form(""),
                     ho_ten: str = Form(""), so_dien_thoai: str = Form(""),
                     db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    nd.ho_ten = nz.gon(ho_ten)
    nd.so_dien_thoai = nz.gon(so_dien_thoai) or None
    nd.hq_ten_dang_nhap = nz.gon(hq_ten_dang_nhap) or None
    if hq_mat_khau:  # để trống = giữ mật khẩu cũ
        nd.hq_mat_khau_ma_hoa = ma_hoa(hq_mat_khau)
    db.commit()
    flash(request, "Đã lưu tài khoản Hải quan")
    return RedirectResponse("/tai-khoan", status_code=303)


@router.post("/tai-khoan/doi-mat-khau")
def doi_mat_khau(request: Request, mat_khau_cu: str = Form(...), mat_khau_moi: str = Form(...),
                 db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    if not kiem_mat_khau(mat_khau_cu, nd.mat_khau_bam):
        flash(request, "Mật khẩu cũ không đúng", "loi")
    elif len(mat_khau_moi) < 8:
        flash(request, "Mật khẩu mới tối thiểu 8 ký tự", "loi")
    else:
        nd.mat_khau_bam = bam_mat_khau(mat_khau_moi)
        db.commit()
        flash(request, "Đã đổi mật khẩu")
    return RedirectResponse("/tai-khoan", status_code=303)
