"""Danh mục: tài xế, phương tiện, tờ khai hàng, giấy phép, cửa khẩu (mục 3)."""
from __future__ import annotations

from dataclasses import dataclass, field

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import normalize as nz
from ..config import get_settings
from ..db import get_db
from ..models import (
    AnhGiayTo,
    LOAI_GIAY_TO,
    LOAI_PHUONG_TIEN,
    LOAI_RO_MOOC,
    MAU_SON,
    QT_CAMPUCHIA,
    QUOC_TICH,
    CuaKhau,
    GiayPhep,
    NguoiDung,
    NhatKyDanhMuc,
    PhuongTien,
    TaiXe,
    ToKhaiHang,
)
from .common import flash, luu_tep, nguoi_dung_hien_tai, render

router = APIRouter()


@dataclass
class Truong:
    ten: str
    nhan: str
    kieu: str = "text"  # text | date | number | select | bool | ro_mooc
    bat_buoc: bool = False
    lua_chon: list[str] = field(default_factory=list)
    goi_y: str = ""


TRUONG_TAI_XE = [
    Truong("ho_ten", "Họ và tên", bat_buoc=True),
    Truong("quoc_tich", "Quốc tịch", "select", True, QUOC_TICH),
    Truong("loai_giay_to", "Loại giấy tờ", "select", True, LOAI_GIAY_TO),
    Truong("so_giay_to", "Số giấy tờ", bat_buoc=True, goi_y="CCCD Việt Nam 12 số; CMND Campuchia 9 số"),
    Truong("ngay_cap", "Ngày cấp", "date", True),
    Truong("ngay_het_han", "Ngày hết hạn", "date"),
    Truong("noi_cap", "Nơi cấp", goi_y="Để trống: tự điền theo quốc tịch"),
    Truong("dia_chi_thuong_tru", "Địa chỉ thường trú", bat_buoc=True),
    Truong("so_dien_thoai", "Số điện thoại"),
    Truong("hoat_dong", "Đang hoạt động", "bool"),
]

TRUONG_PHUONG_TIEN = [
    Truong("loai", "Loại", "select", True, LOAI_PHUONG_TIEN),
    Truong("bien_kiem_soat", "Biển kiểm soát", bat_buoc=True, goi_y="77H-067.63 tự chuẩn hóa thành 77H06763"),
    Truong("nuoc_dang_ky", "Nước đăng ký", "select", True, QUOC_TICH),
    Truong("nhan_hieu", "Nhãn hiệu", bat_buoc=True),
    Truong("so_loai", "Số loại"),
    Truong("so_may", "Số máy", goi_y="Xe Campuchia không có số máy: để trống, hệ thống ghi NIL"),
    Truong("so_khung", "Số khung", bat_buoc=True),
    Truong("mau_son", "Màu sơn", "select", False, MAU_SON),
    Truong("so_cho_ngoi", "Số chỗ ngồi", "number"),
    Truong("trong_tai_kg", "Trọng tải (kg)", "number"),
    Truong("kl_toan_bo_kg", "KL toàn bộ (kg)", "number"),
    Truong("kl_keo_theo_kg", "KL kéo theo (kg)", "number"),
    Truong("chu_so_huu_ten", "Chủ sở hữu", bat_buoc=True),
    Truong("chu_so_huu_quoc_tich", "Quốc tịch chủ sở hữu", "select", True, QUOC_TICH),
    Truong("chu_so_huu_dia_chi", "Địa chỉ chủ sở hữu", bat_buoc=True),
    Truong("dang_ky_het_han", "Đăng ký có giá trị đến", "date"),
    Truong("ro_mooc_mac_dinh_id", "Rơ moóc mặc định", "ro_mooc"),
    Truong("hoat_dong", "Đang hoạt động", "bool"),
]

TRUONG_TO_KHAI_HANG = [
    Truong("so_to_khai", "Số tờ khai (12 số)", bat_buoc=True),
    Truong("ngay_to_khai", "Ngày tờ khai", "date", True),
    Truong("trong_luong_kg", "Trọng lượng tờ khai (kg)", "number", True),
    Truong("ten_hang", "Tên hàng"),
]

TRUONG_GIAY_PHEP = [
    Truong("so_giay_phep", "Số giấy phép", bat_buoc=True),
    Truong("ngay_cap", "Ngày cấp", "date", True),
    Truong("co_quan_cap", "Cơ quan cấp", bat_buoc=True),
    Truong("loai", "Loại", "select", True, ["Chung", "Riêng"]),
    Truong("thoi_han_co_dinh", "Thời hạn cố định", "date", goi_y="Để trống: tự tính 31/12 của năm khai"),
    Truong("mac_dinh", "Giấy phép mặc định cho lô", "bool"),
]


@dataclass
class DanhMuc:
    slug: str
    tieu_de: str
    model: type
    truong: list[Truong]
    cot: list[tuple[str, str]]
    tim_theo: list[str]
    co_tep: str | None = None  # tên trường tệp đính kèm


