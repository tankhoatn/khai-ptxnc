"""Ghép các bước: cắt ảnh → OCR → trích trường, cho từng loại giấy tờ."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import anh, khmer, phan_tich
from .tesseract import doc_chu

LOAI = {
    "cccd_vn": ("Căn cước / CCCD Việt Nam (1–2 mặt)", "tai-xe"),
    "cmnd_cpc": ("CMND Campuchia (mặt sau có MRZ; thêm mặt trước để đọc địa chỉ)", "tai-xe"),
    "dang_ky_xe_vn": ("Đăng ký xe Việt Nam", "phuong-tien"),
    "dang_ky_ro_mooc_vn": ("Đăng ký sơ mi rơ moóc Việt Nam", "phuong-tien"),
    "dang_ky_xe_cpc": ("Đăng ký xe Campuchia", "phuong-tien"),
}
MRZ_KY_TU = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<"


@dataclass
class KetQuaDoc:
    truong: dict = field(default_factory=dict)
    canh_bao: list[str] = field(default_factory=list)
    can_xem_lai: set[str] = field(default_factory=set)
    anh_da_cat: bytes = b""  # các mặt ghép thành một ảnh JPEG nén, dùng đính kèm bước 6
    chu_ocr: str = ""


_HOP_LE = {
    "so_khung": lambda v: bool(re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", v)),
    "so_may": lambda v: len(v) >= 8,
    "so_loai": lambda v: len(v) >= 5,
    "so_giay_to": lambda v: bool(re.fullmatch(r"\d{12}|\d{9}", v)),
}
_TEN = {"ho_ten", "chu_so_huu_ten"}


def _gop(dich: dict, nguon: dict) -> None:
    """Gộp kết quả của nhiều bản ảnh: giữ giá trị hợp lệ, tên thì giữ bản dài hơn."""
    for k, v in nguon.items():
        if v in (None, "", []):
            continue
        if k not in dich:
            dich[k] = v
        elif k in _HOP_LE and not _HOP_LE[k](str(dich[k])) and _HOP_LE[k](str(v)):
            dich[k] = v
        elif k in _TEN and len(str(v)) > len(str(dich[k])):
            dich[k] = v


def doc_giay_to(loai: str, cac_anh: list[bytes]) -> KetQuaDoc:
    if loai not in LOAI:
        raise ValueError("Loại giấy tờ không hỗ trợ")
    kq = KetQuaDoc()
    imgs = [anh.cat_thang(anh.doc_anh(b)) for b in cac_anh]
    kq.anh_da_cat = anh.nen_jpeg(anh.ghep_doc(imgs))
    chu: list[str] = []

    if loai == "cccd_vn":
        for img in imgs:
            qr = anh.doc_qr(img)
            _gop(kq.truong, phan_tich.qr_cccd(qr))
            for bt in anh.bien_the_ocr(img):
                t = doc_chu(bt, "vie")
                chu.append(t)
                _gop(kq.truong, phan_tich.cccd_vn(t))
        kq.truong.setdefault("quoc_tich", "Việt Nam")
    elif loai == "cmnd_cpc":
        text_mrz, text_khm = "", ""
        for img in imgs:
            for bt in anh.bien_the_ocr(img):
                text_mrz += doc_chu(bt, "eng", psm=6, chi_ky_tu=MRZ_KY_TU) + "\n"
                text_khm += doc_chu(bt, "khm") + "\n"
        chu += [text_mrz, text_khm]
        r = phan_tich.cmnd_campuchia(text_mrz, text_khm)
        kq.canh_bao += r.pop("canh_bao", [])
        _gop(kq.truong, r)
        if not r:
            kq.canh_bao.append("Không đọc được 3 dòng MRZ; chụp lại mặt sau rõ hơn hoặc nhập tay")
        dia_chi, thieu = khmer.chuyen_dia_chi(text_khm)
        if dia_chi:
            kq.truong["dia_chi_thuong_tru"] = dia_chi
        kq.can_xem_lai.add("dia_chi_thuong_tru")
        if thieu:
            kq.canh_bao.append("Địa chỉ Khmer có phần chưa khớp danh mục địa danh, cần xem lại")
    else:
        for img in imgs:
            for bt in anh.bien_the_ocr(img):
                t = doc_chu(bt, "vie" if loai != "dang_ky_xe_cpc" else "eng")
                chu.append(t)
                r = (phan_tich.dang_ky_xe_campuchia(t) if loai == "dang_ky_xe_cpc" else phan_tich.dang_ky_xe_vn(t))
                for cb in r.pop("canh_bao", []):
                    if cb not in kq.canh_bao:
                        kq.canh_bao.append(cb)
                _gop(kq.truong, r)
        if loai == "dang_ky_ro_mooc_vn":
            kq.truong["loai"] = "Sơ mi rơ moóc"
        if loai == "dang_ky_xe_cpc":
            kq.can_xem_lai.add("loai")
    kq.chu_ocr = "\n----\n".join(chu)
    return kq
