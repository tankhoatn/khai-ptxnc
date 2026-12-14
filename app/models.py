"""Mô hình dữ liệu theo mục 3 của đặc tả.

Hai lớp dữ liệu:
- Danh mục nhập một lần, dùng lại: TaiXe, PhuongTien (gồm sơ mi rơ moóc), GiayPhep,
  CuaKhau, ToKhaiHang (tờ khai hàng hóa đã đăng ký), các danh mục giá trị.
- Lô khai hằng ngày: LoKhai, DongLo, DongLoHang (tờ khai hàng trên từng lượt xe),
  ChungTuDinhKem, NhatKyNop.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

# ---------------------------------------------------------------------------
# Giá trị cố định
# ---------------------------------------------------------------------------
QT_VIET_NAM = "Việt Nam"
QT_CAMPUCHIA = "Vương quốc Campuchia"
QUOC_TICH = [QT_VIET_NAM, QT_CAMPUCHIA]

LOAI_GIAY_TO = ["CCCD", "CMND", "Hộ chiếu", "Giấy thông hành"]

LOAI_XE_TAI = "Xe tải"
LOAI_DAU_KEO = "Xe đầu kéo"
LOAI_RO_MOOC = "Sơ mi rơ moóc"
LOAI_PHUONG_TIEN = [LOAI_XE_TAI, LOAI_DAU_KEO, LOAI_RO_MOOC]

MAU_SON = ["Trắng", "Bạc", "Xanh dương", "Ghi", "Cam", "Đỏ", "Vàng", "Xanh lá", "Xám", "Đen"]

NOI_CAP_VN = "Cục Quản lý Hành chính về trật tự xã hội"
NOI_CAP_CPC = "CAMBODIA"

LOAI_HINH_TXTN = "TXTN"
LOAI_HINH_TNTX = "TNTX"
TEN_LOAI_HINH = {
    LOAI_HINH_TXTN: "Tạm xuất - Tái nhập",
    LOAI_HINH_TNTX: "Tạm nhập - Tái xuất",
}

DON_VI_SO_LUONG = ["Cái", "Chiếc", "Bao", "Thùng", "Bể", "Sọt", "Rổ", "Cây", "Cuộn", "Bồn", "Khác"]
DON_VI_TRONG_LUONG = ["Tấn", "Kg", "Kgm"]

MUC_DICH_MAC_DINH = "Vận chuyển hàng"
THOI_HAN_CHO_PHEP = 1  # K16: luôn 1 ngày

# Chế độ nộp (mục 7.1)
NOP_LUU_VA_NOP = "luu_va_nop"
NOP_LUU_NHAP = "luu_nhap"


class TrangThaiDong:
    """Trạng thái một dòng lô (mục 8)."""

    MOI = "moi"
    LOI_KIEM_TRA = "loi_kiem_tra"
    CHO_XAC_NHAN = "cho_xac_nhan"  # chỉ còn cảnh báo, chờ người dùng xác nhận
    SAN_SANG = "san_sang"
    DANG_KHAI = "dang_khai"
    DA_NOP_HQ = "da_nop_hq"
    DA_LUU_NHAP_HQ = "da_luu_nhap_hq"
    LOI_DU_LIEU = "loi_du_lieu"
    CHO_THU_LAI = "cho_thu_lai"
    LOI_HE_THONG = "loi_he_thong"
    CAN_KIEM_TRA = "can_kiem_tra"
    KHAI_TAY = "khai_tay"

    NHAN = {
        MOI: "Mới",
        LOI_KIEM_TRA: "Lỗi kiểm tra",
        CHO_XAC_NHAN: "Chờ xác nhận cảnh báo",
        SAN_SANG: "Sẵn sàng",
        DANG_KHAI: "Đang khai",
        DA_NOP_HQ: "Đã nộp HQ",
        DA_LUU_NHAP_HQ: "Đã lưu nháp HQ",
        LOI_DU_LIEU: "Lỗi dữ liệu",
        CHO_THU_LAI: "Chờ thử lại",
        LOI_HE_THONG: "Lỗi hệ thống",
        CAN_KIEM_TRA: "Cần kiểm tra",
        KHAI_TAY: "Khai tay",
    }
    # Dòng ở các trạng thái này không được sửa nữa
    DA_KHOA = {DANG_KHAI, DA_NOP_HQ, DA_LUU_NHAP_HQ, KHAI_TAY}


class TrangThaiLo:
    NHAP = "nhap"
    DANG_CHAY = "dang_chay"
    TAM_DUNG = "tam_dung"
    XONG = "xong"
    NHAN = {NHAP: "Đang nhập", DANG_CHAY: "Đang khai", TAM_DUNG: "Tạm dừng", XONG: "Xong"}


class TimestampMixin:
    tao_luc: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    sua_luc: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


# ---------------------------------------------------------------------------
# Người dùng và tài khoản Hải quan
# ---------------------------------------------------------------------------
class NguoiDung(TimestampMixin, Base):
    """Người dùng website. Chỉ một loại người dùng, không phân quyền (mục 2)."""

    __tablename__ = "nguoi_dung"
    id: Mapped[int] = mapped_column(primary_key=True)
    ten_dang_nhap: Mapped[str] = mapped_column(String(50), unique=True)
    mat_khau_bam: Mapped[str] = mapped_column(String(255))
    ho_ten: Mapped[str] = mapped_column(String(100), default="")
    so_dien_thoai: Mapped[str | None] = mapped_column(String(15))
    cua_khau_id: Mapped[int | None] = mapped_column(ForeignKey("cua_khau.id"))
    # Tài khoản PTVTXNC (kv17.kbhaiquan.vn). Mật khẩu mã hóa AES-256-GCM, không hiển thị lại.
    hq_ten_dang_nhap: Mapped[str | None] = mapped_column(String(100))
    hq_mat_khau_ma_hoa: Mapped[str | None] = mapped_column(Text)
    hoat_dong: Mapped[bool] = mapped_column(Boolean, default=True)

    cua_khau: Mapped["CuaKhau | None"] = relationship()


# ---------------------------------------------------------------------------
# Danh mục
# ---------------------------------------------------------------------------
class CuaKhau(Base):
    """Cửa khẩu làm việc và địa điểm xếp hàng (mục 3.4)."""

    __tablename__ = "cua_khau"
    id: Mapped[int] = mapped_column(primary_key=True)
    ten: Mapped[str] = mapped_column(String(100))  # tên ngắn hiển thị
    don_vi_hai_quan: Mapped[str] = mapped_column(String(200))  # ô "Cửa khẩu" bước 1
    cap_cua_khau: Mapped[str] = mapped_column(String(100))  # Phước Tân - Bosmon
    pham_vi_hoat_dong: Mapped[str] = mapped_column(String(200))  # ô bước 4
    ma_dia_diem_xep_hang: Mapped[str] = mapped_column(String(20), unique=True)
    ten_dia_diem_xep_hang: Mapped[str] = mapped_column(String(100))


class GiayPhep(TimestampMixin, Base):
    """Giấy phép vận tải (mục 3.3). Mặc định giấy phép chung 9748/UBND-NC."""

    __tablename__ = "giay_phep"
    id: Mapped[int] = mapped_column(primary_key=True)
    so_giay_phep: Mapped[str] = mapped_column(String(50))
    ngay_cap: Mapped[date] = mapped_column(Date)
    co_quan_cap: Mapped[str] = mapped_column(String(200))
    loai: Mapped[str] = mapped_column(String(20), default="Chung")  # Chung / Riêng
    # Để trống = tự tính 31/12 của năm khai (công văn không ghi thời hạn).
    thoi_han_co_dinh: Mapped[date | None] = mapped_column(Date)
    tep_giay_phep: Mapped[str | None] = mapped_column(String(500))
    mac_dinh: Mapped[bool] = mapped_column(Boolean, default=False)

    def thoi_han(self, ngay_khai: date) -> date:
        return self.thoi_han_co_dinh or date(ngay_khai.year, 12, 31)


class TaiXe(TimestampMixin, Base):
    """Người điều khiển phương tiện (mục 3.1)."""

    __tablename__ = "tai_xe"
    __table_args__ = (UniqueConstraint("quoc_tich", "so_giay_to", name="uq_tai_xe_giay_to"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    ho_ten: Mapped[str] = mapped_column(String(100))
    quoc_tich: Mapped[str] = mapped_column(String(50))
    loai_giay_to: Mapped[str] = mapped_column(String(30))
    so_giay_to: Mapped[str] = mapped_column(String(20), index=True)
    ngay_cap: Mapped[date | None] = mapped_column(Date)
    ngay_het_han: Mapped[date | None] = mapped_column(Date)
    noi_cap: Mapped[str] = mapped_column(String(200))
    dia_chi_thuong_tru: Mapped[str] = mapped_column(String(250))
    so_dien_thoai: Mapped[str | None] = mapped_column(String(15))
    anh_giay_to: Mapped[str | None] = mapped_column(String(500))
    hoat_dong: Mapped[bool] = mapped_column(Boolean, default=True)


class PhuongTien(TimestampMixin, Base):
    """Phương tiện: xe tải, xe đầu kéo, sơ mi rơ moóc (mục 3.2)."""

    __tablename__ = "phuong_tien"
    id: Mapped[int] = mapped_column(primary_key=True)
    loai: Mapped[str] = mapped_column(String(30))
    bien_kiem_soat: Mapped[str] = mapped_column(String(15), unique=True, index=True)
    nuoc_dang_ky: Mapped[str | None] = mapped_column(String(50))
    nhan_hieu: Mapped[str] = mapped_column(String(50), default="")
    so_loai: Mapped[str | None] = mapped_column(String(50))
    so_may: Mapped[str] = mapped_column(String(30), default="")
    so_khung: Mapped[str] = mapped_column(String(30), default="")
    mau_son: Mapped[str] = mapped_column(String(30), default="")
    so_cho_ngoi: Mapped[int | None] = mapped_column(Integer)
    trong_tai_kg: Mapped[float | None] = mapped_column(Float)
    kl_toan_bo_kg: Mapped[float | None] = mapped_column(Float)
    kl_keo_theo_kg: Mapped[float | None] = mapped_column(Float)
    chu_so_huu_ten: Mapped[str] = mapped_column(String(150), default="")
    chu_so_huu_quoc_tich: Mapped[str] = mapped_column(String(50), default="")
    chu_so_huu_dia_chi: Mapped[str] = mapped_column(String(250), default="")
    dang_ky_het_han: Mapped[date | None] = mapped_column(Date)
    giay_phep_id: Mapped[int | None] = mapped_column(ForeignKey("giay_phep.id"))
    ro_mooc_mac_dinh_id: Mapped[int | None] = mapped_column(ForeignKey("phuong_tien.id"))
    anh_dang_ky: Mapped[str | None] = mapped_column(String(500))
    hoat_dong: Mapped[bool] = mapped_column(Boolean, default=True)

    giay_phep: Mapped["GiayPhep | None"] = relationship()
    ro_mooc_mac_dinh: Mapped["PhuongTien | None"] = relationship(remote_side=[id])


class ToKhaiHang(TimestampMixin, Base):
    """Tờ khai hàng hóa đã đăng ký (VNACCS, 12 số).

    Lưu một lần, dùng cho nhiều xe: một tờ khai có thể chia ra nhiều lượt xe (K22).
    """

    __tablename__ = "to_khai_hang"
    id: Mapped[int] = mapped_column(primary_key=True)
    so_to_khai: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    ngay_to_khai: Mapped[date | None] = mapped_column(Date)
    trong_luong_kg: Mapped[float | None] = mapped_column(Float)
    ten_hang: Mapped[str | None] = mapped_column(String(200))


# ---------------------------------------------------------------------------
# Lô khai hằng ngày
# ---------------------------------------------------------------------------
class LoKhai(TimestampMixin, Base):
    __tablename__ = "lo_khai"
    id: Mapped[int] = mapped_column(primary_key=True)
    ma_lo: Mapped[str] = mapped_column(String(30), unique=True)
    ngay_khai: Mapped[date] = mapped_column(Date, index=True)
    cua_khau_id: Mapped[int] = mapped_column(ForeignKey("cua_khau.id"))
    nguoi_dung_id: Mapped[int | None] = mapped_column(ForeignKey("nguoi_dung.id"))
    giay_phep_id: Mapped[int] = mapped_column(ForeignKey("giay_phep.id"))
    che_do_nop: Mapped[str] = mapped_column(String(20), default=NOP_LUU_VA_NOP)
    trang_thai: Mapped[str] = mapped_column(String(20), default=TrangThaiLo.NHAP)
    chung_tu_chung: Mapped[str | None] = mapped_column(String(500))  # tệp chứng từ dùng cho cả lô
    ly_do_dung: Mapped[str | None] = mapped_column(Text)  # lý do robot tạm dừng lô

    cua_khau: Mapped[CuaKhau] = relationship()
    giay_phep: Mapped[GiayPhep] = relationship()
    dong: Mapped[list["DongLo"]] = relationship(
        back_populates="lo", order_by="DongLo.stt", cascade="all, delete-orphan"
    )


class DongLo(TimestampMixin, Base):
    """Một lượt xe trong lô; sinh đúng một tờ khai trên PTVTXNC."""

    __tablename__ = "dong_lo"
    id: Mapped[int] = mapped_column(primary_key=True)
    lo_id: Mapped[int] = mapped_column(ForeignKey("lo_khai.id", ondelete="CASCADE"), index=True)
    stt: Mapped[int] = mapped_column(Integer)
    # Người dùng nhập
    so_giay_to_tai_xe: Mapped[str] = mapped_column(String(20), default="")
    bien_kiem_soat: Mapped[str] = mapped_column(String(15), default="")
    bien_ro_mooc: Mapped[str | None] = mapped_column(String(15))  # bỏ trống = rơ moóc mặc định
    container_1: Mapped[str | None] = mapped_column(String(11))
    container_2: Mapped[str | None] = mapped_column(String(11))
    loai_container: Mapped[str | None] = mapped_column(String(20))
    ten_hang: Mapped[str | None] = mapped_column(String(200))
    ghi_chu: Mapped[str | None] = mapped_column(String(500))
    # Hệ thống tự lấy
    tai_xe_id: Mapped[int | None] = mapped_column(ForeignKey("tai_xe.id"))
    xe_id: Mapped[int | None] = mapped_column(ForeignKey("phuong_tien.id"))
    ro_mooc_id: Mapped[int | None] = mapped_column(ForeignKey("phuong_tien.id"))
    loai_hinh: Mapped[str | None] = mapped_column(String(10))
    ngay_hang_den_du_kien: Mapped[date | None] = mapped_column(Date)
    ngay_tai_nhap_xuat: Mapped[date | None] = mapped_column(Date)
    khoi_luong_kg: Mapped[float | None] = mapped_column(Float)
    # Kết quả kiểm tra và khai
    trang_thai: Mapped[str] = mapped_column(String(20), default=TrangThaiDong.MOI, index=True)
    ket_qua_kiem_tra: Mapped[list | None] = mapped_column(JSON)
    da_xac_nhan_canh_bao: Mapped[bool] = mapped_column(Boolean, default=False)
    snapshot: Mapped[dict | None] = mapped_column(JSON)  # dữ liệu chốt lúc "Sẵn sàng"
    so_to_khai_hq: Mapped[str | None] = mapped_column(String(50), index=True)
    trang_thai_hq: Mapped[str | None] = mapped_column(String(100))
    gio_nop: Mapped[datetime | None] = mapped_column(DateTime)
    loi_cuoi: Mapped[str | None] = mapped_column(Text)
    so_lan_thu: Mapped[int] = mapped_column(Integer, default=0)
    khoa_boi: Mapped[str | None] = mapped_column(String(50))  # robot đang giữ dòng
    thu_lai_sau: Mapped[datetime | None] = mapped_column(DateTime)  # lỗi mạng: thời điểm được thử lại

    lo: Mapped[LoKhai] = relationship(back_populates="dong")
    tai_xe: Mapped[TaiXe | None] = relationship()
    xe: Mapped[PhuongTien | None] = relationship(foreign_keys=[xe_id])
    ro_mooc: Mapped[PhuongTien | None] = relationship(foreign_keys=[ro_mooc_id])
    hang: Mapped[list["DongLoHang"]] = relationship(
        back_populates="dong", order_by="DongLoHang.stt", cascade="all, delete-orphan"
    )
    chung_tu: Mapped[list["ChungTuDinhKem"]] = relationship(cascade="all, delete-orphan")

    @property
    def nhan_trang_thai(self) -> str:
        return TrangThaiDong.NHAN.get(self.trang_thai, self.trang_thai)


class DongLoHang(Base):
    """Tờ khai hàng trên một lượt xe (bảng 5.4). Khớp file mẫu template_hang_hoa_da_dang_ky_to_khai."""

    __tablename__ = "dong_lo_hang"
    __table_args__ = (UniqueConstraint("dong_lo_id", "so_to_khai", name="uq_dong_lo_hang"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    dong_lo_id: Mapped[int] = mapped_column(ForeignKey("dong_lo.id", ondelete="CASCADE"), index=True)
    stt: Mapped[int] = mapped_column(Integer)
    so_to_khai: Mapped[str] = mapped_column(String(20))
    to_khai_hang_id: Mapped[int | None] = mapped_column(ForeignKey("to_khai_hang.id"))
    trong_luong_tren_xe_kg: Mapped[float | None] = mapped_column(Float)
    ghi_chu: Mapped[str | None] = mapped_column(String(200))

    dong: Mapped[DongLo] = relationship(back_populates="hang")
    to_khai_hang: Mapped[ToKhaiHang | None] = relationship()


class ChungTuDinhKem(TimestampMixin, Base):
    """Tệp đính kèm bước 6 (mục 5.1–5.4)."""

    __tablename__ = "chung_tu_dinh_kem"
    id: Mapped[int] = mapped_column(primary_key=True)
    dong_lo_id: Mapped[int | None] = mapped_column(ForeignKey("dong_lo.id", ondelete="CASCADE"))
    muc: Mapped[str] = mapped_column(String(5), default="5.4")
    ten_tep: Mapped[str] = mapped_column(String(255))
    duong_dan: Mapped[str] = mapped_column(String(500))
    kich_thuoc: Mapped[int] = mapped_column(Integer, default=0)


class NhatKyNop(Base):
    """Nhật ký từng lần robot nộp (mục 7.2)."""

    __tablename__ = "nhat_ky_nop"
    id: Mapped[int] = mapped_column(primary_key=True)
    dong_lo_id: Mapped[int] = mapped_column(ForeignKey("dong_lo.id", ondelete="CASCADE"), index=True)
    lan_thu: Mapped[int] = mapped_column(Integer)
    buoc: Mapped[str] = mapped_column(String(50))
    thoi_diem: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    ket_qua: Mapped[str] = mapped_column(String(30))
    thong_bao_loi: Mapped[str | None] = mapped_column(Text)
    anh_man_hinh: Mapped[str | None] = mapped_column(String(500))


class AnhGiayTo(Base):
    """Ảnh giấy tờ đã đọc chữ (mục 6.1). Kết quả chỉ vào danh mục sau khi người dùng xác nhận."""

    __tablename__ = "anh_giay_to"
    id: Mapped[int] = mapped_column(primary_key=True)
    doi_tuong: Mapped[str] = mapped_column(String(20))  # tai-xe | phuong-tien
    doi_tuong_id: Mapped[int | None] = mapped_column(Integer)
    loai_giay_to: Mapped[str] = mapped_column(String(30))
    anh_goc: Mapped[list] = mapped_column(JSON)
    anh_da_cat: Mapped[str] = mapped_column(String(500))
    ket_qua_doc: Mapped[dict | None] = mapped_column(JSON)
    nguoi_xac_nhan: Mapped[int | None] = mapped_column(ForeignKey("nguoi_dung.id"))
    thoi_diem: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class NhatKyDanhMuc(Base):
    """Nhật ký thêm/sửa danh mục (mục 9)."""

    __tablename__ = "nhat_ky_danh_muc"
    id: Mapped[int] = mapped_column(primary_key=True)
    nguoi_dung_id: Mapped[int | None] = mapped_column(ForeignKey("nguoi_dung.id"))
    bang: Mapped[str] = mapped_column(String(50))
    ban_ghi_id: Mapped[int] = mapped_column(Integer)
    hanh_dong: Mapped[str] = mapped_column(String(20))
    thay_doi: Mapped[dict | None] = mapped_column(JSON)
    thoi_diem: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