DANH_MUC = {
    d.slug: d
    for d in [
        DanhMuc(
            "tai-xe", "Tài xế", TaiXe, TRUONG_TAI_XE,
            [("ho_ten", "Họ tên"), ("so_giay_to", "Số giấy tờ"), ("quoc_tich", "Quốc tịch"),
             ("ngay_cap", "Ngày cấp"), ("ngay_het_han", "Hết hạn")],
            ["ho_ten", "so_giay_to"], "anh_giay_to",
        ),
        DanhMuc(
            "phuong-tien", "Phương tiện", PhuongTien, TRUONG_PHUONG_TIEN,
            [("bien_kiem_soat", "Biển số"), ("loai", "Loại"), ("nuoc_dang_ky", "Nước ĐK"),
             ("nhan_hieu", "Nhãn hiệu"), ("so_khung", "Số khung"), ("so_may", "Số máy"),
             ("chu_so_huu_ten", "Chủ sở hữu")],
            ["bien_kiem_soat", "so_khung", "chu_so_huu_ten"], "anh_dang_ky",
        ),
        DanhMuc(
            "to-khai-hang", "Tờ khai hàng", ToKhaiHang, TRUONG_TO_KHAI_HANG,
            [("so_to_khai", "Số tờ khai"), ("ngay_to_khai", "Ngày"), ("trong_luong_kg", "Trọng lượng (kg)"),
             ("ten_hang", "Tên hàng")],
            ["so_to_khai", "ten_hang"],
        ),
        DanhMuc(
            "giay-phep", "Giấy phép", GiayPhep, TRUONG_GIAY_PHEP,
            [("so_giay_phep", "Số"), ("ngay_cap", "Ngày cấp"), ("co_quan_cap", "Cơ quan cấp"),
             ("loai", "Loại"), ("mac_dinh", "Mặc định")],
            ["so_giay_phep"], "tep_giay_phep",
        ),
    ]
}


def _chuan_hoa(slug: str, data: dict) -> dict:
    """Áp quy tắc mục 5.1 khi lưu danh mục."""
    if slug == "tai-xe":
        data["ho_ten"] = nz.hoa(data["ho_ten"])
        data["quoc_tich"] = nz.quoc_tich(data["quoc_tich"])
        data["so_giay_to"] = nz.so_giay_to(data["so_giay_to"])
        data["noi_cap"] = nz.noi_cap(data.get("noi_cap"), data["quoc_tich"])
        data["dia_chi_thuong_tru"] = nz.gon(data["dia_chi_thuong_tru"])
    elif slug == "phuong-tien":
        data["bien_kiem_soat"] = nz.bien_so(data["bien_kiem_soat"])
        data["nhan_hieu"] = nz.hoa(data["nhan_hieu"])
        data["so_khung"] = nz.so_may_khung(data["so_khung"])
        so_may = nz.so_may_khung(data.get("so_may"))
        if not so_may and data.get("nuoc_dang_ky") == QT_CAMPUCHIA:
            so_may = "NIL"  # đã chốt 14/12: xe Campuchia không có số máy ghi NIL
        data["so_may"] = so_may
        data["chu_so_huu_ten"] = nz.hoa(data["chu_so_huu_ten"])
        data["chu_so_huu_dia_chi"] = nz.gon(data["chu_so_huu_dia_chi"])
        if data.get("loai") == LOAI_RO_MOOC:
            data["ro_mooc_mac_dinh_id"] = None
    elif slug == "to-khai-hang":
        data["so_to_khai"] = nz.so_to_khai_hang(data["so_to_khai"])
        data["ten_hang"] = nz.hoa(data.get("ten_hang")) or None
    return data


def _doc_form(dm: DanhMuc, form) -> tuple[dict, list[str]]:
    data, loi = {}, []
    for t in dm.truong:
        raw = form.get(t.ten)
        if t.kieu == "bool":
            data[t.ten] = raw == "on"
            continue
        raw = nz.gon(raw)
        try:
            if t.kieu == "date":
                v = nz.parse_ngay(raw)
            elif t.kieu == "number":
                v = nz.parse_so(raw)
                if v is not None and t.ten == "so_cho_ngoi":
                    v = int(v)
            elif t.kieu == "ro_mooc":
                v = int(raw) if raw else None
            else:
                v = raw
        except ValueError as exc:
            loi.append(f"{t.nhan}: {exc}")
            v = None
        if t.bat_buoc and v in (None, ""):
            loi.append(f"Thiếu {t.nhan}")
        data[t.ten] = v
    return data, loi


def _ghi_nhat_ky(db: Session, nd: NguoiDung, bang: str, ban_ghi_id: int, hanh_dong: str, thay_doi: dict):
    def _json(v):
        return v.isoformat() if hasattr(v, "isoformat") else v

    db.add(NhatKyDanhMuc(
        nguoi_dung_id=nd.id, bang=bang, ban_ghi_id=ban_ghi_id, hanh_dong=hanh_dong,
        thay_doi={k: _json(v) for k, v in thay_doi.items()},
    ))


