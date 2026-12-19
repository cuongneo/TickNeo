# Việc Cần Làm (ViecCanLam) — Quản lý đầu việc Markdown gọn sạch, đồng bộ đa thiết bị

<p align="center">
  <img src="icon-512.png" alt="Việc Cần Làm Logo" width="128" />
</p>

<p align="center">
  <a href="https://vieccanlam.cuongthethoi.com"><img src="https://img.shields.io/badge/Trang%20chủ-vieccanlam.cuongthethoi.com-f5c96b?style=for-the-badge" alt="Trang chủ" /></a>
  <a href="https://vieccanlam.cuongthethoi.com/app.html"><img src="https://img.shields.io/badge/Web%20App%20PWA-Đăng%20nhập-10b981?style=for-the-badge" alt="Đăng nhập Web App" /></a>
  <a href="https://github.com/cuongneo/viec-can-lam/releases/latest"><img src="https://img.shields.io/badge/Phiên%20bản-v1.0.6-38bdf8?style=for-the-badge" alt="Phiên bản v1.0.6" /></a>
  <img src="https://img.shields.io/badge/Bảo%20mật-AES--256--GCM-a855f7?style=for-the-badge" alt="AES-256-GCM" />
</p>

<p align="center">
  <img src="og-banner.png" alt="Việc Cần Làm — Hệ sinh thái phần mềm NeoC" width="100%" />
</p>

