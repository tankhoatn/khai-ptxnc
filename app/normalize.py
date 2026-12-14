"""Chuẩn hóa tự động (mục 5.1 đặc tả)."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime

from .models import NOI_CAP_CPC, NOI_CAP_VN, QT_CAMPUCHIA, QT_VIET_NAM

_WS = re.compile(r"\s+")


def gon(value: str | None) -> str:
    """Cắt khoảng trắng đầu cuối, gộp nhiều khoảng trắng thành một."""
    if value is None:
        return ""
    return _WS.sub(" ", str(value)).strip()


def hoa(value: str | None) -> str:
    return gon(value).upper()


def bo_dau(value: str) -> str:
    """Bỏ dấu tiếng Việt: 'CK Phước Tân' -> 'CK Phuoc Tan'."""
    value = value.replace("Đ", "D").replace("đ", "d")
    nfkd = unicodedata.normalize("NFKD", value)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def bien_so(value: str | None) -> str:
    """Biển kiểm soát: bỏ gạch, chấm, khoảng trắng, hậu tố (V). 77H-067.63 -> 77H06763."""
    v = hoa(value)
    v = re.sub(r"\(V\)$", "", v).strip()
    return re.sub(r"[^0-9A-Z]", "", bo_dau(v))


def so_giay_to(value: str | None) -> str:
    """Số giấy tờ tài xế: chỉ giữ chữ và số."""
    return re.sub(r"[^0-9A-Z]", "", hoa(value))


_NIL = {"NIL", "NILL", "N/A", "NA", "KHONG", "KHÔNG CÓ", "KHONG CO", "-"}


def so_may_khung(value: str | None) -> str:
    """Số máy, số khung: viết hoa, bỏ khoảng trắng; NILL, N/A... quy về NIL."""
    v = hoa(value)
    if v in _NIL:
        return "NIL"
    return v.replace(" ", "")


def so_container(value: str | None) -> str:
    return re.sub(r"[^0-9A-Z]", "", hoa(value))


def so_to_khai_hang(value) -> str:
    """Số tờ khai hàng VNACCS: chỉ giữ chữ số (giữ số 0 đầu)."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return re.sub(r"\D", "", str(value))


_QT = {
    "VN": QT_VIET_NAM,
    "VIET NAM": QT_VIET_NAM,
    "VIETNAM": QT_VIET_NAM,
    "VNM": QT_VIET_NAM,
    "KHM": QT_CAMPUCHIA,
    "CPC": QT_CAMPUCHIA,
    "CAMPUCHIA": QT_CAMPUCHIA,
    "CAMBODIA": QT_CAMPUCHIA,
    "VUONG QUOC CAMPUCHIA": QT_CAMPUCHIA,
}


def quoc_tich(value: str | None) -> str:
    v = gon(value)
    if not v:
        return ""
    return _QT.get(bo_dau(v).upper(), v)


def noi_cap(value: str | None, quoc_tich_: str | None = None) -> str:
    """'CAMBODIA', 'CAMPUCHIA', 'Cambodia' quy về một giá trị."""
    v = gon(value)
    key = bo_dau(v).upper()
    if key in {"CAMBODIA", "CAMPUCHIA", "KHM", "VUONG QUOC CAMPUCHIA"}:
        return NOI_CAP_CPC
    if not v:
        if quoc_tich_ == QT_CAMPUCHIA:
            return NOI_CAP_CPC
        if quoc_tich_ == QT_VIET_NAM:
            return NOI_CAP_VN
    return v


def ten_dia_diem(value: str | None) -> str:
    """Tên địa điểm xếp hàng: in hoa, không dấu, một khoảng trắng."""
    return bo_dau(hoa(value))


def parse_ngay(value) -> date | None:
    """Nhận dd/mm/yyyy, yyyy-mm-dd, datetime hoặc date."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = gon(str(value))
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Ngày không đúng định dạng dd/mm/yyyy: {value!r}")


def fmt_ngay(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else ""


def parse_so(value) -> float | None:
    """Số kiểu Việt Nam: '25 000', '25.000', '25,5' -> float."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = gon(str(value)).replace(" ", "").replace(" ", "")
    s = re.sub(r"(?i)kg$", "", s)
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", s):  # 25.000 -> 25000
        s = s.replace(".", "")
    elif re.fullmatch(r"\d{1,3}(,\d{3})+", s):  # 25,000 -> 25000
        s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError as exc:
        raise ValueError(f"Không phải số: {value!r}") from exc
