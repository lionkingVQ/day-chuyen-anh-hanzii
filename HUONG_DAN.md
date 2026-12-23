# Dây chuyền ảnh thành ngữ tiếng Trung (miễn phí)

Mỗi ngày tạo 1 bộ ảnh: **N ảnh thành ngữ** + **2 ảnh CTA Hanzii** (1 ảnh ghi chữ "CODE" trong ô, 1 ảnh để trống ô để nhân viên tự ghép mã thật).
Tất cả công cụ đều miễn phí.

```
Chủ đề ──► [1] Gemini viết nội dung ──► [1b] Gemini tự soát lỗi ──► pinyin chuẩn (pypinyin)
                         │ content.json (bạn mở ra sửa được)
                         ▼
           [2] AI vẽ nhân vật, KHÔNG vẽ chữ (Cloudflare Flux, dự phòng Pollinations)
                         ▼
           [3] Code ghép chữ Hán, pinyin, nghĩa, câu chốt lên template + 2 ảnh CTA
                         ▼
           [4] xem_truoc.html để duyệt  ──►  final/ + file .zip + caption.txt
```

Vì sao tách hình và chữ: AI vẽ chữ Hán và dấu tiếng Việt rất hay sai. Ở đây AI chỉ vẽ người,
còn chữ do code viết bằng font, nên luôn đúng và bố cục cả bộ luôn đồng nhất. Phong cách vẽ
được bốc ngẫu nhiên mỗi ngày (risograph, chibi, thủy mặc, pop art, giấy cắt, anime 90s), thêm bớt trong `config.yaml`.

---

## 0. Từ 22/12/2026: làm theo lịch content Hanzii

`python run.py all` (Task Scheduler chạy 9:00 mỗi ngày) giờ làm như sau:
- **Thứ 7, Chủ nhật:** nghỉ, không làm, không gửi.
- **Thứ 2 – Thứ 6:** đọc dòng có *Ngày đăng* = hôm nay trong tab **Content Calendar** của Google Sheet (ID sheet điền ở `LICH_SHEET_ID` trong `.env`, để trống thì ngày nào cũng làm bộ thành ngữ; cài đặt khác ở `config.yaml`, mục `lich`). Sheet phải để chia sẻ "Bất kỳ ai có đường liên kết đều xem được". Bản đọc gần nhất lưu ở `data/calendar_cache.csv`, mất mạng thì dùng bản này.
  - AI viết chữ cho từng slide theo cột Direction (số slide theo cột Format), tự soát lỗi, rồi vẽ 1 ảnh nền không chữ theo cột Mood (Gemini nhìn lại ảnh, có chữ thì vẽ lại).
  - Kết quả ở `out/CN-YYYYMMDD_HANZII/`: `S01.png…` (1440×1920) + 2 ảnh CTA cuối, `caption.txt` (có chỗ `[MÃ_AFF]`), `tin_nhan.txt` (tin gửi nhóm), `qc.txt` (PASS / NEED REVIEW), `xem_truoc.html`, file zip.
  - **Bài "Tính năng app":** chỉ làm khi có ảnh chụp màn hình Hanzii thật trong `assets/tinh_nang/YYYY-MM-DD/`, không thì bỏ qua (không bao giờ vẽ giao diện giả).
  - Ngày không có trong lịch: làm bộ thành ngữ như cũ.
- Sửa chữ: mở `content.json` trong thư mục đó, sửa, rồi `python run.py lich --date YYYY-MM-DD --ghep`.
- Làm trước cho 1 ngày: `python run.py lich --date 2026-12-28`.

## 1. Cài đặt (làm 1 lần, ~10 phút)

1. Cài **Python 3.10 trở lên**: https://www.python.org/downloads/ (Windows: nhớ tích ô *Add Python to PATH*).
2. Tải code về: bấm **Code > Download ZIP** trên trang GitHub rồi giải nén, hoặc dùng `git clone`. Mở Terminal / Command Prompt tại thư mục đó, chạy:
   ```
   pip install -r requirements.txt
   ```

## 2. Lấy khóa miễn phí (làm 1 lần)

Đổi tên file `.env.example` thành `.env` rồi điền 3 dòng:

| Dòng | Lấy ở đâu |
|---|---|
| `GEMINI_API_KEY` | Vào https://aistudio.google.com/apikey , đăng nhập Google, bấm **Create API key**. Không cần thẻ. |
| `CLOUDFLARE_ACCOUNT_ID` | Tạo tài khoản free ở https://dash.cloudflare.com , vào **AI > Workers AI**, bấm **Use REST API**: Account ID hiện ở đó. |
| `CLOUDFLARE_API_TOKEN` | Cùng trang đó bấm **Create a Workers AI API Token** rồi copy token. |

Hạn mức miễn phí: Cloudflare cho 10.000 "neurons"/ngày, tương đương khoảng 150–200 ảnh Flux, thừa sức cho 1 bộ/ngày kể cả vẽ lại nhiều lần.
Nếu chưa có khóa Cloudflare, chương trình tự chuyển sang Pollinations (không cần khóa nhưng chậm: ~45 giây/ảnh).
Gemini free đủ cho vài bộ mỗi ngày; nếu báo hết hạn mức thì đợi vài phút hoặc sang ngày hôm sau.

Các dòng còn lại trong `.env` là tùy chọn: `LICH_SHEET_ID` để làm theo lịch content, nhóm `CHAT_...` để gửi ảnh vào nhóm eChat bằng `python send_chat.py`.