**Việc Cần Làm (`ViecCanLam`)** là phần mềm quản lý đầu việc tối giản, không quảng cáo cho **Windows** kết hợp **Web App PWA** cho **iPhone, iPad & macOS** — phát triển bởi **NeoC** ([cuongthethoi.com](https://www.cuongthethoi.com)).

- 🌐 **Trang chủ chính thức:** [https://vieccanlam.cuongthethoi.com](https://vieccanlam.cuongthethoi.com)
- 🔐 **Web App PWA (iPhone / macOS / Máy khác):** [https://vieccanlam.cuongthethoi.com/app.html](https://vieccanlam.cuongthethoi.com/app.html)
- 🪟 **Tải Windows Setup (`v1.0.6` · 47,05 MB):** [ViecCanLam_Setup_v1.0.6.exe](https://github.com/cuongneo/viec-can-lam/releases/download/v1.0.6/ViecCanLam_Setup_v1.0.6.exe)

---

## Điểm nổi bật (`v1.0.6`)

- **📝 Lưu trữ Markdown gốc 100%:** Đọc và ghi trực tiếp vào file `VIEC-ANH-CAN-LAM.md` trên máy Windows. Toàn quyền sở hữu dữ liệu, tương thích hoàn hảo với trợ lý AI và mọi trình soạn thảo.
- **⚡ Bảng báo cáo AI tức thì:** Tick xong việc nào là tự gom nhóm theo từng phiên chat tương ứng và sinh sẵn câu báo cáo 1 chạm copy, không mất công gõ lại từng dòng.
- **☁️ Đồng bộ Cloud riêng tư 24/7:** Tự động đồng bộ 2 chiều qua GitHub Secret Gist riêng tư. Ngay cả khi tắt máy tính ở nhà, bạn vẫn xem, thêm, sửa và tick xong việc trên iPhone bằng 4G.
- **🔐 Bảo mật AES-256-GCM ngay trên trình duyệt:** Kho mã nguồn công khai chỉ chứa giao diện trống; thông tin kết nối được mã hóa đầu cuối bằng mật khẩu/PIN riêng, không lưu mật khẩu hay dữ liệu cá nhân công khai.
- **📱 Tối ưu tuyệt đối cho màn hình điện thoại:** Thanh thao tác & thống kê vuốt ngang 1 hàng, bộ lọc thu gọn không tràn viền, thẻ việc hiển thị gọn sạch, hỗ trợ cài ra Màn hình chính (iOS) và Dock (macOS).
- **📜 Lịch sử 50 mục & Khôi phục 1 chạm:** Lỡ tay tick nhầm hoặc xóa nhầm việc đều có thể khôi phục nguyên trạng về đúng dự án cũ.

---

## Hướng dẫn cài đặt nhanh

### 1. Trên Windows 10 / 11 (64-bit)
1. Tải file cài đặt **[ViecCanLam_Setup_v1.0.6.exe](https://github.com/cuongneo/viec-can-lam/releases/download/v1.0.6/ViecCanLam_Setup_v1.0.6.exe)**.
2. Nếu Windows SmartScreen hiện cảnh báo xanh do phần mềm cá nhân miễn phí chưa mua chứng chỉ EV, bấm **More info → Run anyway** (đối chiếu mã SHA-256 bên dưới).
3. Bấm **Cài đặt** — bộ cài tự tạo biểu tượng Desktop/Start Menu, hỗ trợ cài đè cập nhật giữ nguyên cài đặt cũ và đăng ký gỡ cài đặt chuẩn Windows.

### 2. Trên iPhone / iPad (PWA)
1. Mở **Safari** và truy cập [https://vieccanlam.cuongthethoi.com/app.html](https://vieccanlam.cuongthethoi.com/app.html).
2. Đăng nhập bằng **ID / SĐT + Mật khẩu**, **Mã PIN 6 số** hoặc quét **Mã QR** từ app Windows.
3. Bấm biểu tượng **Chia sẻ (Share) → Thêm vào Màn hình chính (Add to Home Screen)** để dùng toàn màn hình như ứng dụng riêng.

### 3. Trên macOS & Máy Windows khác
1. Mở [https://vieccanlam.cuongthethoi.com/app.html](https://vieccanlam.cuongthethoi.com/app.html) bằng Safari, Chrome hoặc Edge.
2. Chọn **Add to Dock** (Safari macOS) hoặc **Install App** (Chrome/Edge) để tạo biểu tượng ứng dụng độc lập.
3. Nếu dùng trên máy lạ, bấm nút **🔒 Thoát** sau khi xong để xóa sạch phiên đăng nhập trên trình duyệt đó.

---

## Mã kiểm tra SHA-256 (`v1.0.6`)

| File phát hành | Dung lượng | SHA-256 |
| :--- | :---: | :--- |
| `ViecCanLam_Setup_v1.0.6.exe` | 47,05 MB | `C5CD8E6553E761038A86AF9E7EE76B5DF71AC10F100B7C7958C166BE3D7E2428` |

---

## Hệ sinh thái phần mềm NeoC

- 📋 **[Việc Cần Làm (ViecCanLam)](https://vieccanlam.cuongthethoi.com)** — Quản lý đầu việc Markdown & đồng bộ 2 chiều Windows / iPhone / macOS.
- 🧹 **[SweepNeo](https://sweepneo.cuongthethoi.com)** — Dọn dẹp rác máy tính an toàn cho Windows & macOS, mặc định chuyển vào Thùng rác.
- ☁️ **[KeepDriveNeo](https://keepdriveneo.cuongthethoi.com)** — Quản lý & chuyển dữ liệu Google Drive / Đa Cloud cục bộ, chống mất điện.
- 🔗 **[Bio & Hệ thống kênh NeoC](https://bio.cuongthethoi.com)** · 🌐 **[cuongthethoi.com](https://www.cuongthethoi.com)**

---

## ☕ Ủng hộ tác giả (NeoC)

Nếu **Việc Cần Làm** giúp quy trình công việc của bạn gọn gàng và nhanh hơn mỗi ngày:
- ☕ Ủng hộ qua QR: [bio.cuongthethoi.com](https://bio.cuongthethoi.com/)
- ☕ [Buy Me a Coffee](https://buymeacoffee.com/cuongthethoi)
- 💙 [PayPal](https://paypal.me/cuongneo)
