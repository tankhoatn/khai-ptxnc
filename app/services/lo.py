"""Lô khai hằng ngày: tạo lô, nhập dòng (gõ, dán từ Excel, tải file), kiểm tra (mục 6)."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import normalize as nz
from ..models import (
    NOP_LUU_VA_NOP,
    CuaKhau,
    DongLo,
    DongLoHang,
    GiayPhep,
    LoKhai,
    ToKhaiHang,
    TrangThaiDong,
)
from . import to_khai

# Cột nhập của lô. Mỗi dòng file là một tờ khai hàng; dòng để trống CCCD và biển số
# thuộc cùng lượt xe với dòng phía trên (một xe chở nhiều tờ khai hàng).
COT_NHAP = [
    ("so_giay_to_tai_xe", "Số CCCD/Hộ chiếu tài xế"),
    ("bien_kiem_soat", "Biển số xe"),
    ("so_to_khai", "Số tờ khai hàng"),
    ("trong_luong_tren_xe_kg", "Trọng lượng trên xe (kg)"),
    ("ngay_to_khai", "Ngày tờ khai hàng"),
    ("trong_luong_to_khai_kg", "Trọng lượng tờ khai (kg)"),
    ("bien_ro_mooc", "Biển rơ moóc"),
    ("container_1", "Số container 1"),
    ("container_2", "Số container 2"),
    ("loai_container", "Loại container"),
    ("ten_hang", "Tên hàng"),
    ("ghi_chu", "Ghi chú"),
]
TEN_COT = [c for c, _ in COT_NHAP]

_ALIAS = {
    nz.bo_dau(nhan).lower(): ma for ma, nhan in COT_NHAP
} | {
    "cccd": "so_giay_to_tai_xe",
    "so cccd": "so_giay_to_tai_xe",
    "so giay to": "so_giay_to_tai_xe",
    "bien so": "bien_kiem_soat",
    "bien kiem soat": "bien_kiem_soat",
    "so to khai": "so_to_khai",
    "trong luong": "trong_luong_tren_xe_kg",
    "trong luong tren xe": "trong_luong_tren_xe_kg",
    "ngay to khai": "ngay_to_khai",
    "trong luong to khai": "trong_luong_to_khai_kg",
    "ro mooc": "bien_ro_mooc",
}


@dataclass
class KetQuaNhap:
    so_luot: int = 0
    so_to_khai_hang: int = 0
    loi: list[str] = field(default_factory=list)


def ma_lo_moi(db: Session, ngay: date, ck: CuaKhau) -> str:
    dem = db.scalar(select(func.count(LoKhai.id)).where(LoKhai.ngay_khai == ngay)) or 0
    return f"{ngay:%Y%m%d}-{ck.ma_dia_diem_xep_hang}-{dem + 1:02d}"


def tao_lo(db: Session, ngay: date, cua_khau_id: int, nguoi_dung_id: int | None = None,
           che_do_nop: str = NOP_LUU_VA_NOP) -> LoKhai:
    ck = db.get(CuaKhau, cua_khau_id)
    if ck is None:
        raise ValueError("Cửa khẩu không tồn tại")
    gp = db.scalar(select(GiayPhep).where(GiayPhep.mac_dinh.is_(True))) or db.scalar(select(GiayPhep))
    if gp is None:
        raise ValueError("Chưa khai báo giấy phép chung")
    lo = LoKhai(
        ma_lo=ma_lo_moi(db, ngay, ck),
        ngay_khai=ngay,
        cua_khau_id=ck.id,
        giay_phep_id=gp.id,
        nguoi_dung_id=nguoi_dung_id,
        che_do_nop=che_do_nop,
    )
    db.add(lo)
    db.flush()
    return lo


def _ten_cot(header: list[str]) -> list[str | None]:
    out = []
    for h in header:
        key = nz.bo_dau(nz.gon(h)).lower()
        key = key.replace("(kg)", "").strip()
        out.append(_ALIAS.get(key) or _ALIAS.get(nz.bo_dau(nz.gon(h)).lower()))
    return out


def doc_bang(text: str) -> list[dict]:
    """Đọc bảng dán từ Excel (tab) hoặc CSV. Dòng đầu là tiêu đề nếu khớp tên cột."""
    text = text.strip("\n")
    if not text.strip():
        return []
    delim = "\t" if "\t" in text else ("," if text.count(",") >= text.count(";") else ";")
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    cols = _ten_cot(rows[0])
    if sum(c is not None for c in cols) >= 2:
        rows = rows[1:]
    else:
        cols = TEN_COT[: max(len(r) for r in rows)]
    return [
        {c: (r[i] if i < len(r) else "") for i, c in enumerate(cols) if c}
        for r in rows
        if any(cell.strip() for cell in r)
    ]


def doc_excel(data: bytes) -> list[dict]:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    if not rows:
        return []
    cols = _ten_cot([str(c or "") for c in rows[0]])
    out = []
    for r in rows[1:]:
        if not any(v not in (None, "") for v in r):
            continue
        out.append({c: r[i] for i, c in enumerate(cols) if c and i < len(r)})
    return out


def _s(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return nz.gon(str(v))


def nhap_dong(db: Session, lo: LoKhai, bang: list[dict]) -> KetQuaNhap:
    """Thêm các lượt xe vào lô từ bảng đã đọc."""
    kq = KetQuaNhap()
    stt = max((d.stt for d in lo.dong), default=0)
    hien_tai: DongLo | None = None
    for i, r in enumerate(bang, start=1):
        cccd = _s(r.get("so_giay_to_tai_xe"))
        bien = _s(r.get("bien_kiem_soat"))
        if cccd or bien or hien_tai is None:
            stt += 1
            hien_tai = DongLo(
                stt=stt,
                so_giay_to_tai_xe=nz.so_giay_to(cccd),
                bien_kiem_soat=nz.bien_so(bien),
                bien_ro_mooc=nz.bien_so(_s(r.get("bien_ro_mooc"))) or None,
                container_1=nz.so_container(_s(r.get("container_1"))) or None,
                container_2=nz.so_container(_s(r.get("container_2"))) or None,
                loai_container=_s(r.get("loai_container")) or None,
                ten_hang=nz.hoa(_s(r.get("ten_hang"))) or None,
                ghi_chu=_s(r.get("ghi_chu")) or None,
            )
            lo.dong.append(hien_tai)
            kq.so_luot += 1
        so_tk = nz.so_to_khai_hang(r.get("so_to_khai"))
        if not so_tk:
            continue
        try:
            tl_xe = nz.parse_so(r.get("trong_luong_tren_xe_kg"))
            ngay_tk = nz.parse_ngay(r.get("ngay_to_khai"))
            tl_tk = nz.parse_so(r.get("trong_luong_to_khai_kg"))
        except ValueError as exc:
            kq.loi.append(f"Dòng {i}: {exc}")
            tl_xe, ngay_tk, tl_tk = None, None, None
        # Danh mục tờ khai hàng: nhập lần đầu thì lưu, lần sau chỉ cần số tờ khai
        if ngay_tk or tl_tk:
            tk = db.scalar(select(ToKhaiHang).where(ToKhaiHang.so_to_khai == so_tk))
            if tk is None:
                tk = ToKhaiHang(so_to_khai=so_tk)
                db.add(tk)
            if ngay_tk:
                tk.ngay_to_khai = ngay_tk
            if tl_tk:
                tk.trong_luong_kg = tl_tk
            if hien_tai.ten_hang and not tk.ten_hang:
                tk.ten_hang = hien_tai.ten_hang
            db.flush()
        hien_tai.hang.append(
            DongLoHang(stt=len(hien_tai.hang) + 1, so_to_khai=so_tk, trong_luong_tren_xe_kg=tl_xe)
        )
        kq.so_to_khai_hang += 1
    db.flush()
    return kq


def kiem_tra_lo(db: Session, lo: LoKhai) -> dict[str, int]:
    """Chạy mục 5 cho từng dòng chưa khóa. Trả về số dòng theo trạng thái."""
    for d in lo.dong:
        to_khai.danh_gia(db, d)
        db.flush()
    dem: dict[str, int] = {}
    for d in lo.dong:
        dem[d.trang_thai] = dem.get(d.trang_thai, 0) + 1
    return dem


def danh_dau_sua(dong: DongLo) -> None:
    """Dòng bị sửa: bỏ xác nhận cảnh báo và dữ liệu đã chụp, kiểm tra lại."""
    if dong.trang_thai in TrangThaiDong.DA_KHOA:
        raise ValueError("Dòng đã khai hoặc đang khai, không sửa được")
    dong.trang_thai = TrangThaiDong.MOI
    dong.da_xac_nhan_canh_bao = False
    dong.snapshot = None
