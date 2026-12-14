"""Tra danh mục, dựng dữ liệu tờ khai 6 bước, kiểm tra K01–K22 (mục 4, 5 đặc tả)."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import normalize as nz
from ..models import (
    LOAI_DAU_KEO,
    LOAI_RO_MOOC,
    LOAI_XE_TAI,
    LOAI_HINH_TNTX,
    LOAI_HINH_TXTN,
    MUC_DICH_MAC_DINH,
    QT_CAMPUCHIA,
    QT_VIET_NAM,
    TEN_LOAI_HINH,
    THOI_HAN_CHO_PHEP,
    DongLo,
    DongLoHang,
    LoKhai,
    PhuongTien,
    TaiXe,
    ToKhaiHang,
    TrangThaiDong,
)

CHAN = "chan"
CANH_BAO = "canh_bao"


@dataclass
class LoiKiemTra:
    ma: str
    muc: str  # chan | canh_bao
    truong: str
    thong_bao: str

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------------------
# Tra danh mục
# ---------------------------------------------------------------------------
def tim_tai_xe(db: Session, so: str) -> TaiXe | None:
    so = nz.so_giay_to(so)
    if not so:
        return None
    rows = db.scalars(select(TaiXe).where(TaiXe.so_giay_to == so, TaiXe.hoat_dong.is_(True))).all()
    return rows[0] if len(rows) == 1 else (rows[0] if rows else None)


def tim_xe(db: Session, bien: str) -> PhuongTien | None:
    bien = nz.bien_so(bien)
    if not bien:
        return None
    return db.scalar(select(PhuongTien).where(PhuongTien.bien_kiem_soat == bien))


def suy_loai_hinh(nuoc_dang_ky: str | None) -> str | None:
    """K09: xe Campuchia -> TNTX, xe Việt Nam -> TXTN."""
    if nuoc_dang_ky == QT_CAMPUCHIA:
        return LOAI_HINH_TNTX
    if nuoc_dang_ky == QT_VIET_NAM:
        return LOAI_HINH_TXTN
    return None


def tra_danh_muc(db: Session, dong: DongLo) -> None:
    """Điền các trường hệ thống tự lấy cho dòng lô."""
    lo = dong.lo
    dong.so_giay_to_tai_xe = nz.so_giay_to(dong.so_giay_to_tai_xe)
    dong.bien_kiem_soat = nz.bien_so(dong.bien_kiem_soat)
    dong.bien_ro_mooc = nz.bien_so(dong.bien_ro_mooc) or None
    dong.container_1 = nz.so_container(dong.container_1) or None
    dong.container_2 = nz.so_container(dong.container_2) or None

    tx = tim_tai_xe(db, dong.so_giay_to_tai_xe)
    dong.tai_xe_id = tx.id if tx else None
    dong.tai_xe = tx

    xe = tim_xe(db, dong.bien_kiem_soat)
    dong.xe_id = xe.id if xe else None
    dong.xe = xe
    dong.loai_hinh = suy_loai_hinh(xe.nuoc_dang_ky) if xe else None

    ro_mooc = None
    if dong.bien_ro_mooc:
        ro_mooc = tim_xe(db, dong.bien_ro_mooc)
    elif xe is not None and xe.ro_mooc_mac_dinh_id:
        ro_mooc = xe.ro_mooc_mac_dinh
    dong.ro_mooc_id = ro_mooc.id if ro_mooc else None
    dong.ro_mooc = ro_mooc

    dong.ngay_hang_den_du_kien = dong.ngay_hang_den_du_kien or lo.ngay_khai
    dong.ngay_tai_nhap_xuat = dong.ngay_tai_nhap_xuat or lo.ngay_khai

    for h in dong.hang:
        h.so_to_khai = nz.so_to_khai_hang(h.so_to_khai)
        tk = db.scalar(select(ToKhaiHang).where(ToKhaiHang.so_to_khai == h.so_to_khai))
        h.to_khai_hang_id = tk.id if tk else None
        h.to_khai_hang = tk

    tong = [h.trong_luong_tren_xe_kg for h in dong.hang if h.trong_luong_tren_xe_kg]
    dong.khoi_luong_kg = sum(tong) if tong else None  # K21: 5.5 = tổng bảng 5.4


# ---------------------------------------------------------------------------
# Dựng dữ liệu form 6 bước (mục 4)
# ---------------------------------------------------------------------------
def dung_du_lieu_to_khai(dong: DongLo) -> dict:
    """Giá trị điền vào từng ô của form PTVTXNC. Robot chỉ dùng dữ liệu này."""
    lo: LoKhai = dong.lo
    ck = lo.cua_khau
    gp = lo.giay_phep
    tx = dong.tai_xe
    xe = dong.xe
    rm = dong.ro_mooc
    f = nz.fmt_ngay

    hang = []
    for i, h in enumerate(dong.hang, start=1):
        tk = h.to_khai_hang
        hang.append(
            {
                "stt": i,
                "so_to_khai": h.so_to_khai,
                "ngay_to_khai": f(tk.ngay_to_khai) if tk else "",
                "trong_luong_to_khai_kg": tk.trong_luong_kg if tk else None,
                "trong_luong_tren_xe_kg": h.trong_luong_tren_xe_kg,
                "ghi_chu": h.ghi_chu or "",
            }
        )

    return {
        "buoc_1": {
            "loai_hinh": TEN_LOAI_HINH.get(dong.loai_hinh or "", ""),
            "ma_loai_hinh": dong.loai_hinh or "",
            "ngay_to_khai": f(lo.ngay_khai),
            "cua_khau": ck.don_vi_hai_quan,
            "dang_ky_di_nhieu_lan": "Không",
            "muc_dich_xnc": MUC_DICH_MAC_DINH,
            "ngay_tai_nhap_xuat": f(dong.ngay_tai_nhap_xuat),
            "thoi_han_cho_phep": THOI_HAN_CHO_PHEP,
            "ghi_chu": dong.ghi_chu or "",
        },
        "buoc_2": {
            "ho_ten": tx.ho_ten if tx else "",
            "quoc_tich": tx.quoc_tich if tx else "",
            "so_giay_to": tx.so_giay_to if tx else dong.so_giay_to_tai_xe,
            "ngay_cap": f(tx.ngay_cap) if tx else "",
            "noi_cap": tx.noi_cap if tx else "",
            "dia_chi_thuong_tru": tx.dia_chi_thuong_tru if tx else "",
        },
        "buoc_3": {
            "nuoc_dang_ky": (xe.nuoc_dang_ky or "") if xe else "",
            "bien_kiem_soat": xe.bien_kiem_soat if xe else dong.bien_kiem_soat,
            "so_khung": xe.so_khung if xe else "",
            "so_may": xe.so_may if xe else "",
            "loai_phuong_tien": xe.loai if xe else "",
            "nhan_hieu": xe.nhan_hieu if xe else "",
            "mau_son": xe.mau_son if xe else "",
            "so_cho_ngoi": xe.so_cho_ngoi if xe else None,
            "chu_so_huu_ten": xe.chu_so_huu_ten if xe else "",
            "chu_so_huu_quoc_tich": xe.chu_so_huu_quoc_tich if xe else "",
            "chu_so_huu_dia_chi": xe.chu_so_huu_dia_chi if xe else "",
            "bien_ro_mooc": rm.bien_kiem_soat if rm else "",
            "so_khung_ro_mooc": rm.so_khung if rm else "",
            "loai_container": dong.loai_container or "",
            "container_1": dong.container_1 or "",
            "container_2": dong.container_2 or "",
        },
        "buoc_4": {
            "so_giay_phep": gp.so_giay_phep,
            "ngay_cap": f(gp.ngay_cap),
            "co_quan_cap": gp.co_quan_cap,
            "pham_vi_hoat_dong": ck.pham_vi_hoat_dong,
            "thoi_han": f(gp.thoi_han(lo.ngay_khai)),
        },
        "buoc_5": {
            "ngay_hang_den_du_kien": f(dong.ngay_hang_den_du_kien),
            "ma_dia_diem_xep_hang": ck.ma_dia_diem_xep_hang,
            "ten_dia_diem_xep_hang": ck.ten_dia_diem_xep_hang,
            "hang_hoa": hang,
            "tong_trong_luong_kg": dong.khoi_luong_kg,
            "ten_hang": dong.ten_hang or "",
        },
        "buoc_6": {
            "5.1": [tx.anh_giay_to] if tx and tx.anh_giay_to else [],
            "5.2": [p for p in [xe.anh_dang_ky if xe else None, rm.anh_dang_ky if rm else None] if p],
            "5.3": [gp.tep_giay_phep] if gp.tep_giay_phep else [],
            "5.4": [c.duong_dan for c in dong.chung_tu if c.muc == "5.4"]
            + ([lo.chung_tu_chung] if lo.chung_tu_chung else []),
        },
    }


# Trường bắt buộc (dấu * trên form) — K01
BAT_BUOC = {
    "buoc_1": ["loai_hinh", "ngay_to_khai", "cua_khau"],
    "buoc_2": ["ho_ten", "quoc_tich", "so_giay_to", "ngay_cap", "noi_cap"],
    "buoc_3": ["nuoc_dang_ky", "bien_kiem_soat", "so_khung", "so_may"],
    "buoc_4": ["ngay_cap", "co_quan_cap", "pham_vi_hoat_dong", "thoi_han"],
    "buoc_5": ["ngay_hang_den_du_kien", "ma_dia_diem_xep_hang", "ten_dia_diem_xep_hang", "tong_trong_luong_kg"],
}

NHAN_TRUONG = {
    "loai_hinh": "Loại hình",
    "ngay_to_khai": "Ngày tờ khai",
    "cua_khau": "Cửa khẩu",
    "ho_ten": "Họ và tên",
    "quoc_tich": "Quốc tịch",
    "so_giay_to": "Số hộ chiếu/GTH/CCCD",
    "ngay_cap": "Ngày cấp",
    "noi_cap": "Nơi cấp",
    "nuoc_dang_ky": "Nước đăng ký",
    "bien_kiem_soat": "Biển kiểm soát",
    "so_khung": "Số khung",
    "so_may": "Số máy",
    "co_quan_cap": "Cơ quan cấp",
    "pham_vi_hoat_dong": "Phạm vi hoạt động",
    "thoi_han": "Thời hạn giấy phép",
    "ngay_hang_den_du_kien": "Ngày hàng đến dự kiến",
    "ma_dia_diem_xep_hang": "Mã địa điểm xếp hàng",
    "ten_dia_diem_xep_hang": "Tên địa điểm xếp hàng",
    "tong_trong_luong_kg": "Tổng trọng lượng hàng (kg)",
}

RE_BIEN_VN = re.compile(r"^\d{2}[A-Z]{1,2}\d{4,5}$")
RE_BIEN_CPC = re.compile(r"^\d[A-Z]{1,2}\d{4}$")
RE_CONTAINER = re.compile(r"^[A-Z]{4}\d{7}$")


def iso6346_hop_le(so: str) -> bool:
    """Kiểm tra chữ số kiểm tra container theo ISO 6346."""
    if not RE_CONTAINER.match(so):
        return False
    gia_tri = {}
    v = 10
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        if v % 11 == 0:
            v += 1
        gia_tri[ch] = v
        v += 1
    tong = 0
    for i, ch in enumerate(so[:10]):
        n = int(ch) if ch.isdigit() else gia_tri[ch]
        tong += n * (2**i)
    return (tong % 11) % 10 == int(so[10])


def _so_tk_cua(dong: DongLo) -> tuple[str, ...]:
    return tuple(sorted(h.so_to_khai for h in dong.hang))


# ---------------------------------------------------------------------------
# Kiểm tra (mục 5.2, 5.3)
# ---------------------------------------------------------------------------
def kiem_tra(db: Session, dong: DongLo) -> list[LoiKiemTra]:
    lo = dong.lo
    ngay = lo.ngay_khai
    loi: list[LoiKiemTra] = []

    def them(ma, muc, truong, tb):
        loi.append(LoiKiemTra(ma, muc, truong, tb))

    tx, xe, rm = dong.tai_xe, dong.xe, dong.ro_mooc

    # Danh mục
    if not dong.so_giay_to_tai_xe:
        them("K01", CHAN, "so_giay_to_tai_xe", "Chưa nhập số CCCD/hộ chiếu tài xế")
    elif tx is None:
        them("K01", CHAN, "so_giay_to_tai_xe", f"Tài xế {dong.so_giay_to_tai_xe} chưa có trong danh mục")
    if not dong.bien_kiem_soat:
        them("K01", CHAN, "bien_kiem_soat", "Chưa nhập biển kiểm soát")
    elif xe is None:
        them("K01", CHAN, "bien_kiem_soat", f"Xe {dong.bien_kiem_soat} chưa có trong danh mục")
    elif xe.loai == LOAI_RO_MOOC:
        them("K01", CHAN, "bien_kiem_soat", "Biển này là sơ mi rơ moóc, cần biển xe kéo")
    if dong.bien_ro_mooc and rm is None:
        them("K01", CHAN, "bien_ro_mooc", f"Rơ moóc {dong.bien_ro_mooc} chưa có trong danh mục")
    if not dong.hang:
        them("K01", CHAN, "hang", "Chưa nhập số tờ khai hàng")

    payload = dung_du_lieu_to_khai(dong)

    # K01: trường bắt buộc trên form
    for buoc, truongs in BAT_BUOC.items():
        for t in truongs:
            v = payload[buoc].get(t)
            if v in (None, "", 0):
                # Tránh báo trùng khi đã báo thiếu tài xế/xe ở trên
                if buoc == "buoc_2" and tx is None:
                    continue
                if buoc == "buoc_3" and xe is None:
                    continue
                if t == "loai_hinh" and xe is None:
                    continue
                if t == "tong_trong_luong_kg" and not dong.hang:
                    continue
                them("K01", CHAN, f"{buoc}.{t}", f"Thiếu {NHAN_TRUONG.get(t, t)} ({buoc.replace('_', ' ')})")

    # K02: số máy, số khung
    if xe is not None:
        if xe.nuoc_dang_ky == QT_VIET_NAM:
            for t, nhan in (("so_may", "Số máy"), ("so_khung", "Số khung")):
                v = getattr(xe, t)
                if not v or v == "NIL":
                    them("K02", CHAN, f"buoc_3.{t}", f"Xe Việt Nam phải có {nhan.lower()}, không được trống hay NIL")
        elif xe.nuoc_dang_ky == QT_CAMPUCHIA and not xe.so_khung:
            them("K02", CHAN, "buoc_3.so_khung", "Thiếu số khung")

    # K04, K05: giấy phép
    gp = lo.giay_phep
    thoi_han = gp.thoi_han(ngay)
    if gp.ngay_cap > ngay:
        them("K04", CHAN, "buoc_4.ngay_cap", "Ngày cấp giấy phép sau ngày khai")
    if thoi_han < ngay:
        them("K04", CHAN, "buoc_4.thoi_han", "Giấy phép đã hết thời hạn")
    if dong.ngay_tai_nhap_xuat and thoi_han < dong.ngay_tai_nhap_xuat:
        them("K05", CHAN, "buoc_4.thoi_han", "Thời hạn giấy phép trước ngày tái nhập/xuất")

    # K06, K08: giấy tờ tài xế
    if tx is not None:
        if tx.ngay_cap and tx.ngay_cap > ngay:
            them("K06", CHAN, "buoc_2.ngay_cap", "Ngày cấp giấy tờ tài xế sau ngày khai")
        if tx.ngay_het_han and tx.ngay_het_han < ngay:
            them("K06", CHAN, "buoc_2.ngay_het_han", f"Giấy tờ tài xế hết hạn {nz.fmt_ngay(tx.ngay_het_han)}")
        if tx.loai_giay_to == "CCCD" and not re.fullmatch(r"\d{12}", tx.so_giay_to):
            them("K08", CHAN, "buoc_2.so_giay_to", "CCCD Việt Nam phải đúng 12 chữ số")
        if tx.loai_giay_to == "CMND" and tx.quoc_tich == QT_CAMPUCHIA and not re.fullmatch(r"\d{9}", tx.so_giay_to):
            them("K08", CHAN, "buoc_2.so_giay_to", "CMND Campuchia phải đúng 9 chữ số")

    # K07: định dạng biển số
    if xe is not None:
        mau = RE_BIEN_VN if xe.nuoc_dang_ky == QT_VIET_NAM else RE_BIEN_CPC
        if not mau.match(xe.bien_kiem_soat):
            them("K07", CANH_BAO, "bien_kiem_soat", f"Biển số {xe.bien_kiem_soat} không đúng mẫu thường gặp")

    # K09: loại hình tự suy
    if xe is not None and not dong.loai_hinh:
        them("K09", CHAN, "buoc_3.nuoc_dang_ky", "Xe chưa có nước đăng ký nên không suy được loại hình")

    # K10: cửa khẩu nhất quán
    ck = lo.cua_khau
    if (
        nz.bo_dau(ck.cap_cua_khau).upper() not in nz.bo_dau(ck.pham_vi_hoat_dong).upper()
        or ck.ten_dia_diem_xep_hang != nz.ten_dia_diem(ck.ten_dia_diem_xep_hang)
    ):
        them("K10", CHAN, "buoc_5.ten_dia_diem_xep_hang", "Phạm vi hoạt động và địa điểm xếp hàng của cửa khẩu không khớp nhau")

    # K11: đầu kéo phải có rơ moóc
    if xe is not None:
        if xe.loai == LOAI_DAU_KEO and rm is None:
            them("K11", CANH_BAO, "bien_ro_mooc", "Xe đầu kéo chưa có sơ mi rơ moóc")
        if xe.loai == LOAI_XE_TAI and rm is not None:
            them("K11", CANH_BAO, "bien_ro_mooc", "Xe tải thường không kéo rơ moóc")

    # K12: container
    for t in ("container_1", "container_2"):
        so = getattr(dong, t)
        if so:
            if not dong.loai_container:
                them("K12", CANH_BAO, "loai_container", "Có số container nhưng chưa có loại container")
            if not iso6346_hop_le(so):
                them("K12", CANH_BAO, t, f"Số container {so} sai mẫu ISO 6346")

    # K13: khối lượng
    if dong.khoi_luong_kg is not None and xe is not None:
        gioi_han = xe.kl_keo_theo_kg if xe.loai == LOAI_DAU_KEO else xe.trong_tai_kg
        if gioi_han and dong.khoi_luong_kg > gioi_han:
            them("K13", CANH_BAO, "khoi_luong_kg", f"Khối lượng {dong.khoi_luong_kg:,.0f} kg vượt {gioi_han:,.0f} kg của xe")

    # K14: trùng xe + cùng danh sách tờ khai hàng trong ngày
    if xe is not None and dong.hang:
        cung_xe = db.scalars(
            select(DongLo)
            .join(LoKhai)
            .where(
                LoKhai.ngay_khai == ngay,
                DongLo.bien_kiem_soat == dong.bien_kiem_soat,
                DongLo.id != (dong.id or -1),
            )
        ).all()
        for d in cung_xe:
            if d.trang_thai == TrangThaiDong.KHAI_TAY:
                continue
            if d.lo_id == dong.lo_id and d.stt > dong.stt:
                continue  # chỉ báo trùng ở dòng nhập sau
            if _so_tk_cua(d) == _so_tk_cua(dong):
                them("K14", CHAN, "hang", f"Trùng với lượt xe dòng {d.stt} lô {d.lo.ma_lo} (cùng xe, cùng tờ khai hàng)")
                break

    # K18–K22: tờ khai hàng
    da_thay: set[str] = set()
    for h in dong.hang:
        if not re.fullmatch(r"\d{12}", h.so_to_khai or ""):
            them("K18", CHAN, f"hang.{h.stt}", f"Số tờ khai hàng {h.so_to_khai!r} phải đúng 12 chữ số")
        if h.so_to_khai in da_thay:
            them("K18", CHAN, f"hang.{h.stt}", f"Số tờ khai hàng {h.so_to_khai} bị lặp trên cùng xe")
        da_thay.add(h.so_to_khai)
        tk = h.to_khai_hang
        if tk is None:
            them("K01", CHAN, f"hang.{h.stt}", f"Tờ khai hàng {h.so_to_khai} chưa có ngày và trọng lượng tờ khai, cần nhập lần đầu")
        elif tk.ngay_to_khai is None:
            them("K01", CHAN, f"hang.{h.stt}", f"Tờ khai hàng {h.so_to_khai} chưa có ngày tờ khai")
        elif tk.ngay_to_khai > ngay:
            them("K19", CHAN, f"hang.{h.stt}", f"Ngày tờ khai hàng {h.so_to_khai} sau ngày khai phương tiện")
        if not h.trong_luong_tren_xe_kg or h.trong_luong_tren_xe_kg <= 0:
            them("K20", CHAN, f"hang.{h.stt}", f"Trọng lượng trên xe của tờ khai {h.so_to_khai} phải lớn hơn 0")
        elif tk is not None and tk.trong_luong_kg and h.trong_luong_tren_xe_kg > tk.trong_luong_kg:
            them("K20", CHAN, f"hang.{h.stt}", f"Trọng lượng trên xe vượt trọng lượng tờ khai {h.so_to_khai}")
        if tk is not None and not tk.trong_luong_kg:
            them("K01", CHAN, f"hang.{h.stt}", f"Tờ khai hàng {h.so_to_khai} chưa có trọng lượng tờ khai")
        # K22: một tờ khai chia nhiều xe
        if tk is not None and tk.trong_luong_kg:
            tong = db.scalars(
                select(DongLoHang.trong_luong_tren_xe_kg).where(
                    DongLoHang.to_khai_hang_id == tk.id, DongLoHang.id != (h.id or -1)
                )
            ).all()
            tong_tat_ca = sum(t or 0 for t in tong) + (h.trong_luong_tren_xe_kg or 0)
            if tong_tat_ca > tk.trong_luong_kg:
                them("K22", CANH_BAO, f"hang.{h.stt}", f"Tổng trọng lượng các xe chở tờ khai {h.so_to_khai} ({tong_tat_ca:,.0f} kg) vượt trọng lượng tờ khai ({tk.trong_luong_kg:,.0f} kg)")

    # K21: ô 5.5 = tổng bảng 5.4 (hệ thống tự tính; kiểm tra lại)
    tong_54 = sum(h.trong_luong_tren_xe_kg or 0 for h in dong.hang)
    if dong.hang and dong.khoi_luong_kg is not None and abs(tong_54 - dong.khoi_luong_kg) > 0.001:
        them("K21", CHAN, "khoi_luong_kg", "Tổng trọng lượng 5.5 khác tổng bảng 5.4")

    # K15: chứng từ 5.4
    if not payload["buoc_6"]["5.4"]:
        them("K15", CHAN, "chung_tu", "Chưa có chứng từ đính kèm mục 5.4 (cho dòng hoặc cho cả lô)")

    # K16: thời hạn cho phép luôn 1 ngày (dựng sẵn, kiểm tra phòng hờ)
    if payload["buoc_1"]["thoi_han_cho_phep"] != 1:
        them("K16", CHAN, "buoc_1.thoi_han_cho_phep", "Thời hạn cho phép phải là 1 ngày")

    return loi


def danh_gia(db: Session, dong: DongLo) -> list[LoiKiemTra]:
    """Tra danh mục, kiểm tra và chuyển trạng thái dòng. Không đụng dòng đã khóa."""
    if dong.trang_thai in TrangThaiDong.DA_KHOA:
        return []
    tra_danh_muc(db, dong)
    loi = kiem_tra(db, dong)
    dong.ket_qua_kiem_tra = [l.to_dict() for l in loi]
    if any(l.muc == CHAN for l in loi):
        dong.trang_thai = TrangThaiDong.LOI_KIEM_TRA
        dong.snapshot = None
    elif loi and not dong.da_xac_nhan_canh_bao:
        dong.trang_thai = TrangThaiDong.CHO_XAC_NHAN
        dong.snapshot = None
    else:
        dong.trang_thai = TrangThaiDong.SAN_SANG
        dong.snapshot = dung_du_lieu_to_khai(dong)  # chụp dữ liệu (mục 3.6)
    return loi
