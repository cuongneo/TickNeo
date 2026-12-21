# TickNeo — Nhắc Việc AI & Hằng Ngày (Windows + macOS + iPhone PWA)

<p align="center">
  <img src="icon-512.png" alt="TickNeo Logo" width="128" />
</p>

<p align="center">
  <a href="https://tickneo.cuongthethoi.com"><img src="https://img.shields.io/badge/Trang%20chủ-tickneo.cuongthethoi.com-f5c96b?style=for-the-badge" alt="Trang chủ" /></a>
  <a href="https://tickneo.cuongthethoi.com/app.html"><img src="https://img.shields.io/badge/Web%20App%20PWA-Đăng%20nhập-10b981?style=for-the-badge" alt="Đăng nhập Web App" /></a>
  <a href="https://github.com/cuongneo/TickNeo/releases/latest"><img src="https://img.shields.io/badge/Phiên%20bản-v2.2.0-38bdf8?style=for-the-badge" alt="Phiên bản v2.2.0" /></a>
  <img src="https://img.shields.io/badge/Bảo%20mật-Cloudflare%20Auth-a855f7?style=for-the-badge" alt="Cloudflare Auth" />
</p>

<p align="center">
  <img src="og-banner.png" alt="TickNeo — Hệ sinh thái phần mềm NeoC" width="100%" />
</p>

