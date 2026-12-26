# Chính sách Bảo mật / Security Policy — TickNeo

## 🇻🇳 Tiếng Việt

- **Phiên bản được hỗ trợ:** Nhánh mới nhất (`v2.3.3+`).
- **Kiến trúc Kho công khai (Kiểu A):** Kho `cuongneo/TickNeo` chỉ lưu trang giới thiệu tĩnh, Web App PWA (`app.html`), tài liệu SEO/GEO và các bản phát hành chính thức (GitHub Releases). Mã nguồn desktop Windows/macOS, Cloudflare Auth Worker và script đóng gói **không** được lưu công khai tại đây.
- **Bảo vệ cục bộ trên Windows & macOS:**
  - API nội bộ chỉ lắng nghe trên `127.0.0.1` với khóa phiên ngẫu nhiên `X-TickNeo-Token`, chặn DNS Rebinding (`Host`), chặn CSRF (`Origin` / `Sec-Fetch-Site`), tắt hoàn toàn Swagger/ReDoc/OpenAPI (`/docs`, `/redoc`, `/openapi.json` → `404`), và gắn đầy đủ Security Headers (`nosniff`, `DENY`, `no-referrer`, `no-store`).
  - Thư mục dữ liệu `%APPDATA%\TickNeo` được khóa quyền ACL (`icacls`) chỉ cho người dùng hiện tại (Windows) hoặc `0700`/`0600` (macOS).
  - Token GitHub và khóa E2E được bảo vệ bằng **Windows DPAPI** hoặc **macOS Keychain**.
  - Tùy chọn mã hóa đầu cuối **E2E (`AES-256-GCM` + `PBKDF2-HMAC-SHA256` 120.000 vòng)** trước khi đồng bộ lên GitHub Secret Gist.
  - Mọi thao tác ghi dữ liệu đều dùng **ghi nguyên tử (atomic write)** kèm 5 bản dự phòng tự động.
  - Bộ cài Windows chuẩn **Inno Setup 6** (`--onedir --noupx` + `VersionInfo` sạch cảnh báo Defender).
- **Xác minh tính toàn vẹn:** Luôn đối chiếu mã `SHA-256` của cả 3 bộ cài (`.exe` / `.dmg`) với bảng checksum trên `https://tickneo.cuongthethoi.com/` và trang Release chính thức.
- **Báo cáo lỗ hổng bảo mật:** Vui lòng mở issue tại [github.com/cuongneo/TickNeo/issues](https://github.com/cuongneo/TickNeo/issues) (KHÔNG đăng kèm token, mật khẩu hoặc dữ liệu cá nhân).

## 🇬🇧 English

- **Supported Versions:** Latest release line (`v2.3.3+`).
- **Public Repository Model:** `cuongneo/TickNeo` hosts only the static landing page, PWA (`app.html`), documentation, and official release binaries. Desktop source code, Auth Worker, and build pipelines are maintained privately.
- **Security Hardening (`v2.3.3`):**
  - Local API binds strictly to `127.0.0.1` with per-session `X-TickNeo-Token`, strict `Host`/`Origin`/`Sec-Fetch-Site` guards, disabled Swagger/ReDoc/OpenAPI (`404`), and full security response headers.
  - Restricted data directory permissions via Windows ACL (`icacls`) and macOS `0700`/`0600`.
  - Secrets encrypted at rest via Windows DPAPI / macOS Keychain, plus optional client-side `AES-256-GCM` E2E encryption (`PBKDF2-HMAC-SHA256`, 120,000 iterations).
  - Standard Inno Setup 6 Windows installer (`--onedir --noupx`, signed `VersionInfo` metadata) and ad-hoc deep-signed macOS `.app` bundles (`codesign --verify --deep --strict`).
- **Reporting Vulnerabilities:** Open a report at [github.com/cuongneo/TickNeo/issues](https://github.com/cuongneo/TickNeo/issues) without including tokens, passwords, or private task content.
