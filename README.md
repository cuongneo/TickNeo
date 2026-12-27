# TickNeo — Nhắc Việc AI & Hằng Ngày (Windows + macOS + iPhone PWA)

<p align="center">
  <img src="icon-512.png" alt="TickNeo Logo" width="128" />
</p>

<p align="center">
  <a href="https://tickneo.cuongthethoi.com"><img src="https://img.shields.io/badge/Trang%20chủ-tickneo.cuongthethoi.com-f5c96b?style=for-the-badge" alt="Trang chủ" /></a>
  <a href="https://tickneo.cuongthethoi.com/app.html"><img src="https://img.shields.io/badge/Web%20App%20PWA-Đăng%20nhập-10b981?style=for-the-badge" alt="Đăng nhập Web App" /></a>
  <a href="https://github.com/cuongneo/TickNeo/releases/latest"><img src="https://img.shields.io/badge/Phiên%20bản-v2.3.3-38bdf8?style=for-the-badge" alt="Phiên bản v2.3.3" /></a>
  <img src="https://img.shields.io/badge/Bảo%20mật-Inno%20Setup%206%20%2B%20E2E-a855f7?style=for-the-badge" alt="Inno Setup 6 & E2E" />
</p>

<p align="center">
  <img src="og-banner.png?v=2.3.0" alt="TickNeo — Hệ sinh thái phần mềm NeoC" width="100%" />
</p>

