"""Trích trường từ chữ OCR của từng loại giấy tờ (mục 6.1).

Các hàm chỉ nhận chữ (không nhận ảnh) để kiểm thử được. Chữ OCR nhiều nhiễu, nên mỗi trường
được nhận diện bằng mẫu chặt (12 số, ngày dd/mm/yyyy, số khung 17 ký tự...) và người dùng luôn
xác nhận trước khi lưu.
"""
from __future__ import annotations

import re
from datetime import date

from .. import normalize as nz
from ..models import LOAI_DAU_KEO, LOAI_RO_MOOC, LOAI_XE_TAI, NOI_CAP_CPC, QT_CAMPUCHIA, QT_VIET_NAM

RE_NGAY = re.compile(r"(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{4})")
_KHMER_SO = str.maketrans("០១២៣៤៥៦៧៨៩", "0123456789")


def so_khmer(text: str) -> str:
    """Đổi chữ số Khmer (០–៩) sang số thường."""
    return text.translate(_KHMER_SO)


def _key(s: str) -> str:
    return nz.bo_dau(s).upper()


def _ngay(s: str) -> date | None:
    m = RE_NGAY.search(s or "")
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def _dong(text: str) -> list[str]:
    return [nz.gon(l) for l in text.splitlines() if nz.gon(l)]


def _sau_nhan(lines: list[str], *tu_khoa: str, dong_sau: bool = False) -> str:
    """Giá trị sau nhãn: phần sau dấu ':' trên cùng dòng, hoặc dòng kế tiếp nếu dong_sau."""
    for i, l in enumerate(lines):
        k = _key(l)
        if any(t in k for t in tu_khoa):
            if dong_sau:
                return lines[i + 1] if i + 1 < len(lines) else ""
            phan = re.split(r"[:;]", l, maxsplit=1)
            return phan[1].strip() if len(phan) > 1 else ""
    return ""


_NGUYEN_AM = set("AEIOUY")
_VIET_TAT = {"TNHH", "MTV", "CP", "XNK", "DNTN", "TM", "DV", "HTX", "SX"}  # tên doanh nghiệp chủ xe


def _chu_hoa(s: str) -> str:
    """Giữ các tiếng in hoa của họ tên; bỏ mẩu nhiễu (không có nguyên âm, một ký tự)."""
    tu = []
    for t in re.split(r"[\s.,;:]+", s):
        if not t or t != t.upper() or not re.fullmatch(r"[A-ZÀ-ỸĐ]{2,8}", t, re.IGNORECASE):
            continue
        if t not in _VIET_TAT and not (_NGUYEN_AM & set(nz.bo_dau(t).upper())):
            continue
        tu.append(t)
    return " ".join(tu)


def _ten_sau_nhan(lines: list[str], *tu_khoa: str, so_dong: int = 3) -> str:
    """Họ tên in hoa ở một trong vài dòng sau nhãn; chọn dòng có tên dài nhất."""
    for i, l in enumerate(lines):
        if any(t in _key(l) for t in tu_khoa):
            ung_vien = [_chu_hoa(x) for x in lines[i + 1:i + 1 + so_dong]]
            ung_vien = [u for u in ung_vien if len(u.split()) >= 2]
            if ung_vien:
                return max(ung_vien, key=len)
    return ""


def _ket_qua(**kw) -> dict:
    return {k: v for k, v in kw.items() if v not in (None, "")}


# ---------------------------------------------------------------------------
# CCCD Việt Nam
# ---------------------------------------------------------------------------
def qr_cccd(qr: str) -> dict:
    """QR mặt sau CCCD gắn chip: số CCCD|số CMND cũ|họ tên|ngày sinh|giới tính|địa chỉ|ngày cấp."""
    p = qr.split("|")
    if len(p) < 7 or not re.fullmatch(r"\d{12}", p[0]):
        return {}

    def d(s):
        return date(int(s[4:8]), int(s[2:4]), int(s[:2])) if re.fullmatch(r"\d{8}", s) else None

    return _ket_qua(so_giay_to=p[0], ho_ten=nz.hoa(p[2]), dia_chi_thuong_tru=nz.gon(p[5]), ngay_cap=d(p[6]))