> Giữ file `.env` riêng tư, không gửi cho ai và không đưa lên mạng.

## 3. Quy trình hằng ngày

### Cách nhanh: 1 lệnh
```
python run.py all
```
Không cần nghĩ chủ đề: AI tự chọn một chủ đề mới mỗi ngày (gần gũi giới trẻ, ưu tiên hợp dịp lễ, mùa thi, Tết…) và không lặp lại chủ đề đã dùng (lưu ở `data/used_themes.txt`). Chủ đề hôm đó được ghi vào `out/<ngày>/chu_de.txt`.
Muốn tự đặt thì thêm `--theme`, vd `python run.py all --theme "dân văn phòng nghiện trà sữa"`. Không cần nhập mã: ảnh CTA để trống ô mã để nhân viên tự ghép.

### Cách kỹ: từng bước có duyệt
| Bước | Lệnh | Bạn làm gì |
|---|---|---|
| 1. Viết nội dung | `python run.py content` (hoặc thêm `--theme "..."`) | Đọc kết quả in ra. Muốn sửa câu, mở `out/<ngày>/content.json` sửa trực tiếp (sửa chữ Hán thì pinyin tự tính lại). |
| 2. Vẽ hình | `python run.py images` | Chờ. Ảnh gốc nằm ở `out/<ngày>/art/`. |
| 3. Ghép & xuất | `python run.py compose` | Mở `out/<ngày>/xem_truoc.html` bằng trình duyệt để duyệt. |
| 4. Sửa lẻ | `python run.py redo 2 4` | Vẽ lại hình số 2 và 4 rồi ghép lại. |
| | sửa `content.json` rồi `python run.py compose` | Đổi chữ mà giữ nguyên hình. |

Kết quả cuối nằm ở `out/<ngày>/final/` (đánh số theo thứ tự đăng) và file `bo_anh_<ngày>.zip`.
`tin_nhan.txt` là tin nhắn gửi vào nhóm (mẫu sửa ở `config.yaml`, mục `tin_nhan`); `caption.txt` gồm tin nhắn đó và phần giải thích từng thành ngữ.
Ảnh khổ dọc 3:4 (1080 × 1440), màu và font theo quy định cho Hanzii.

### Trang duyệt sẽ cảnh báo khi
- pinyin của AI khác pinyin của thư viện chuẩn (thường do chữ đa âm) → xem lại;
- bước tự soát lỗi đã phải sửa thành ngữ / câu chốt → đọc ghi chú.

Thành ngữ đã dùng được lưu vào `data/used_idioms.txt`, chủ đề vào `data/used_themes.txt`, nên các ngày sau không bị trùng.

## 4. Tùy chỉnh (chỉ sửa `config.yaml`)
- `so_anh_moi_ngay`: số ảnh nội dung mỗi bộ.
- `chu_de_tu_dong`: `true` = AI tự chọn chủ đề (mặc định); `false` = xoay vòng theo danh sách `chu_de`.
- `chu_de`: danh sách chủ đề dự phòng. Giọng chọn chủ đề sửa ở `prompts/chon_chu_de.txt`.
- `phong_cach` / `danh_sach_phong_cach`: cố định 1 phong cách hoặc để `random`; thêm phong cách mới bằng 1 dòng mô tả tiếng Anh.
- `bang_mau`: các bộ màu nền / chữ Hán / khung.
- `anh_nen`: nếu designer có sẵn ảnh nền đẹp (như bộ mẫu), đặt file vào `assets/` và ghi đường dẫn ở đây.
- `cta`: dòng ưu đãi, chữ trong ô (mặc định "CODE"), dòng hướng dẫn nhập mã, logo. **Nên thay `assets/hanzii_logo.png` bằng file logo PNG nền trong suốt chính thức** từ Hanzii (logo hiện tại được cắt từ ảnh mẫu).
- Giọng văn câu chốt: sửa `prompts/viet_noi_dung.txt` (thêm ví dụ câu bạn thích là AI bắt chước rất nhanh).

## 5. (Tùy chọn) Tự chạy mỗi sáng bằng GitHub Actions – miễn phí
1. Tạo 1 repo **private** trên GitHub, đưa thư mục này lên (file `.env` không bị đưa lên).
2. Repo > Settings > Secrets and variables > Actions: thêm 3 secret giống file `.env`.
3. Vào tab **Actions**, chọn workflow, bấm **Run workflow** (có thể gõ chủ đề tùy ý), chạy xong thì tải file `bo-anh`.
   Muốn tự chạy 6h sáng mỗi ngày: bỏ dấu `#` ở 2 dòng `schedule` trong `.github/workflows/daily.yml`.

Trên Windows cũng có thể dùng Task Scheduler gọi `chay_hang_ngay.bat` mỗi ngày: file này tạo ảnh rồi gửi vào nhóm eChat (cần điền nhóm `CHAT_...` trong `.env`).

## Cấu trúc thư mục
```
run.py                 lệnh chính
config.yaml            mọi cài đặt
prompts/               lời nhắc cho AI (chọn chủ đề, viết nội dung, soát lỗi)
idiomgen/              code: content.py, images.py, compose.py, preview.py
fonts/                 font miễn phí (đang dùng: Ma Shan Zheng, Be Vietnam Pro, Baloo 2 cho pinyin – giấy phép OFL)
assets/hanzii_logo.png logo cho ảnh CTA
out/<ngày>/            kết quả từng ngày
```
