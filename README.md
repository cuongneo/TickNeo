# TickNeo — Nhắc Việc AI & Hằng Ngày (Windows + macOS + iPhone PWA)

<p align="center">
  <img src="icon-512.png" alt="TickNeo Logo" width="128" />
</p>

<p align="center">
  <a href="https://tickneo.cuongthethoi.com"><img src="https://img.shields.io/badge/Trang%20chủ-tickneo.cuongthethoi.com-f5c96b?style=for-the-badge" alt="Trang chủ" /></a>
  <a href="https://tickneo.cuongthethoi.com/app.html"><img src="https://img.shields.io/badge/Web%20App%20PWA-Đăng%20nhập-10b981?style=for-the-badge" alt="Đăng nhập Web App" /></a>
  <a href="https://github.com/cuongneo/TickNeo/releases/latest"><img src="https://img.shields.io/badge/Phiên%20bản-v2.3.0-38bdf8?style=for-the-badge" alt="Phiên bản v2.3.0" /></a>
  <img src="https://img.shields.io/badge/Bảo%20mật-Cloudflare%20Auth-a855f7?style=for-the-badge" alt="Cloudflare Auth" />
</p>

<p align="center">
  <img src="og-banner.png?v=2.3.0" alt="TickNeo — Hệ sinh thái phần mềm NeoC" width="100%" />
</p>