def cccd_vn(text: str) -> dict:
    """Mặt trước và/hoặc mặt sau CCCD (mẫu 2016, 2021 và thẻ Căn cước 2024)."""
    lines = _dong(text)
    full = "\n".join(lines)
    out: dict = {"quoc_tich": QT_VIET_NAM, "loai_giay_to": "CCCD"}
    m = re.search(r"(?<!\d)(\d{12})(?!\d)", full.replace(" ", ""))
    if m:
        out["so_giay_to"] = m.group(1)
    ten = _ten_sau_nhan(lines, "FULL NAME", "HO VA TEN", "TEN KHAI SINH")
    if ten:
        out["ho_ten"] = ten
    het_han = _ngay(_sau_nhan(lines, "DATE OF EXPIRY", "CO GIA TRI DEN", "GIA TRI DEN")) or _ngay(
        _sau_nhan(lines, "DATE OF EXPIRY", "CO GIA TRI DEN", dong_sau=True))
    if het_han:
        out["ngay_het_han"] = het_han
    cap = None
    for i, l in enumerate(lines):
        k = _key(l)
        if "DATE OF ISSUE" in k or "NAM CAP" in k or "NGAY CAP" in k:
            cap = _ngay(l) or (_ngay(lines[i + 1]) if i + 1 < len(lines) else None)
            if cap:
                break
    if cap:
        out["ngay_cap"] = cap
    dia_chi = _sau_nhan(lines, "PLACE OF RESIDENCE", "NOI THUONG TRU", "NOI CU TRU")
    if not dia_chi or len(dia_chi) < 5:
        dia_chi = _sau_nhan(lines, "PLACE OF RESIDENCE", "NOI THUONG TRU", "NOI CU TRU", dong_sau=True)
    if dia_chi:
        out["dia_chi_thuong_tru"] = re.sub(r"[^\w\s,./-]", "", dia_chi).strip(" ,.-")
    return out


# ---------------------------------------------------------------------------
# MRZ (CMND Campuchia TD1 3 dòng, hộ chiếu TD3 2 dòng)
# ---------------------------------------------------------------------------
def so_kiem_tra(s: str) -> int:
    trong_so = (7, 3, 1)
    tong = 0
    for i, c in enumerate(s):
        if c.isdigit():
            v = int(c)
        elif c.isalpha():
            v = ord(c.upper()) - 55
        else:
            v = 0
        tong += v * trong_so[i % 3]
    return tong % 10


def _mrz_ngay(yymmdd: str, tuong_lai: bool) -> date | None:
    if not re.fullmatch(r"\d{6}", yymmdd):
        return None
    yy, mm, dd = int(yymmdd[:2]), int(yymmdd[2:4]), int(yymmdd[4:])
    nam = 2000 + yy if (tuong_lai or yy <= date.today().year % 100) else 1900 + yy
    try:
        return date(nam, mm, dd)
    except ValueError:
        return None


def tim_dong_mrz(text: str) -> list[str]:
    out = []
    for l in text.splitlines():
        s = re.sub(r"\s", "", l.upper()).replace("«", "<")
        if s.count("<") >= 2 and len(s) >= 25 and re.fullmatch(r"[A-Z0-9<]+", s):
            out.append(s)
    return out


def mrz_td1(lines: list[str]) -> dict:
    """CMND Campuchia: số 9 ký tự sau 'IDKHM', ký tự thứ 10 là chữ số kiểm tra (không lưu)."""
    lines = [l.ljust(30, "<")[:30] for l in lines if l]
    if len(lines) < 3:
        return {}
    l1, l2, l3 = lines[-3:]
    out: dict = {"canh_bao": []}
    so, ks = l1[5:14], l1[14]
    out["so_giay_to"] = so.replace("<", "")
    if not ks.isdigit() or so_kiem_tra(so) != int(ks):
        out["canh_bao"].append("Số CMND sai chữ số kiểm tra MRZ, cần xem lại")
    ngay_sinh, ks_sinh = l2[0:6], l2[6]
    het_han, ks_hh = l2[8:14], l2[14]
    if ks_sinh.isdigit() and so_kiem_tra(ngay_sinh) == int(ks_sinh):
        out["ngay_sinh"] = _mrz_ngay(ngay_sinh, False)
    if ks_hh.isdigit() and so_kiem_tra(het_han) == int(ks_hh):
        out["ngay_het_han"] = _mrz_ngay(het_han, True)
    else:
        out["canh_bao"].append("Ngày hết hạn sai chữ số kiểm tra MRZ, cần xem lại")
    out["gioi_tinh"] = {"M": "Nam", "F": "Nữ"}.get(l2[7], "")
    ho, _, ten = l3.partition("<<")
    out["ho_ten"] = nz.gon(f"{ho.replace('<', ' ')} {ten.replace('<', ' ')}")
    quoc_gia = l1[2:5]
    if quoc_gia == "KHM":
        out.update(quoc_tich=QT_CAMPUCHIA, noi_cap=NOI_CAP_CPC, loai_giay_to="CMND")
    return {k: v for k, v in out.items() if v not in (None, "")}


