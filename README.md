# Dây chuyền sản xuất ảnh học tiếng Trung

Mỗi ngày tạo một bộ ảnh dạy tiếng Trung cho người Việt: AI (Gemini) viết nội dung và tự soát lỗi, AI (Cloudflare Flux) vẽ hình, còn chữ Hán, pinyin và tiếng Việt do code ghép bằng font nên luôn đúng dấu.

## Cài đặt nhanh

1. Cài [Python 3.10 trở lên](https://www.python.org/downloads/) (Windows: tích ô *Add Python to PATH*).
2. Tải code: bấm **Code > Download ZIP** rồi giải nén, hoặc dùng `git clone`.
3. Mở Terminal tại thư mục đó và chạy `pip install -r requirements.txt`.
4. Chép `.env.example` thành `.env`, điền khóa Gemini và Cloudflare **của bạn** (đều miễn phí).
5. Chạy `python run.py all`. Kết quả nằm trong thư mục `out/`.

Cách lấy khóa, duyệt và sửa ảnh, chạy tự động, đổi màu, logo và lời văn: xem [HUONG_DAN.md](HUONG_DAN.md).

## Lưu ý

- Cuối tuần lệnh `all` sẽ nghỉ. Muốn làm cả cuối tuần, đổi `lam_cuoi_tuan: true` trong `config.yaml`.
- Logo, dòng ưu đãi, tin nhắn và lời nhắc cho AI đang viết riêng cho app Hanzii. Dùng cho thương hiệu khác thì sửa `config.yaml`, thư mục `prompts/` và `assets/hanzii_logo.png`.
- Không đưa file `.env` lên mạng hoặc gửi cho người khác.
