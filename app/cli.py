"""Lệnh quản trị máy chủ.

    python -m app.cli init                     # tạo bảng + dữ liệu khởi tạo
    python -m app.cli tao-nguoi-dung TEN       # tạo người dùng website (hỏi mật khẩu)
"""
from __future__ import annotations

import argparse
import getpass
import sys

from .db import SessionLocal, init_db
from .models import NguoiDung
from .security import bam_mat_khau
from .seed import seed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.cli")
    sub = ap.add_subparsers(dest="lenh", required=True)
    sub.add_parser("init")
    p = sub.add_parser("tao-nguoi-dung")
    p.add_argument("ten_dang_nhap")
    p.add_argument("--ho-ten", default="")
    args = ap.parse_args(argv)

    init_db()
    with SessionLocal() as db:
        seed(db)
        if args.lenh == "tao-nguoi-dung":
            mk = getpass.getpass("Mật khẩu: ")
            if len(mk) < 8:
                print("Mật khẩu tối thiểu 8 ký tự", file=sys.stderr)
                return 1
            db.add(NguoiDung(ten_dang_nhap=args.ten_dang_nhap, ho_ten=args.ho_ten, mat_khau_bam=bam_mat_khau(mk)))
            db.commit()
            print(f"Đã tạo người dùng {args.ten_dang_nhap}")
        else:
            print("Đã khởi tạo cơ sở dữ liệu")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