def cmnd_campuchia(text_mrz: str, text_khmer: str = "") -> dict:
    out = mrz_td1(tim_dong_mrz(text_mrz))
    if not out:
        return {}
    canh_bao = out.setdefault("canh_bao", [])
    # Ngày cấp: dòng hiệu lực "từ … đến …" in bằng số Khmer
    ngay = [d for d in (_ngay(m.group(0)) for m in RE_NGAY.finditer(so_khmer(text_khmer))) if d]
    het_han = out.get("ngay_het_han")
    if ngay and het_han:
        truoc = [d for d in ngay if d < het_han]
        if truoc:
            out["ngay_cap"] = min(truoc)
    if "ngay_cap" not in out and het_han:
        try:
            out["ngay_cap"] = het_han.replace(year=het_han.year - 10)
        except ValueError:
            out["ngay_cap"] = het_han.replace(year=het_han.year - 10, day=28)
        canh_bao.append("Ngày cấp tính bằng ngày hết hạn trừ 10 năm, cần xác nhận")
    return out


# ---------------------------------------------------------------------------
# Đăng ký xe Việt Nam (và sơ mi rơ moóc)
# ---------------------------------------------------------------------------
RE_BIEN_VN = re.compile(r"\b(\d{2}[A-Z]{1,2})\s*[-.]?\s*(\d{3})\s*[.,]?\s*(\d{2})\b")
RE_VIN = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")
_MAU = {"BAC": "Bạc", "TRANG": "Trắng", "XANH": "Xanh dương", "DO": "Đỏ", "VANG": "Vàng", "CAM": "Cam",
        "GHI": "Ghi", "XAM": "Xám", "DEN": "Đen"}


def _so_kg(s: str) -> float | None:
    m = re.search(r"(\d[\d .,]{2,})\s*(KG|K9|KE)?", _key(s))
    if not m:
        return None
    try:
        return nz.parse_so(re.sub(r"[ .,]", "", m.group(1)))
    except ValueError:
        return None


def _gia_tri_sau(l: str, nhan_re: str) -> str:
    """Phần sau nhãn trong một dòng có thể chứa hai nhãn (vd 'Trọng tải: 13470 kg  Số chỗ ngồi: 2')."""
    m = re.search(nhan_re + r"[^:;]*[:;]+\s*(.*)", _key(l))
    return m.groups()[-1] if m else ""


def dang_ky_xe_vn(text: str) -> dict:
    lines = _dong(text)
    full = "\n".join(lines)
    out: dict = {"nuoc_dang_ky": QT_VIET_NAM, "chu_so_huu_quoc_tich": QT_VIET_NAM}
    m = RE_BIEN_VN.search(_key(full))
    if m:
        out["bien_kiem_soat"] = nz.bien_so("".join(m.groups()))
    for l in lines:
        k = _key(l)
        if "ENGINE" in k or "SO MAY" in k:
            v = re.sub(r"[^A-Z0-9]", "", _gia_tri_sau(l, r"(ENGINE|SO MAY)"))
            if len(v) >= 5:
                out.setdefault("so_may", v)
        if "CHASSIS" in k or "SO KHUNG" in k:
            vin = RE_VIN.search(re.sub(r"[^A-Z0-9 ]", "", _gia_tri_sau(l, r"(CHASSIS|SO KHUNG)")).replace(" ", "") + " ")
            v = vin.group(0) if vin else re.sub(r"[^A-Z0-9]", "", _gia_tri_sau(l, r"(CHASSIS|SO KHUNG)"))
            if len(v) >= 5:
                out.setdefault("so_khung", v)
        if "BRAND" in k or "NHAN HIEU" in k:
            v = re.match(r"[A-Z0-9-]+", _gia_tri_sau(l, r"(BRAND|NHAN HIEU)").strip())
            if v:
                out.setdefault("nhan_hieu", v.group(0))
        if "MODEL" in k or "SO LOAI" in k:
            v = re.match(r"[A-Z0-9/-]+", _gia_tri_sau(l, r"(MODEL|SO LOAI)").strip())
            if v:
                out.setdefault("so_loai", v.group(0))
        if "COLOR" in k or "MAU SON" in k:
            v = _gia_tri_sau(l, r"(COLOR|MAU SON)").strip()
            for tu, mau in _MAU.items():
                if v.startswith(tu):
                    out.setdefault("mau_son", mau)
                    break
        if "TYPE" in k or "LOAI XE" in k:
            v = _gia_tri_sau(l, r"(TYPE|LOAI XE)")
            if "DAU KEO" in v:
                out.setdefault("loai", LOAI_DAU_KEO)
            elif "ROMOOC" in v.replace(" ", "") or "RO MOOC" in v:
                out.setdefault("loai", LOAI_RO_MOOC)
            elif "TAI" in v:
                out.setdefault("loai", LOAI_XE_TAI)
        if "GROSS" in k or "TRONG TAI" in k:
            v = _so_kg(_gia_tri_sau(l, r"(GROSS WEIGHT|TRONG TAI)"))
            if v:
                out.setdefault("trong_tai_kg", v)
        if any(t in k for t in ("SEATS", "SEAS)", "CHO NGOI", "CHONGOI")):
            v = re.search(r"\d+", _gia_tri_sau(l, r"(SEATS|SEAS\)|CHO ?NGOI)"))
            if v and int(v.group(0)) < 60:
                out.setdefault("so_cho_ngoi", int(v.group(0)))
        if "TOTAL MASS" in k or "TOAN BO" in k:
            v = _so_kg(_gia_tri_sau(l, r"(TOTAL MASS|TOAN BO)"))
            if v:
                out.setdefault("kl_toan_bo_kg", v)
            # Mẫu đăng ký xe in "KL kéo theo" cùng dòng, sau "KL toàn bộ"
            so = [float(x) for x in re.findall(r"(?<![\d])(\d{4,6})(?![\d])", k)]
            if len(so) >= 2:
                out.setdefault("kl_keo_theo_kg", so[1])
        if "TOWED" in k or "KEO THEO" in k:
            v = _so_kg(_gia_tri_sau(l, r"(TOWED MASS|KEO THEO)"))
            if v:
                out.setdefault("kl_keo_theo_kg", v)
        if "EXPIRY" in k or "GIA TRI DEN" in k:
            d = _ngay(l)
            if d:
                out.setdefault("dang_ky_het_han", d)
    ten = _ten_sau_nhan(lines, "OWNER", "TEN CHU XE", so_dong=2)
    if ten:
        out["chu_so_huu_ten"] = ten
    dc = _sau_nhan(lines, "ADDRESS", "DIA CHI", dong_sau=True)
    if dc:
        out["chu_so_huu_dia_chi"] = re.sub(r"[^\w\s,./-]", "", dc).strip(" ,.-")
    return out


