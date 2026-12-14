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
| Robot Playwright khai 6 bước, chống trùng, thử lại, tạm dừng (mục 7); đã chạy trên trang giả lập, **chưa thử trên kv17 thật** | Có |
| Đọc ảnh giấy tờ trên máy chủ (Tesseract + OpenCV): CCCD (cả QR), CMND Campuchia (MRZ), đăng ký xe VN/rơ moóc/Campuchia, cắt và nén ảnh < 300 KB (mục 6.1) | Có |
| Địa chỉ Khmer: danh mục 25 tỉnh; cần nạp danh mục huyện/xã; dịch máy offline (NLLB) | Một phần |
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
6. Dòng **Sẵn sàng** được chụp dữ liệu. Bấm **Khai tự động** để robot khai lần lượt; dòng lỗi xem nhật ký, sửa rồi **Chạy lại dòng** hoặc **Đánh dấu khai tay**.

## Đọc ảnh giấy tờ

- Trang **Thêm từ ảnh giấy tờ** (link trong form Thêm tài xế / Thêm phương tiện và trên dòng lô thiếu danh mục).
- Ảnh được cắt sát khung, xoay thẳng, nén JPEG dưới 300 KB (ảnh này dùng đính kèm bước 6); ảnh gốc giữ lại để đối chiếu.
- Chữ đọc bằng Tesseract cài trên máy chủ (gói `vie`, `khm`, `eng`), không gửi ra ngoài. Kết quả điền sẵn vào form,
  ô chưa đọc được hoặc cần xem lại tô vàng; chỉ khi bấm Lưu mới vào danh mục.
- CMND Campuchia đọc 3 dòng MRZ và kiểm tra chữ số kiểm tra; ngày cấp đọc số Khmer, không được thì lấy hết hạn trừ 10 năm.
- Địa chỉ Khmer tra danh mục địa danh: mặc định có 25 tỉnh/thành; nạp thêm cấp huyện, xã vào
  `data/dia_danh_campuchia.csv` (cột `khmer,latin,cap`, đường dẫn đổi bằng `DIA_DANH_CSV`).

## Robot khai kv17

- Tiến trình riêng: `python -m app.robot.worker` (trong docker-compose là dịch vụ `robot`). Chạy đúng một tiến trình.
- Trên trang lô bấm **Khai tự động**: các dòng Sẵn sàng vào hàng đợi, robot đăng nhập bằng tài khoản PTVTXNC
  của người dùng, khai lần lượt từng xe, nghỉ 3–5 giây giữa hai xe. **Tạm dừng robot** thì robot xong xe đang khai rồi dừng.
- Mỗi xe: kiểm tra phiên → tra cứu chống trùng → mở form → điền 6 bước (đọc lại từng ô so với dữ liệu) →
  đính kèm 5.1–5.4 → **Lưu và nộp tờ khai** (lô chạy thử: Lưu nháp) → đọc số tờ khai, chụp màn hình, ghi nhật ký.
- Lỗi: theo bảng mục 7.4 (lỗi dữ liệu không thử lại; mạng chậm thử lại sau 30 giây, 2 phút, 5 phút;
  form đổi hoặc trang đăng nhập có xác minh thì dừng cả lô; 3 xe liên tiếp lỗi hệ thống thì tạm dừng).
- Vị trí các ô trên form nằm ở `app/robot/form_kv17.json`. Các ô đánh dấu `"xac_nhan_vi_tri": false` mới suy từ
  file Excel, cần đối chiếu form thật. Khi Hải quan đổi giao diện chỉ sửa file này.
- Trước khi chạy thật: tạo một lô **chạy thử (lưu nháp)** với 1 xe, kiểm tra trên PTVTXNC, chỉnh `form_kv17.json` nếu cần.
- Kiểm thử robot dùng trang giả lập `tests/mock_kv17` (không phải giao diện thật). Nếu Chromium không ở chỗ mặc định,
  đặt `PTXNC_CHROMIUM_PATH`.

## Cấu trúc mã

```
app/
  models.py            mô hình dữ liệu (mục 3)
  normalize.py         chuẩn hóa (mục 5.1)
  services/to_khai.py  tra danh mục, dựng dữ liệu form 6 bước (mục 4), kiểm tra K01–K22
  services/lo.py       tạo lô, đọc bảng dán / Excel, kiểm tra lô
  services/excel.py    file mẫu nhập, template hàng hóa 5.4, báo cáo lô
  security.py          băm mật khẩu website, mã hóa mật khẩu Hải quan
  ocr/                 cắt ảnh, Tesseract, trích trường từng loại giấy tờ, địa chỉ Khmer
  robot/kv17.py        điều khiển trang PTVTXNC (Playwright)
  robot/form_kv17.json cấu hình vị trí ô trên form (mục 7.3)
  robot/chay.py        hàng đợi, khóa dòng, chống trùng, thử lại, tạm dừng (mục 7.2, 7.4)
  robot/worker.py      tiến trình robot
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