**TickNeo** là phần mềm nhắc việc 2-trong-1 gọn sạch, miễn phí và 0 quảng cáo dành cho **Windows** kết hợp **Web App PWA** cho **iPhone, iPad & macOS** — phát triển bởi **NeoC** ([cuongthethoi.com](https://www.cuongthethoi.com)):

1. **🤖 Tab 1 — `TickAI`:** Kết nối trực tiếp với các trợ lý AI (**Antigravity, Claude / Claude Code, ChatGPT / Codex, Cursor...**), tự động đọc & đồng bộ file `.md` (cả Bảng Markdown lẫn Checklist `- [ ]`) trong thư mục dự án, 1 chạm Copy Rule dạy AI và 1 chạm báo xong lại cho phiên chat AI.
2. **📅 Tab 2 — `Việc Hằng Ngày` (`TickDaily`):** Quản lý đầu việc cá nhân hằng ngày (Hôm nay / Sắp tới / Hộp thư / Đã xong), nhắc giờ bằng **Windows Toast**, lặp lại tự động, Subtasks và đẩy việc AI sang Hằng ngày chỉ với 1 chạm.

- 🌐 **Trang chủ chính thức:** [https://tickneo.cuongthethoi.com](https://tickneo.cuongthethoi.com)
- 🔐 **Web App PWA (iPhone / macOS / Máy khác):** [https://tickneo.cuongthethoi.com/app.html](https://tickneo.cuongthethoi.com/app.html)
- 🪟 **Tải Windows Setup (`v2.3.0`):** [TickNeo_Setup_v2.3.0.exe](https://github.com/cuongneo/TickNeo/releases/download/v2.3.0/TickNeo_Setup_v2.3.0.exe)
- 🍎 **Tải macOS Apple Silicon M1–M4 (`v2.3.0`):** [TickNeo_v2.3.0_macOS_AppleSilicon.dmg](https://github.com/cuongneo/TickNeo/releases/download/v2.3.0/TickNeo_v2.3.0_macOS_AppleSilicon.dmg)
- 🍎 **Tải macOS Intel (`v2.3.0`):** [TickNeo_v2.3.0_macOS_Intel.dmg](https://github.com/cuongneo/TickNeo/releases/download/v2.3.0/TickNeo_v2.3.0_macOS_Intel.dmg)

---

## Điểm nổi bật (`v2.3.0`)

- **🔐 Mã hóa đầu cuối E2E (`AES-256-GCM` + `PBKDF2` 120.000 vòng):** Tùy chọn đặt mật khẩu E2E mã hóa toàn bộ dữ liệu trước khi đẩy lên GitHub Secret Gist — tương thích 100% giữa Windows/macOS và iPhone WebApp PWA.
- **🌐 Tên miền xác thực riêng & Chế độ riêng tư (`👁️` / `Ctrl+Shift+P`):** Chuyển Cloudflare Auth Worker sang tên miền chính chủ `tickneo-auth.cuongthethoi.com` (tắt `workers.dev`), thêm nút làm mờ nội dung việc khi chia sẻ màn hình (rê chuột để xem).
- **🔍 Tìm kiếm toàn cục (`Ctrl+K`) & Kéo thả sắp xếp:** Tìm tức thì trên cả TickAI & Việc Hằng Ngày; kéo thả đổi thứ tự việc hằng ngày hoặc kéo thả thẻ việc vào thư mục để di chuyển nhanh.
- **🫧 Bong bóng tự mờ thông minh & Sao lưu JSON:** Bong bóng tự mờ xuống `55%` sau 5 giây không rê chuột (bám sát mép 8px, bật/tắt trong Cài đặt), bổ sung Xuất/Nhập sao lưu JSON an toàn (không xuất Token/khóa).

- **🫧 Bong bóng mở toàn bộ TickNeo dạng gọn nổi:** Bấm chuột trái vào bong bóng bật/ẩn thẳng giao diện TickNeo dạng gọn cạnh màn hình (hoặc chọn mở cửa sổ đầy đủ trong Cài đặt), **tự ẩn khi bấm ra vùng khác trên màn hình**, có **nút Ghim `📌`** để giữ đứng yên khi cần làm song song, **phím `Esc`** ẩn nhanh, nút `⤢ / ⤡` chuyển nhanh kích thước và **tự ghi nhớ kích thước bạn đã kéo**.
- **⚡ Nút vệ tinh Thêm nhanh khi rê chuột:** Rê chuột vào bong bóng tự thò ra nút `⚡` mở Thêm nhanh ngay bên cạnh (song song với `Ctrl+C × 2`, phím tắt `Ctrl+Alt+T` và menu chuột phải).
- **📱 Giao diện thẻ dọc tự thích nghi (< 980px):** Khi thu gọn hoặc kéo kích thước cửa sổ dưới `980px`, bảng TickAI tự chuyển sang dạng thẻ dọc thoáng đẹp, không bị bóp cột hướng dẫn.
- **☁️ Nút Đồng bộ 1 chạm ngoài thanh chính:** Bấm 1 chạm `☁️ Đồng bộ ngay` đồng bộ tức thì cả 3 tab + thư mục giữa Windows, macOS và iPhone.

- **🧙 Thiết lập 3 bước ngay lần mở đầu:** Chọn công cụ AI → Chọn thư mục Project → Chọn từng file `.md`/`.txt` hoặc bật **Tự động quét (Auto-Scan)** toàn bộ thư mục.
- **📋 1 chạm Copy Rule dạy AI:** Có sẵn mẫu chuẩn dán vào `GEMINI.md`, `CLAUDE.md`, `.cursorrules`, hoặc ChatGPT Custom Instructions để AI tự ghi việc ra file `.md` cho TickNeo đọc.
- **👀 File Watcher thời gian thực (0 tốn token):** AI vừa thêm việc vào file `.md` là TickNeo tự hiện lên màn hình trong vòng 3 giây.
- **⚡ Bảng báo cáo AI tức thì:** Tick xong việc là tự gom nhóm theo từng phiên chat và tạo sẵn câu lệnh báo xong 1 chạm copy.
- **📅 Tab Việc Hằng Ngày đầy đủ & gọn nhẹ:** Hôm nay / Sắp tới / Hộp thư / Đã xong, hẹn ngày giờ nhắc Windows Toast, lặp hằng ngày/tuần/tháng, việc con (Subtasks), và nút `📅` đẩy việc từ AI sang lịch hôm nay.
- **☁️ Đồng bộ Cloud riêng tư 2 chiều (AES-256-GCM):** Đồng bộ cả `TickAI` và `Việc Hằng Ngày` giữa Windows, iPhone và macOS qua Secret Gist riêng tư, đăng nhập nhanh bằng ID/Mật khẩu, Mã PIN 6 số hoặc Quét QR.

---

## Hướng dẫn cài đặt nhanh

### 1. Trên Windows 10 / 11 (64-bit)
1. Tải file cài đặt **[TickNeo_Setup_v2.3.0.exe](https://github.com/cuongneo/TickNeo/releases/download/v2.3.0/TickNeo_Setup_v2.3.0.exe)**.
2. Nếu Windows SmartScreen hiện cảnh báo xanh do phần mềm cá nhân miễn phí chưa mua chứng chỉ EV, bấm **More info → Run anyway** (đối chiếu mã SHA-256 bên dưới).
3. Bấm **Cài đặt** — bộ cài tự tạo biểu tượng Desktop/Start Menu, kế thừa cài đặt cũ từ `ViecCanLam` và đăng ký gỡ cài đặt chuẩn Windows.

### 2. Trên macOS (Apple Silicon M1–M4 & Intel)
1. Tải đúng bản `.dmg` cho máy Mac của bạn ([Apple Silicon](https://github.com/cuongneo/TickNeo/releases/download/v2.3.0/TickNeo_v2.3.0_macOS_AppleSilicon.dmg) hoặc [Intel](https://github.com/cuongneo/TickNeo/releases/download/v2.3.0/TickNeo_v2.3.0_macOS_Intel.dmg)).
2. Mở file `.dmg` và kéo **TickNeo.app** vào thư mục **Applications**.
3. Lần đầu mở (vượt cảnh báo macOS Gatekeeper cho app cá nhân miễn phí), mở **Terminal** và chạy đúng 1 dòng:
   ```bash
   xattr -cr /Applications/TickNeo.app
   ```

### 3. Trên iPhone / iPad (Web App PWA)
1. Mở **Safari** và truy cập [https://tickneo.cuongthethoi.com/app.html](https://tickneo.cuongthethoi.com/app.html).
2. Đăng nhập bằng tài khoản Cloud hoặc kết nối **Gist ID / GitHub Token** cá nhân (hoặc quét **Mã QR** từ app máy tính).
3. Bấm **Chia sẻ → Thêm vào Màn hình chính** để dùng như ứng dụng độc lập.

---

## Mã kiểm tra SHA-256 (`v2.3.0`)

| File phát hành | Dung lượng | SHA-256 |
| :--- | :---: | :--- |
| `TickNeo_Setup_v2.3.0.exe` | `51.10 MB` | `DF2B690A71DDFA24136D969A479201993B548A9462CBE652A998EE18A6034921` |
| `TickNeo_v2.3.0_macOS_AppleSilicon.dmg` | `31.89 MB` | `E10F2E9744F8315AF45ED73DE27C20C172C7D7374FFE921A49620EB50253F364` |
| `TickNeo_v2.3.0_macOS_Intel.dmg` | `31.86 MB` | `E09F54FD6E8026DD3FF71A208B232C2C81C0C623690AE97C323F3677C5387B0C` |

---

## Hệ sinh thái phần mềm NeoC

- ✅ **[TickNeo](https://tickneo.cuongthethoi.com)** — Nhắc việc AI (`TickAI`) & Quản lý việc hằng ngày (`TickDaily`) cho Windows / iPhone / macOS.
- 🧹 **[SweepNeo](https://sweepneo.cuongthethoi.com)** — Dọn dẹp rác máy tính an toàn cho Windows & macOS, mặc định chuyển vào Thùng rác.
- ☁️ **[KeepDriveNeo](https://keepdriveneo.cuongthethoi.com)** — Quản lý & chuyển dữ liệu Google Drive / Đa Cloud cục bộ, chống mất điện.
- 🔗 **[Bio & Hệ thống kênh NeoC](https://bio.cuongthethoi.com)** · 🌐 **[cuongthethoi.com](https://www.cuongthethoi.com)**

---

## ☕ Ủng hộ tác giả (NeoC)

- ☕ Ủng hộ qua QR: [bio.cuongthethoi.com](https://bio.cuongthethoi.com/)
- ☕ [Buy Me a Coffee](https://buymeacoffee.com/cuongthethoi)
- 💙 [PayPal](https://paypal.me/cuongneo)
