"""Chạy hàng đợi khai: lần lượt từng xe, khóa dòng, chống trùng, thử lại, tạm dừng (mục 7.2, 7.4).

Lớp điều khiển trang (Kv17) được truyền vào, nên phần này kiểm thử được với robot giả.
"""
from __future__ import annotations

import logging
import random
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Protocol

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import LoKhai, NhatKyNop, NOP_LUU_NHAP, DongLo, TrangThaiDong, TrangThaiLo
from ..services.excel import template_hang_hoa
from .kv17 import CanXacMinh, GiaoDienDoi, HetPhien, KetQuaKhai, KhongRoDaNop, LoiDuLieu, LoiRobot

log = logging.getLogger("ptxnc.robot")

# Mục 7.4: thử lại tối đa 3 lần, cách 30 giây, 2 phút, 5 phút
LICH_THU_LAI = [timedelta(seconds=30), timedelta(minutes=2), timedelta(minutes=5)]
LOI_HE_THONG_LIEN_TIEP_TOI_DA = 3
NGHI_GIUA_XE = (3.0, 5.0)


class TrinhDieuKhien(Protocol):
    def dang_nhap(self) -> None: ...
    def dam_bao_phien(self) -> None: ...
    def tra_cuu(self, bien_so: str, ngay: str, ma_loai_hinh: str, ds_so_tk: list[str]) -> str | None: ...
    def khai(self, du_lieu: dict, *, nop: bool = True, tep_template: str | None = None,
             thu_muc_tep: Path = Path(".")) -> KetQuaKhai: ...
    def chup(self, ten: str) -> str | None: ...


def bat_dau_lo(db: Session, lo: LoKhai) -> int:
    """Đưa lô vào trạng thái Đang khai. Trả về số dòng Sẵn sàng."""
    so = sum(1 for d in lo.dong if d.trang_thai in (TrangThaiDong.SAN_SANG, TrangThaiDong.CHO_THU_LAI))
    if so:
        lo.trang_thai = TrangThaiLo.DANG_CHAY
        lo.ly_do_dung = None
    return so


def lay_dong_ke_tiep(db: Session, lo_id: int, robot_id: str, bay_gio: datetime | None = None) -> DongLo | None:
    """Lấy dòng Sẵn sàng (hoặc đến giờ thử lại) đầu tiên và khóa nó (tránh hai robot cùng khai một xe)."""
    bay_gio = bay_gio or datetime.now()
    ung_vien = db.scalars(
        select(DongLo.id)
        .where(
            DongLo.lo_id == lo_id,
            or_(
                DongLo.trang_thai == TrangThaiDong.SAN_SANG,
                (DongLo.trang_thai == TrangThaiDong.CHO_THU_LAI) & (DongLo.thu_lai_sau <= bay_gio),
            ),
        )
        .order_by(DongLo.stt)
    ).all()
    for dong_id in ung_vien:
        res = db.execute(
            update(DongLo)
            .where(DongLo.id == dong_id, DongLo.trang_thai.in_([TrangThaiDong.SAN_SANG, TrangThaiDong.CHO_THU_LAI]))
            .values(trang_thai=TrangThaiDong.DANG_KHAI, khoa_boi=robot_id)
        )
        db.commit()
        if res.rowcount == 1:
            d = db.get(DongLo, dong_id)
            db.refresh(d)
            return d
    return None


def _ghi(db: Session, d: DongLo, buoc: str, ket_qua: str, loi: str | None = None, anh: str | None = None):
    db.add(NhatKyNop(dong_lo_id=d.id, lan_thu=d.so_lan_thu, buoc=buoc, ket_qua=ket_qua,
                     thong_bao_loi=loi, anh_man_hinh=anh))


def _con_cho(db: Session, lo_id: int) -> bool:
    return bool(db.scalar(select(DongLo.id).where(DongLo.lo_id == lo_id, DongLo.trang_thai == TrangThaiDong.CHO_THU_LAI).limit(1)))