def _ds_ro_mooc(db: Session):
    return db.scalars(select(PhuongTien).where(PhuongTien.loai == LOAI_RO_MOOC).order_by(PhuongTien.bien_kiem_soat)).all()


@router.get("/danh-muc/cua-khau")
def ds_cua_khau(request: Request, db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    return render(request, "danh_muc/cua_khau.html", nd, db, ds=db.scalars(select(CuaKhau)).all())


@router.get("/danh-muc/{slug}")
def ds(slug: str, request: Request, q: str = "", db: Session = Depends(get_db),
       nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    dm = DANH_MUC[slug]
    stmt = select(dm.model).order_by(dm.model.id.desc())
    if q:
        like = f"%{nz.gon(q).upper()}%"
        stmt = stmt.where(or_(*[getattr(dm.model, c).ilike(like) for c in dm.tim_theo]))
    rows = db.scalars(stmt.limit(500)).all()
    return render(request, "danh_muc/ds.html", nd, db, dm=dm, rows=rows, q=q)


@router.get("/danh-muc/{slug}/moi")
def moi(slug: str, request: Request, db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    dm = DANH_MUC[slug]
    gia_tri = {"hoat_dong": True}
    for k in ("so_giay_to", "bien_kiem_soat", "so_to_khai"):
        if request.query_params.get(k):
            gia_tri[k] = request.query_params[k]
    return render(request, "danh_muc/form.html", nd, db, dm=dm, obj=None, gia_tri=gia_tri,
                  loi=[], ds_ro_mooc=_ds_ro_mooc(db), quay_ve=request.query_params.get("quay_ve", ""))


@router.get("/danh-muc/{slug}/{id}")
def sua(slug: str, id: int, request: Request, db: Session = Depends(get_db),
        nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    dm = DANH_MUC[slug]
    obj = db.get(dm.model, id)
    gia_tri = {t.ten: getattr(obj, t.ten) for t in dm.truong}
    return render(request, "danh_muc/form.html", nd, db, dm=dm, obj=obj, gia_tri=gia_tri,
                  loi=[], ds_ro_mooc=_ds_ro_mooc(db), quay_ve="")


@router.post("/danh-muc/{slug}/luu")
async def luu(slug: str, request: Request, db: Session = Depends(get_db),
              nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    dm = DANH_MUC[slug]
    form = await request.form()
    id_ = form.get("id")
    obj = db.get(dm.model, int(id_)) if id_ else None
    data, loi = _doc_form(dm, form)
    if not loi:
        data = _chuan_hoa(slug, data)
    tep = form.get("tep")
    if not loi:
        if obj is None:
            obj = dm.model()
            db.add(obj)
        for k, v in data.items():
            setattr(obj, k, v)
        if slug == "giay-phep" and data.get("mac_dinh"):
            for gp in db.scalars(select(GiayPhep).where(GiayPhep.mac_dinh.is_(True))):
                if gp is not obj:
                    gp.mac_dinh = False
        if dm.co_tep and tep is not None and getattr(tep, "filename", ""):
            rel, _, _ = await luu_tep(tep, slug)
            setattr(obj, dm.co_tep, rel)
        anh = db.get(AnhGiayTo, int(form["anh_id"])) if form.get("anh_id") else None
        if anh is not None and anh.doi_tuong == slug and dm.co_tep:
            setattr(obj, dm.co_tep, anh.anh_da_cat)  # ảnh đã cắt dùng đính kèm bước 6
        try:
            db.flush()
            _ghi_nhat_ky(db, nd, dm.model.__tablename__, obj.id, "sua" if id_ else "them", data)
            if anh is not None:
                anh.doi_tuong_id = obj.id
                anh.nguoi_xac_nhan = nd.id
            db.commit()
        except IntegrityError:
            db.rollback()
            loi.append("Bản ghi đã tồn tại (trùng số giấy tờ, biển số hoặc số tờ khai)")
    if loi:
        anh = db.get(AnhGiayTo, int(form["anh_id"])) if form.get("anh_id") else None
        return render(request, "danh_muc/form.html", nd, db, dm=dm, obj=obj if id_ else None,
                      gia_tri=data, loi=loi, ds_ro_mooc=_ds_ro_mooc(db), quay_ve=form.get("quay_ve", ""), anh=anh)
    flash(request, f"Đã lưu {dm.tieu_de.lower()}")
    quay_ve = form.get("quay_ve") or ""
    if quay_ve.startswith("/") and not quay_ve.startswith("//"):
        return RedirectResponse(quay_ve, status_code=303)
    return RedirectResponse(f"/danh-muc/{slug}", status_code=303)


@router.get("/tep/{slug}/{id}")
def xem_tep(slug: str, id: int, db: Session = Depends(get_db), nd: NguoiDung = Depends(nguoi_dung_hien_tai)):
    dm = DANH_MUC[slug]
    obj = db.get(dm.model, id)
    rel = getattr(obj, dm.co_tep or "", None) if obj else None
    if not rel:
        return RedirectResponse(f"/danh-muc/{slug}", status_code=303)
    return FileResponse(get_settings().storage_dir / rel)