# ---------------------------------------------------------------------------
# Đăng ký xe Campuchia (thẻ song ngữ, chỉ đọc phần tiếng Anh)
# ---------------------------------------------------------------------------
_MAU_EN = {"WHITE": "Trắng", "SILVER": "Bạc", "BLUE": "Xanh dương", "RED": "Đỏ", "YELLOW": "Vàng",
           "ORANGE": "Cam", "GREY": "Ghi", "GRAY": "Xám", "GREEN": "Xanh lá", "BLACK": "Đen"}


def dang_ky_xe_campuchia(text: str) -> dict:
    lines = _dong(text)
    out: dict = {"nuoc_dang_ky": QT_CAMPUCHIA, "chu_so_huu_quoc_tich": QT_CAMPUCHIA, "so_may": "NIL",
                 "so_cho_ngoi": 2, "canh_bao": []}
    for i, l in enumerate(lines):
        k = _key(l)
        gia_tri = _gia_tri_sau(l, r"(PLATE|BRAND|COLOU?R|OWNER NAME|ADDRESS|CHASSIS NO|FRAME NO)")
        if not gia_tri and i + 1 < len(lines):
            gia_tri = _key(lines[i + 1])
        if "PLATE" in k:
            m = re.search(r"\b(\d[A-Z]{1,2})\s*[-.]?\s*(\d{4})\b", gia_tri)
            if m:
                out.setdefault("bien_kiem_soat", m.group(1) + m.group(2))
        elif "BRAND" in k:
            m = re.match(r"[A-Z-]+", gia_tri.strip())
            if m:
                out.setdefault("nhan_hieu", m.group(0))  # "HYUNDAI 11T" -> HYUNDAI
        elif "COLOR" in k or "COLOUR" in k:
            for tu, mau in _MAU_EN.items():
                if tu in gia_tri:
                    out.setdefault("mau_son", mau)
                    break
        elif "OWNER NAME" in k:
            out.setdefault("chu_so_huu_ten", _chu_hoa(gia_tri))
        elif "ADDRESS" in k:
            out.setdefault("chu_so_huu_dia_chi", nz.gon(re.sub(r"[^\w\s,./-]", "", gia_tri)))
        elif "CHASSIS" in k:
            out.setdefault("so_khung", re.sub(r"[^A-Z0-9]", "", gia_tri))
        elif "FRAME" in k:
            out.setdefault("_frame", re.sub(r"[^A-Z0-9]", "", gia_tri))
    frame = out.pop("_frame", None)
    if frame and "so_khung" not in out:
        out["so_khung"] = frame
    elif frame and frame != out.get("so_khung"):
        out["canh_bao"].append(f"Chassis No khác Frame No ({frame}); đã lấy Chassis No")
    out["canh_bao"].append("Loại xe (Type) chỉ có chữ Khmer: chọn Xe tải hoặc Xe đầu kéo")
    return out