def khai_mot_dong(db: Session, d: DongLo, rb: TrinhDieuKhien) -> str:
    """Khai một dòng đã khóa. Trả về: ok | du_lieu | he_thong | dung_lo."""
    lo = d.lo
    du_lieu = d.snapshot
    d.so_lan_thu += 1
    ten_anh = f"{lo.ma_lo}-{d.stt}-{d.so_lan_thu}"
    storage = get_settings().storage_dir
    b1 = du_lieu["buoc_1"]
    ds_tk = [h["so_to_khai"] for h in du_lieu["buoc_5"]["hang_hoa"]]

    def ket_thuc(trang_thai: str, buoc: str, ket_qua: str, loi: str | None = None, chup: bool = True):
        anh = rb.chup(ten_anh) if chup else None
        d.trang_thai = trang_thai
        d.loi_cuoi = loi
        d.khoa_boi = None
        _ghi(db, d, buoc, ket_qua, loi, anh)
        db.commit()

    try:
        rb.dam_bao_phien()
        # Chống trùng: lần trước có thể đã nộp xong nhưng mất kết nối
        so = rb.tra_cuu(du_lieu["buoc_3"]["bien_kiem_soat"], b1["ngay_to_khai"], b1["ma_loai_hinh"], ds_tk)
        if so:
            d.so_to_khai_hq = so
            d.gio_nop = d.gio_nop or datetime.now()
            ket_thuc(TrangThaiDong.DA_NOP_HQ, "chong_trung", "da_co", f"Đã có tờ khai {so}, không tạo mới")
            return "ok"
        with tempfile.TemporaryDirectory() as tmp:
            tep = Path(tmp) / "template_hang_hoa_da_dang_ky_to_khai.xlsx"
            tep.write_bytes(template_hang_hoa(du_lieu))
            kq = rb.khai(du_lieu, nop=lo.che_do_nop != NOP_LUU_NHAP, tep_template=str(tep), thu_muc_tep=storage)
        d.so_to_khai_hq = kq.so_to_khai
        d.trang_thai_hq = kq.trang_thai_hq
        d.gio_nop = datetime.now()
        ket_thuc(TrangThaiDong.DA_NOP_HQ if kq.da_nop else TrangThaiDong.DA_LUU_NHAP_HQ, "nop", "thanh_cong")
        return "ok"
    except LoiDuLieu as e:
        ket_thuc(TrangThaiDong.LOI_DU_LIEU, "dien_form", "loi_du_lieu", str(e))
        return "du_lieu"
    except HetPhien as e:
        # Đăng nhập lại, làm lại xe đó từ đầu (sau bước chống trùng)
        d.so_lan_thu -= 1
        ket_thuc(TrangThaiDong.SAN_SANG, "phien", "het_phien", str(e), chup=False)
        rb.dang_nhap()
        return "lam_lai"
    except (CanXacMinh, GiaoDienDoi) as e:
        d.so_lan_thu -= 1
        ket_thuc(TrangThaiDong.SAN_SANG, "dung_lo", type(e).__name__, str(e))
        lo.trang_thai = TrangThaiLo.TAM_DUNG
        lo.ly_do_dung = str(e)
        db.commit()
        return "dung_lo"
    except KhongRoDaNop as e:
        try:
            so = rb.tra_cuu(du_lieu["buoc_3"]["bien_kiem_soat"], b1["ngay_to_khai"], b1["ma_loai_hinh"], ds_tk)
        except LoiRobot:
            so = None
        if so:
            d.so_to_khai_hq = so
            d.gio_nop = datetime.now()
            ket_thuc(TrangThaiDong.DA_NOP_HQ, "nop", "tra_cuu_thay", f"{e}; tra cứu thấy {so}")
            return "ok"
        ket_thuc(TrangThaiDong.CAN_KIEM_TRA, "nop", "khong_ro", str(e))
        return "he_thong"
    except Exception as e:  # noqa: BLE001 — lỗi mạng, hết giờ chờ, lỗi lạ: coi như lỗi hệ thống
        log.exception("Lỗi khi khai dòng %s", d.id)
        if d.so_lan_thu <= len(LICH_THU_LAI):
            d.thu_lai_sau = datetime.now() + LICH_THU_LAI[d.so_lan_thu - 1]
            ket_thuc(TrangThaiDong.CHO_THU_LAI, "he_thong", "cho_thu_lai", str(e))
        else:
            ket_thuc(TrangThaiDong.LOI_HE_THONG, "he_thong", "loi_he_thong", str(e))
        return "he_thong"


def chay_lo(db: Session, lo_id: int, tao_robot: Callable[[], TrinhDieuKhien], robot_id: str = "robot-1",
            ngu: Callable[[float], None] = time.sleep, nghi: tuple[float, float] = NGHI_GIUA_XE) -> None:
    """Khai tuần tự các dòng của lô đến khi hết dòng, người dùng dừng, hoặc robot tự dừng."""
    loi_lien_tiep = 0
    with tao_robot() as rb:
        rb.dang_nhap()
        lan_dau = True
        while True:
            lo = db.get(LoKhai, lo_id)
            db.refresh(lo)
            if lo.trang_thai != TrangThaiLo.DANG_CHAY:
                return  # người dùng bấm Tạm dừng: robot làm xong xe đang khai rồi mới dừng
            d = lay_dong_ke_tiep(db, lo_id, robot_id)
            if d is None:
                if _con_cho(db, lo_id):
                    ngu(10)
                    continue
                lo.trang_thai = TrangThaiLo.XONG
                db.commit()
                return
            if not lan_dau:
                ngu(random.uniform(*nghi))  # nghỉ 3–5 giây giữa các lần nộp
            lan_dau = False
            kq = khai_mot_dong(db, d, rb)
            loi_lien_tiep = loi_lien_tiep + 1 if kq == "he_thong" else 0
            if kq == "dung_lo":
                return
            if loi_lien_tiep >= LOI_HE_THONG_LIEN_TIEP_TOI_DA:
                lo.trang_thai = TrangThaiLo.TAM_DUNG
                lo.ly_do_dung = f"{loi_lien_tiep} xe liên tiếp lỗi hệ thống"
                db.commit()
                return