**TickNeo** là phần mềm nhắc việc 2-trong-1 gọn sạch, miễn phí và 0 quảng cáo dành cho **Windows** kết hợp **Web App PWA** cho **iPhone, iPad & macOS** — phát triển bởi **NeoC** ([cuongthethoi.com](https://www.cuongthethoi.com)):

1. **🤖 Tab 1 — `TickAI`:** Kết nối trực tiếp với các trợ lý AI (**Antigravity, Claude / Claude Code, ChatGPT / Codex, Cursor...**), tự động đọc & đồng bộ file `.md` (cả Bảng Markdown lẫn Checklist `- [ ]`) trong thư mục dự án, 1 chạm Copy Rule dạy AI và 1 chạm báo xong lại cho phiên chat AI.
2. **📅 Tab 2 — `Việc Hằng Ngày` (`TickDaily`):** Quản lý đầu việc cá nhân hằng ngày (Hôm nay / Sắp tới / Hộp thư / Đã xong), nhắc giờ bằng **Windows Toast**, lặp lại tự động, Subtasks và đẩy việc AI sang Hằng ngày chỉ với 1 chạm.

- 🌐 **Trang chủ chính thức:** [https://tickneo.cuongthethoi.com](https://tickneo.cuongthethoi.com)
- 🔐 **Web App PWA (iPhone / macOS / Máy khác):** [https://tickneo.cuongthethoi.com/app.html](https://tickneo.cuongthethoi.com/app.html)
- 🪟 **Tải Windows Setup (`v2.2.0`):** [TickNeo_Setup_v2.2.0.exe](https://github.com/cuongneo/TickNeo/releases/download/v2.2.0/TickNeo_Setup_v2.2.0.exe)
- 🍎 **Tải macOS Apple Silicon M1–M4 (`v2.2.0`):** [TickNeo_v2.2.0_macOS_AppleSilicon.dmg](https://github.com/cuongneo/TickNeo/releases/download/v2.2.0/TickNeo_v2.2.0_macOS_AppleSilicon.dmg)
- 🍎 **Tải macOS Intel (`v2.2.0`):** [TickNeo_v2.2.0_macOS_Intel.dmg](https://github.com/cuongneo/TickNeo/releases/download/v2.2.0/TickNeo_v2.2.0_macOS_Intel.dmg)

---

## Điểm nổi bật (`v2.2.0`)

- **🫧 Bong bóng nổi & Thêm nhanh từ Zalo / mọi phần mềm:** Bong bóng tròn trong suốt đếm việc trên màn hình (tự mờ, bám mép, tự ẩn khi toàn màn hình), phím tắt toàn cục `Ctrl+Alt+T` và bấm copy 2 lần (`Ctrl+C × 2`) để hiện nút thêm nhanh — tự bắt tiêu đề, ghi chú và giờ/ngày tiếng Việt (`14h30`, `ngày mai`, `25/12`).
- **☁️ Nút Đồng bộ 1 chạm ngoài thanh chính:** Bấm 1 chạm `☁️ Đồng bộ ngay` đồng bộ tức thì cả 2 tab + thư mục giữa Windows, macOS và iPhone.

- **🧙 Thiết lập 3 bước ngay lần mở đầu:** Chọn công cụ AI → Chọn thư mục Project → Chọn từng file `.md`/`.txt` hoặc bật **Tự động quét (Auto-Scan)** toàn bộ thư mục.
- **📋 1 chạm Copy Rule dạy AI:** Có sẵn mẫu chuẩn dán vào `GEMINI.md`, `CLAUDE.md`, `.cursorrules`, hoặc ChatGPT Custom Instructions để AI tự ghi việc ra file `.md` cho TickNeo đọc.
- **👀 File Watcher thời gian thực (0 tốn token):** AI vừa thêm việc vào file `.md` là TickNeo tự hiện lên màn hình trong vòng 3 giây.
- **⚡ Bảng báo cáo AI tức thì:** Tick xong việc là tự gom nhóm theo từng phiên chat và tạo sẵn câu lệnh báo xong 1 chạm copy.
- **📅 Tab Việc Hằng Ngày đầy đủ & gọn nhẹ:** Hôm nay / Sắp tới / Hộp thư / Đã xong, hẹn ngày giờ nhắc Windows Toast, lặp hằng ngày/tuần/tháng, việc con (Subtasks), và nút `📅` đẩy việc từ AI sang lịch hôm nay.
- **☁️ Đồng bộ Cloud riêng tư 2 chiều (AES-256-GCM):** Đồng bộ cả `TickAI` và `Việc Hằng Ngày` giữa Windows, iPhone và macOS qua Secret Gist riêng tư, đăng nhập nhanh bằng ID/Mật khẩu, Mã PIN 6 số hoặc Quét QR.

---

## Hướng dẫn cài đặt nhanh

### 1. Trên Windows 10 / 11 (64-bit)
1. Tải file cài đặt **[TickNeo_Setup_v2.2.0.exe](https://github.com/cuongneo/TickNeo/releases/download/v2.2.0/TickNeo_Setup_v2.2.0.exe)**.
2. Nếu Windows SmartScreen hiện cảnh báo xanh do phần mềm cá nhân miễn phí chưa mua chứng chỉ EV, bấm **More info → Run anyway** (đối chiếu mã SHA-256 bên dưới).
3. Bấm **Cài đặt** — bộ cài tự tạo biểu tượng Desktop/Start Menu, kế thừa cài đặt cũ từ `ViecCanLam` và đăng ký gỡ cài đặt chuẩn Windows.

### 2. Trên macOS (Apple Silicon M1–M4 & Intel)
1. Tải đúng bản `.dmg` cho máy Mac của bạn ([Apple Silicon](https://github.com/cuongneo/TickNeo/releases/download/v2.2.0/TickNeo_v2.2.0_macOS_AppleSilicon.dmg) hoặc [Intel](https://github.com/cuongneo/TickNeo/releases/download/v2.2.0/TickNeo_v2.2.0_macOS_Intel.dmg)).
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

## Mã kiểm tra SHA-256 (`v2.2.0`)

| File phát hành | Dung lượng | SHA-256 |
| :--- | :---: | :--- |
| `TickNeo_Setup_v2.2.0.exe` | `47.36 MB` | `C5315DF46647625406F1503222F98E09B0D0A7E0E432696E6B0C94AA6FDCCAA5` |
| `TickNeo_v2.2.0_macOS_AppleSilicon.dmg` | `27.65 MB` | `B4DEA41CF30A8057935B49923E6CF461DE9FD5A6ECDFE37CFF225072C79CF839` |
| `TickNeo_v2.2.0_macOS_Intel.dmg` | `29.30 MB` | `3881E0E3A019913AF72848202A6817A6743D3E08C04126765EE52D7EE17CAB30` |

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
