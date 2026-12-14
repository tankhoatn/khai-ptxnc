"""Lô khai hằng ngày (mục 6)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import normalize as nz
from ..db import get_db
from ..models import (
    NOP_LUU_NHAP,
    NOP_LUU_VA_NOP,
    ChungTuDinhKem,
    DongLo,
    DongLoHang,
    LoKhai,
    NguoiDung,
    TrangThaiDong,
)
from ..services import excel
from ..services import lo as lo_sv
from ..services.to_khai import dung_du_lieu_to_khai
from ..robot.chay import bat_dau_lo
from ..models import NhatKyNop, TrangThaiLo
from .common import flash, luu_tep, nguoi_dung_hien_tai, render

router = APIRouter()

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _lo(db: Session, id: int) -> LoKhai:
    lo = db.get(LoKhai, id)
    if lo is None:
        raise HTTPException(404, "Không có lô này")
    return lo


def _dong(lo: LoKhai, dong_id: int) -> DongLo:
    for d in lo.dong:
        if d.id == dong_id:
            return d
    raise HTTPException(404, "Không có dòng này")


@router.get("/")
def trang_chu():
    return RedirectResponse("/lo", status_code=303)


@router.post("/cua-khau-lam-viec")
def chon_cua_khau(request: Request, cua_khau_id: int = Form(...), db: Session = Depends(get_db),
                  nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    nd.cua_khau_id = cua_khau_id
    db.commit()
    return RedirectResponse(request.headers.get("referer") or "/lo", status_code=303)


@router.get("/lo")
def ds_lo(request: Request, db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    rows = db.scalars(select(LoKhai).order_by(LoKhai.ngay_khai.desc(), LoKhai.id.desc()).limit(100)).all()
    return render(request, "lo/ds.html", nd, db, rows=rows, hom_nay=date.today())


@router.get("/lo/mau-nhap.xlsx")
def mau_nhap(nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    return Response(excel.mau_nhap_lo(), media_type=XLSX,
                    headers={"Content-Disposition": 'attachment; filename="mau_nhap_lo.xlsx"'})


@router.post("/lo")
def tao_lo(request: Request, ngay_khai: str = Form(""), luu_nhap: str = Form(""),
           db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    if not nd.cua_khau_id:
        flash(request, "Chọn cửa khẩu làm việc ở đầu trang trước khi tạo lô", "loi")
        return RedirectResponse("/lo", status_code=303)
    ngay = nz.parse_ngay(ngay_khai) or date.today()
    lo = lo_sv.tao_lo(db, ngay, nd.cua_khau_id, nd.id, NOP_LUU_NHAP if luu_nhap else NOP_LUU_VA_NOP)
    db.commit()
    return RedirectResponse(f"/lo/{lo.id}", status_code=303)


@router.get("/lo/{id}")
def xem_lo(id: int, request: Request, db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    dem: dict[str, int] = {}
    for d in lo.dong:
        dem[d.trang_thai] = dem.get(d.trang_thai, 0) + 1
    return render(request, "lo/xem.html", nd, db, lo=lo, dem=dem, cot_nhap=lo_sv.COT_NHAP)


@router.post("/lo/{id}/nhap")
async def nhap(id: int, request: Request, bang: str = Form(""), tep: UploadFile | None = File(None),
               db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    if tep is not None and tep.filename:
        data = await tep.read()
        rows = lo_sv.doc_excel(data) if tep.filename.lower().endswith((".xlsx", ".xlsm")) else lo_sv.doc_bang(data.decode("utf-8-sig"))
    else:
        rows = lo_sv.doc_bang(bang)
    kq = lo_sv.nhap_dong(db, lo, rows)
    lo_sv.kiem_tra_lo(db, lo)
    db.commit()
    msg = f"Đã thêm {kq.so_luot} lượt xe, {kq.so_to_khai_hang} tờ khai hàng"
    if kq.loi:
        msg += ". Lỗi: " + "; ".join(kq.loi[:5])
    flash(request, msg, "loi" if kq.loi else "ok")
    return RedirectResponse(f"/lo/{id}", status_code=303)


@router.post("/lo/{id}/kiem-tra")
def kiem_tra(id: int, request: Request, db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    dem = lo_sv.kiem_tra_lo(db, lo)
    db.commit()
    flash(request, "Đã kiểm tra: " + ", ".join(f"{TrangThaiDong.NHAN[k]} {v}" for k, v in dem.items()))
    return RedirectResponse(f"/lo/{id}", status_code=303)


@router.post("/lo/{id}/xac-nhan-tat-ca")
def xac_nhan_tat_ca(id: int, request: Request, db: Session = Depends(get_db),
                    nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    for d in lo.dong:
        if d.trang_thai == TrangThaiDong.CHO_XAC_NHAN:
            d.da_xac_nhan_canh_bao = True
    lo_sv.kiem_tra_lo(db, lo)
    db.commit()
    return RedirectResponse(f"/lo/{id}", status_code=303)


@router.post("/lo/{id}/chung-tu")
async def chung_tu_lo(id: int, request: Request, tep: UploadFile = File(...), db: Session = Depends(get_db),
                      nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    rel, _, _ = await luu_tep(tep, "chung-tu")
    lo.chung_tu_chung = rel
    lo_sv.kiem_tra_lo(db, lo)
    db.commit()
    flash(request, "Đã gắn chứng từ chung cho cả lô (mục 5.4)")
    return RedirectResponse(f"/lo/{id}", status_code=303)


@router.post("/lo/{id}/khai")
def khai_tu_dong(id: int, request: Request, db: Session = Depends(get_db),
                 nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    if not nd.hq_ten_dang_nhap or not nd.hq_mat_khau_ma_hoa:
        flash(request, "Khai báo tài khoản PTVTXNC ở trang Tài khoản trước khi chạy robot", "loi")
        return RedirectResponse(f"/lo/{id}", status_code=303)
    lo.nguoi_dung_id = nd.id
    so = bat_dau_lo(db, lo)
    db.commit()
    flash(request, f"Đã đưa {so} xe vào hàng đợi khai" if so else "Không có xe nào Sẵn sàng", "ok" if so else "loi")
    return RedirectResponse(f"/lo/{id}", status_code=303)


@router.post("/lo/{id}/tam-dung")
def tam_dung(id: int, request: Request, db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    if lo.trang_thai == TrangThaiLo.DANG_CHAY:
        lo.trang_thai = TrangThaiLo.TAM_DUNG
        lo.ly_do_dung = "Người dùng tạm dừng"
        db.commit()
        flash(request, "Robot sẽ dừng sau khi khai xong xe đang khai")
    return RedirectResponse(f"/lo/{id}", status_code=303)


@router.get("/lo/{id}/bao-cao.xlsx")
def bao_cao(id: int, db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    return Response(excel.bao_cao_lo(lo), media_type=XLSX,
                    headers={"Content-Disposition": f'attachment; filename="bao_cao_{lo.ma_lo}.xlsx"'})


# --- Từng dòng -------------------------------------------------------------
@router.get("/lo/{id}/dong/{dong_id}")
def xem_dong(id: int, dong_id: int, request: Request, db: Session = Depends(get_db),
             nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    d = _dong(lo, dong_id)
    nhat_ky = db.scalars(select(NhatKyNop).where(NhatKyNop.dong_lo_id == d.id).order_by(NhatKyNop.id.desc())).all()
    return render(request, "lo/dong.html", nd, db, lo=lo, d=d, du_lieu=d.snapshot or dung_du_lieu_to_khai(d),
                  nhat_ky=nhat_ky)


@router.post("/lo/{id}/dong/{dong_id}/sua")
async def sua_dong(id: int, dong_id: int, request: Request, db: Session = Depends(get_db),
                   nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    d = _dong(lo, dong_id)
    form = await request.form()
    try:
        lo_sv.danh_dau_sua(d)
    except ValueError as exc:
        flash(request, str(exc), "loi")
        return RedirectResponse(f"/lo/{id}/dong/{dong_id}", status_code=303)
    d.so_giay_to_tai_xe = nz.so_giay_to(form.get("so_giay_to_tai_xe"))
    d.bien_kiem_soat = nz.bien_so(form.get("bien_kiem_soat"))
    d.bien_ro_mooc = nz.bien_so(form.get("bien_ro_mooc")) or None
    d.container_1 = nz.so_container(form.get("container_1")) or None
    d.container_2 = nz.so_container(form.get("container_2")) or None
    d.loai_container = nz.gon(form.get("loai_container")) or None
    d.ten_hang = nz.hoa(form.get("ten_hang")) or None
    d.ghi_chu = nz.gon(form.get("ghi_chu")) or None
    # Bảng tờ khai hàng: các ô hang_so_N, hang_tl_N
    d.hang.clear()
    db.flush()
    stt = 0
    for i in range(1, 21):
        so = nz.so_to_khai_hang(form.get(f"hang_so_{i}"))
        if not so:
            continue
        stt += 1
        try:
            tl = nz.parse_so(form.get(f"hang_tl_{i}"))
        except ValueError:
            tl = None
        d.hang.append(DongLoHang(stt=stt, so_to_khai=so, trong_luong_tren_xe_kg=tl))
    db.flush()
    lo_sv.kiem_tra_lo(db, lo)
    db.commit()
    flash(request, "Đã lưu và kiểm tra lại dòng")
    return RedirectResponse(f"/lo/{id}/dong/{dong_id}", status_code=303)


@router.post("/lo/{id}/dong/{dong_id}/xac-nhan")
def xac_nhan(id: int, dong_id: int, request: Request, db: Session = Depends(get_db),
             nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    d = _dong(lo, dong_id)
    d.da_xac_nhan_canh_bao = True
    lo_sv.kiem_tra_lo(db, lo)
    db.commit()
    return RedirectResponse(request.headers.get("referer") or f"/lo/{id}", status_code=303)


@router.post("/lo/{id}/dong/{dong_id}/chay-lai")
def chay_lai(id: int, dong_id: int, request: Request, db: Session = Depends(get_db),
             nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    d = _dong(lo, dong_id)
    if d.trang_thai in (TrangThaiDong.LOI_DU_LIEU, TrangThaiDong.LOI_HE_THONG, TrangThaiDong.CAN_KIEM_TRA,
                        TrangThaiDong.CHO_THU_LAI):
        d.trang_thai = TrangThaiDong.MOI
        d.so_lan_thu = 0
        d.thu_lai_sau = None
        lo_sv.kiem_tra_lo(db, lo)
        if lo.trang_thai != TrangThaiLo.DANG_CHAY and d.trang_thai == TrangThaiDong.SAN_SANG:
            bat_dau_lo(db, lo)
        db.commit()
        flash(request, f"Dòng {d.stt}: {d.nhan_trang_thai}")
    return RedirectResponse(f"/lo/{id}/dong/{dong_id}", status_code=303)


@router.post("/lo/{id}/dong/{dong_id}/khai-tay")
def khai_tay(id: int, dong_id: int, request: Request, db: Session = Depends(get_db),
             nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    d = _dong(lo, dong_id)
    if d.trang_thai in (TrangThaiDong.DANG_KHAI, TrangThaiDong.DA_NOP_HQ):
        flash(request, "Dòng đã khai hoặc đang khai", "loi")
    else:
        d.trang_thai = TrangThaiDong.KHAI_TAY
        db.commit()
    return RedirectResponse(f"/lo/{id}", status_code=303)


@router.post("/lo/{id}/dong/{dong_id}/xoa")
def xoa_dong(id: int, dong_id: int, request: Request, db: Session = Depends(get_db),
             nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    d = _dong(lo, dong_id)
    if d.trang_thai in TrangThaiDong.DA_KHOA:
        flash(request, "Không xóa được dòng đã khai hoặc đang khai", "loi")
    else:
        lo.dong.remove(d)
        db.commit()
        flash(request, f"Đã xóa dòng {d.stt}")
    return RedirectResponse(f"/lo/{id}", status_code=303)


@router.post("/lo/{id}/dong/{dong_id}/chung-tu")
async def chung_tu_dong(id: int, dong_id: int, request: Request, tep: UploadFile = File(...),
                        db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    d = _dong(lo, dong_id)
    rel, ten, size = await luu_tep(tep, "chung-tu")
    d.chung_tu.append(ChungTuDinhKem(muc="5.4", ten_tep=ten, duong_dan=rel, kich_thuoc=size))
    lo_sv.kiem_tra_lo(db, lo)
    db.commit()
    return RedirectResponse(f"/lo/{id}/dong/{dong_id}", status_code=303)


@router.get("/lo/{id}/dong/{dong_id}/template-hang-hoa.xlsx")
def template_hang_hoa(id: int, dong_id: int, db: Session = Depends(get_db),
                      nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    lo = _lo(db, id)
    d = _dong(lo, dong_id)
    data = excel.template_hang_hoa(d.snapshot or dung_du_lieu_to_khai(d))
    return Response(data, media_type=XLSX, headers={
        "Content-Disposition": f'attachment; filename="template_hang_hoa_{d.bien_kiem_soat}_{d.stt}.xlsx"'})


@router.get("/lo/{id}/anh/{nk_id}")
def anh_man_hinh(id: int, nk_id: int, db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    from pathlib import Path

    from fastapi.responses import FileResponse

    from ..config import get_settings

    nk = db.get(NhatKyNop, nk_id)
    if nk is None or not nk.anh_man_hinh:
        raise HTTPException(404)
    p = Path(nk.anh_man_hinh).resolve()
    goc = get_settings().storage_dir.resolve()
    if goc not in p.parents:
        raise HTTPException(404)
    return FileResponse(p)