**TickNeo** là phần mềm nhắc việc 2-trong-1 gọn sạch, miễn phí và 0 quảng cáo dành cho **Windows & macOS** kết hợp **Web App PWA** cho **iPhone, iPad & trình duyệt** — phát triển bởi **NeoC** ([cuongthethoi.com](https://www.cuongthethoi.com)):

1. **🤖 Tab 1 — `TickAI`:** Kết nối trực tiếp với các trợ lý AI (**Antigravity, Claude / Claude Code, ChatGPT / Codex, Cursor...**), tự động đọc & đồng bộ file `.md` (cả Bảng Markdown lẫn Checklist `- [ ]`) trong thư mục dự án, 1 chạm Copy Rule dạy AI và 1 chạm báo xong lại cho phiên chat AI.
2. **📅 Tab 2 — `Việc Hằng Ngày` (`TickDaily`):** Quản lý đầu việc cá nhân hằng ngày (Hôm nay / Sắp tới / Hộp thư / Đã xong), nhắc giờ gốc (**Windows Toast / macOS Notification**), lặp lại tự động, Subtasks, kéo thả sắp xếp & đẩy việc AI sang Hằng ngày chỉ với 1 chạm.

- 🌐 **Trang chủ chính thức:** [https://tickneo.cuongthethoi.com](https://tickneo.cuongthethoi.com)
- 🔐 **Web App PWA (iPhone / macOS / Máy khác):** [https://tickneo.cuongthethoi.com/app.html](https://tickneo.cuongthethoi.com/app.html)
- 🛡️ **Chính sách bảo mật:** [SECURITY.md](SECURITY.md) · [privacy.html](https://tickneo.cuongthethoi.com/privacy.html) · [llms.txt](https://tickneo.cuongthethoi.com/llms.txt)
- 🪟 **Tải Windows Setup (`v2.3.3` · Inno Setup 6):** [TickNeo_Setup_v2.3.3.exe](https://github.com/cuongneo/TickNeo/releases/download/v2.3.3/TickNeo_Setup_v2.3.3.exe)
- 🍎 **Tải macOS Apple Silicon M1–M4 (`v2.3.3`):** [TickNeo_v2.3.3_macOS_AppleSilicon.dmg](https://github.com/cuongneo/TickNeo/releases/download/v2.3.3/TickNeo_v2.3.3_macOS_AppleSilicon.dmg)
- 🍎 **Tải macOS Intel (`v2.3.3`):** [TickNeo_v2.3.3_macOS_Intel.dmg](https://github.com/cuongneo/TickNeo/releases/download/v2.3.3/TickNeo_v2.3.3_macOS_Intel.dmg)

---

## Điểm mới nổi bật (`v2.3.3`)

- **📦 Bộ cài Windows chuẩn Inno Setup 6 (`--onedir --noupx` + `VersionInfo`):** Giảm dung lượng từ `51.11 MB` còn **`33.30 MB`**, loại bỏ hoàn toàn file `.bat` / `cmd` gỡ cài đặt cũ, quét **Windows Defender sạch 0 mối đe dọa**, cài đè giữ nguyên 100% dữ liệu người dùng.
- **🫧 Bong bóng nổi tự thoát sạch (`--parent-pid` watchdog):** Tự động thoát ngay khi tiến trình chính TickNeo đóng/nâng cấp/gỡ cài đặt — chấm dứt hoàn toàn bong bóng nổi mồ côi.
- **🔐 Siết bảo mật chiều sâu:** Tắt hoàn toàn Swagger/ReDoc/OpenAPI (`404`), bắt buộc `X-TickNeo-Token` cho `/api/info`, chặn DNS Rebinding / CSRF / `Sec-Fetch-Site: cross-site`, gắn đầy đủ Security Headers (`nosniff`, `DENY`, `no-referrer`, `no-store`), khóa quyền ACL thư mục dữ liệu (`icacls` / `0700`-`0600`), chuẩn hóa cập nhật **SemVer**, và vá XSS / kiểm tra Gist ID trên PWA & Cloudflare Auth Worker.
- **🔍 Sửa lỗi Tìm nhanh `Ctrl+K` trên Desktop:** Sửa lỗi `ReferenceError` khi mở hộp tìm kiếm toàn cục và đồng bộ số lượng bản ghi sau khi nhập sao lưu JSON.
- **🍏 Chuẩn macOS CI (`codesign --verify --deep --strict`):** Build tự động song song Apple Silicon & Intel trên kho Private, chạy `unittest` trước khi đóng `.dmg` kèm hướng dẫn Gatekeeper song ngữ.

---

## Hướng dẫn cài đặt nhanh

### 1. Trên Windows 10 / 11 (64-bit)
1. Tải **[TickNeo_Setup_v2.3.3.exe](https://github.com/cuongneo/TickNeo/releases/download/v2.3.3/TickNeo_Setup_v2.3.3.exe)** (`33.30 MB`).
2. Nếu Windows SmartScreen hiện cảnh báo do phần mềm cá nhân miễn phí chưa mua chứng chỉ ký số thương mại, bấm **More info → Run anyway** (đối chiếu mã SHA-256 bên dưới).
3. Chạy trình cài đặt **Inno Setup 6** — tự nâng cấp sạch, dọn mục cũ và giữ nguyên 100% dữ liệu của bạn.

### 2. Trên macOS (Apple Silicon M1–M4 & Intel)
1. Tải đúng bản `.dmg` cho máy Mac của bạn ([Apple Silicon](https://github.com/cuongneo/TickNeo/releases/download/v2.3.3/TickNeo_v2.3.3_macOS_AppleSilicon.dmg) hoặc [Intel](https://github.com/cuongneo/TickNeo/releases/download/v2.3.3/TickNeo_v2.3.3_macOS_Intel.dmg)).
2. Mở file `.dmg` và kéo **TickNeo.app** vào thư mục **Applications**.
3. Lần đầu mở (vượt cảnh báo macOS Gatekeeper), mở **Terminal** và chạy:
   ```bash
   xattr -cr /Applications/TickNeo.app
   ```

### 3. Trên iPhone / iPad (Web App PWA)
1. Mở **Safari** và truy cập [https://tickneo.cuongthethoi.com/app.html](https://tickneo.cuongthethoi.com/app.html).
2. Đăng nhập bằng tài khoản Cloud hoặc kết nối **Gist ID / GitHub Token** cá nhân (hoặc quét **Mã QR** từ app máy tính).
3. Bấm **Chia sẻ → Thêm vào Màn hình chính** để dùng như ứng dụng độc lập.

---

## Mã kiểm tra SHA-256 (`v2.3.3`)

| File phát hành | Dung lượng | SHA-256 |
| :--- | :---: | :--- |
| `TickNeo_Setup_v2.3.3.exe` | `33.30 MB` | `F07E289561D4B46FD847A2D11F12911F0D5F4AB5A56DAE9DD92CC4DD1700CB78` |
| `TickNeo_v2.3.3_macOS_AppleSilicon.dmg` | `31.30 MB` | `0B1037E7DA6C776EE22E279DB82DC6CE010011E351306F819526FD0D43D6CF6C` |
| `TickNeo_v2.3.3_macOS_Intel.dmg` | `31.54 MB` | `1D01262C50508411D93A059577C5BE179F183E161D853B3E28C4326E2ECE8D99` |

---

## Hệ sinh thái phần mềm NeoC

- ☁️ **[KeepDriveNeo v3.3.9](https://keepdriveneo.cuongthethoi.com)** — Quản lý & chuyển dữ liệu Google Drive / Đa Cloud cục bộ, chống mất điện.
- 🧹 **[SweepNeo v1.2.3](https://sweepneo.cuongthethoi.com)** — Dọn dẹp rác máy tính an toàn cho Windows & macOS, mặc định chuyển vào Thùng rác.
- ✅ **[TickNeo v2.3.3](https://tickneo.cuongthethoi.com)** — Nhắc việc AI (`TickAI`) & Quản lý việc hằng ngày (`TickDaily`) cho Windows / macOS / iPhone PWA.
- 🖼️ **[FrameNeo v2.1.0](https://frameneo.cuongthethoi.com)** — Khung ảnh số Google Photos cho Android &amp; iPhone/iPad PWA.
- 🛡️ **[ScreenShield Neo v1.0.0](https://screenshield.cuongthethoi.com)** — Tiện ích Chrome &amp; Edge tự động làm mờ số dư, email, API key, chat trong 10ms khi chia sẻ màn hình (100% Offline, Free &amp; $9 Lifetime Pro). / *100% Offline Chrome &amp; Edge extension that auto-blurs balances, emails, API keys &amp; chats during screen sharing.*
- 🧾 **[Sổ Thuế HKD — TaxNeo v1.0.0](https://sothue.cuongthethoi.com)** — Web-App PWA 100% Offline tính thuế Hộ kinh doanh 2026–2027, đọc sao kê 9 ngân hàng &amp; sàn TMĐT, xuất sổ S1a/S2a-HKD (Free &amp; 199k Lifetime Pro). / *100% Offline Local-First PWA for Vietnam Household Business tax 2026–2027, bank/e-commerce CSV reconciliation &amp; ledger export.*
- 🔗 **[Bio &amp; Hệ thống kênh NeoC](https://bio.cuongthethoi.com)** · 🌐 **[cuongthethoi.com](https://www.cuongthethoi.com)**

---

## Ghi chú kho công khai

Kho `cuongneo/TickNeo` tuân thủ mô hình **kho công khai chỉ lưu tài nguyên web/PWA & bản phát hành** — mã nguồn desktop Windows/macOS, Cloudflare Auth Worker và pipeline đóng gói không được lưu công khai tại đây.

## ☕ Ủng hộ tác giả (NeoC)

- ☕ Ủng hộ qua QR: [bio.cuongthethoi.com](https://bio.cuongthethoi.com/)
- ☕ [Buy Me a Coffee](https://buymeacoffee.com/cuongthethoi)
- 💙 [PayPal](https://paypal.me/cuongneo)
