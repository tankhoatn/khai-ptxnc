# Khai tờ khai PTXNC tự động

Website riêng của bên khai để lưu danh mục tài xế, phương tiện, giấy phép, cửa khẩu, tờ khai hàng;
mỗi ngày nhập một lô 10–20 xe, hệ thống kiểm tra, chuẩn hóa rồi robot tự khai từng xe vào
Hệ thống PTVTXNC của Hải quan (kv17.kbhaiquan.vn).

Đặc tả gốc: *Đặc tả phần mềm khai tờ khai PTXNC tự động*, bản 1.0 (14/12/2026).

## Tiến độ

| Phần | Trạng thái |
|---|---|
| Mô hình dữ liệu (mục 3), chuẩn hóa (5.1), kiểm tra K01–K22 (5.2, 5.3) | Có |
| Danh mục tài xế, phương tiện, rơ moóc, tờ khai hàng, giấy phép, cửa khẩu | Có |
| Lô hằng ngày: dán từ Excel / tải file, tra danh mục, kiểm tra, xác nhận cảnh báo, chụp dữ liệu | Có |
| File template hàng hóa (bảng 5.4), báo cáo lô cùng cột file Thống kê của PTVTXNC | Có |
| Tài khoản PTVTXNC (mật khẩu AES-256-GCM, khóa ngoài CSDL) | Có |
| Robot Playwright khai 6 bước, chống trùng, xử lý lỗi (mục 7) | Bản kế tiếp |
| Đọc ảnh giấy tờ trên máy chủ: CCCD, CMND Campuchia (MRZ), đăng ký xe (mục 6.1) | Bản kế tiếp |
| Đọc lại trạng thái Hải quan, thông báo | Bản kế tiếp |

## Chạy thử trên máy

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
python -m app.cli init
python -m app.cli tao-nguoi-dung ten_dang_nhap
uvicorn app.main:app --reload
# mở http://127.0.0.1:8000
pytest
```

## Đặt lên máy chủ (Việt Nam)

```bash
mkdir -p secret
export SESSION_SECRET=$(openssl rand -hex 32) POSTGRES_PASSWORD=$(openssl rand -hex 16)
docker compose up -d --build
docker compose exec web python -m app.cli tao-nguoi-dung ten_dang_nhap
```

Đặt Nginx hoặc Caddy phía trước để có HTTPS. Sao lưu hằng ngày cơ sở dữ liệu, thư mục `storage`
và tệp `secret/secret.key` (mất tệp khóa thì không giải mã được mật khẩu Hải quan).

## Cách dùng hằng ngày

1. Chọn cửa khẩu làm việc ở đầu trang (Phước Tân 45BDG01 hoặc Vàm Trảng Trâu 45BDG02).
2. **Lô khai → Tạo lô** cho ngày khai.
3. Dán các dòng từ Excel (hoặc tải file theo **file mẫu**). Mỗi dòng là một tờ khai hàng:
   `CCCD tài xế | Biển số | Số tờ khai hàng | Trọng lượng trên xe (kg) | Ngày tờ khai hàng | Trọng lượng tờ khai (kg) | ...`.
   Xe chở nhiều tờ khai: dòng sau để trống CCCD và biển số. Ngày và trọng lượng tờ khai hàng chỉ cần nhập lần đầu.
4. Tài xế hoặc xe chưa có trong danh mục: bấm **+ Thêm tài xế / + Thêm xe** trên dòng.
5. Tải chứng từ 5.4 (cho cả lô hoặc từng dòng), bấm **Kiểm tra lô**. Ô đỏ là lỗi Chặn, chữ vàng là Cảnh báo cần xác nhận.
6. Dòng **Sẵn sàng** được chụp dữ liệu; robot (bản kế tiếp) khai lần lượt các dòng này.

## Cấu trúc mã

```
app/
  models.py            mô hình dữ liệu (mục 3)
  normalize.py         chuẩn hóa (mục 5.1)
  services/to_khai.py  tra danh mục, dựng dữ liệu form 6 bước (mục 4), kiểm tra K01–K22
  services/lo.py       tạo lô, đọc bảng dán / Excel, kiểm tra lô
  services/excel.py    file mẫu nhập, template hàng hóa 5.4, báo cáo lô
  security.py          băm mật khẩu website, mã hóa mật khẩu Hải quan
  web/                 các trang (FastAPI + Jinja2)
tests/                 kiểm thử (dữ liệu giả, không dùng dữ liệu cá nhân thật)
```

## Ghi chú thiết kế

- **Tờ khai hàng** lưu thành danh mục riêng (số tờ khai 12 số, ngày, trọng lượng tờ khai). Dòng lô chỉ giữ
  số tờ khai và trọng lượng trên xe, nên một tờ khai chia nhiều xe được cộng dồn để kiểm tra K22.
- **Thời hạn giấy phép**: giấy phép 9748/UBND-NC khởi tạo với thời hạn cố định 31/12/2027, mọi tờ khai dùng chung
  ngày này. Xóa ô "Thời hạn cố định" trong danh mục Giấy phép thì hệ thống tự tính 31/12 của năm khai.
- **Xe Campuchia** không có số máy: để trống khi lưu, hệ thống ghi `NIL`. Xe Việt Nam ghi NIL bị chặn (K02).
- Dữ liệu cá nhân thật (CCCD, tên lái xe) không đưa vào repo.
