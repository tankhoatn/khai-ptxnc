"""Tiến trình robot. Chạy: python -m app.robot.worker

Mỗi 10 giây tìm lô ở trạng thái "Đang khai" và khai lần lượt. Chạy đúng một tiến trình
để một tài khoản chỉ có một robot tại một thời điểm (mục 7.2).
"""
from __future__ import annotations

import logging
import os
import socket
import time

from sqlalchemy import select

from ..config import get_settings
from ..db import SessionLocal, init_db
from ..models import LoKhai, NguoiDung, TrangThaiLo
from ..security import giai_ma
from .chay import chay_lo
from .kv17 import Kv17

log = logging.getLogger("ptxnc.robot")


def chay_mot_vong() -> bool:
    with SessionLocal() as db:
        lo = db.scalar(select(LoKhai).where(LoKhai.trang_thai == TrangThaiLo.DANG_CHAY).order_by(LoKhai.id))
        if lo is None:
            return False
        nd = db.get(NguoiDung, lo.nguoi_dung_id) if lo.nguoi_dung_id else None
        if nd is None or not nd.hq_ten_dang_nhap or not nd.hq_mat_khau_ma_hoa:
            lo.trang_thai = TrangThaiLo.TAM_DUNG
            lo.ly_do_dung = "Chưa khai báo tài khoản PTVTXNC ở trang Tài khoản"
            db.commit()
            return True
        ten, mk = nd.hq_ten_dang_nhap, giai_ma(nd.hq_mat_khau_ma_hoa)
        anh = get_settings().storage_dir / "anh-robot"
        log.info("Bắt đầu khai lô %s", lo.ma_lo)
        try:
            chay_lo(db, lo.id, lambda: Kv17(ten, mk, thu_muc_anh=anh), robot_id=socket.gethostname())
        except Exception as e:  # noqa: BLE001 — ví dụ đăng nhập lỗi: dừng lô, báo người dùng
            log.exception("Robot dừng lô %s", lo.ma_lo)
            db.rollback()
            lo = db.get(LoKhai, lo.id)
            lo.trang_thai = TrangThaiLo.TAM_DUNG
            lo.ly_do_dung = f"Robot dừng: {e}"
            db.commit()
        return True


def main() -> None:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
    init_db()
    log.info("Robot PTXNC sẵn sàng")
    while True:
        if not chay_mot_vong():
            time.sleep(10)


if __name__ == "__main__":
    main()
