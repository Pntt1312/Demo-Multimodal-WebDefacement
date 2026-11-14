# 🛡️ Multimodal Web Defacement Detection System
### Hệ Thống Phát Hiện Web Defacement Đa Phương Thức (Vision + DOM) & Chrome Extension Giám Sát Thời Gian Thực

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.0%2B-ee4c2c.svg)](https://pytorch.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.95%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![Chrome Extension](https://img.shields.io/badge/Chrome_Extension-Manifest_V3-4285F4.svg)](https://developer.chrome.com/docs/extensions/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## 📌 Giới Thiệu Tổng Quan

**Web Defacement** là hình thức tấn công mạng mà kẻ tấn công (hacker) chiếm quyền điều khiển và thay đổi nội dung, giao diện trực quan của một trang web nhằm mục đích bêu xấu, tuyên truyền chính trị hoặc để lại thông điệp cảnh báo. 

Dự án này triển khai giải pháp phát hiện Web Defacement thông minh dựa trên phương pháp **Học đa phương thức (Multimodal Learning)** kết hợp kỹ thuật **Adaptive Late Fusion**:
1. **Nhánh Thị giác (Vision Branch)**: Sử dụng mạng nơ-ron tích chập sâu **ResNet-50** để phân tích hình ảnh giao diện website (ảnh chụp màn hình rendered).
2. **Nhánh Cấu trúc & Ngữ nghĩa (DOM Branch)**: Sử dụng mô hình **XGBoost Classifier** trích xuất 15 đặc trưng cấu trúc thẻ HTML, tỷ lệ phân bố nội dung và từ khóa đặc trưng của hacker.
3. **Thuật toán Thích ứng Động (Adaptive Late Fusion)**: Tự động điều chỉnh trọng số giữa hai nhánh khi xảy ra xung đột phán đoán (ví dụ: các trang có giao diện nền tối - Dark Theme hoặc website bị tấn công deface dưới dạng chèn ảnh banner toàn trang).
4. **Hệ thống Giám sát Thời gian Thực (Real-time Guardian)**: Tiện ích mở rộng **Chrome Extension (Manifest V3)** tự động chụp ảnh màn hình và trích xuất mã HTML để gửi về API phân tích định kỳ mỗi 3 giây, hiển thị cảnh báo đỏ trực tiếp trên trang bị tấn công.
5. **Giao diện Demo Tương tác (Gradio UI)**: Cho phép người dùng tải ảnh màn hình, dán mã HTML và tinh chỉnh trọng số trực quan.

---

## 🏗️ Kiến Trúc Hệ Thống (System Architecture)

```
                            ┌──────────────────────────────────────────┐
                            │          Người dùng duyệt Web            │
                            └────────────────────┬─────────────────────┘
                                                 │
                                                 ▼
                            ┌──────────────────────────────────────────┐
                            │    Chrome Extension (Manifest V3)        │
                            │   • Content Script (observer.js)         │
                            │   • Background Service Worker            │
                            └─────────┬──────────────────────┬─────────┘
                   Screenshot (Base64)│                      │HTML Source
                                      ▼                      ▼
                            ┌──────────────────────────────────────────┐
                            │      FastAPI Backend (api_server.py)     │
                            └─────────┬──────────────────────┬─────────┘
                                      │                      │
                  ┌───────────────────┴──┐                ┌──┴───────────────────┐
                  │    Vision Branch     │                │      DOM Branch      │
                  │   ResNet-50 (CNN)    │                │  XGBoost Classifier  │
                  └───────────┬──────────┘                └──┬───────────────────┘
                              │ P_vision                     │ P_dom
                              └───────────────┬──────────────┘
                                              ▼
                               ┌─────────────────────────────┐
                               │    Adaptive Late Fusion     │
                               │  (Dynamic Weight Decision)  │
                               └──────────────┬──────────────┘
                                              ▼
                               ┌─────────────────────────────┐
                               │  Kết quả: DEFACED hay SAFE  │
                               └──────────────┬──────────────┘
                                              │
                      ┌───────────────────────┴───────────────────────┐
                      ▼                                               ▼
        ┌─────────────────────────────┐                 ┌─────────────────────────────┐
        │  Banner Cảnh Báo Trực Tiếp  │                 │    Popup Thống Kê Chi Tiết  │
        │  & Badge HACK / SAFE        │                 │    (Vis %, DOM %, Trọng số) │
        └─────────────────────────────┘                 └─────────────────────────────┘
```

---

## 🧬 Chi Tiết 15 Đặc Trưng Nhánh DOM (HTML Features)

Nhánh DOM trích xuất 15 đặc trưng từ mã nguồn trang web để phân loại qua mô hình **XGBoost**:

| STT | Tên Đặc Trưng | Mô Tả Ý Nghĩa |
|:---:|:---|:---|
| 1 | `max_depth` | Chiều sâu tối đa của cây cấu trúc DOM HTML. |
| 2 | `has_title` | Kiểm tra trang web có thẻ `<title>` hợp lệ hay không (1/0). |
| 3 | `title_len` | Độ dài ký tự tiêu đề trang web. |
| 4 | `kw_title` | Phát hiện từ khóa deface nhóm 1 (`hacked`, `defaced`, `pwned`,...) trong tiêu đề. |
| 5 | `kw_meta` | Phát hiện từ khóa deface nhóm 1 trong thẻ `<meta>`. |
| 6 | `kw_body` | Phát hiện từ khóa deface nhóm 1 trong nội dung phần `<body>`. |
| 7 | `ratio_text_html` | Tỷ lệ giữa độ dài văn bản hiển thị và tổng độ dài mã nguồn HTML. |
| 8 | `ratio_script_tags` | Tỷ lệ số thẻ `<script>` trên tổng số thẻ HTML. |
| 9 | `ratio_a_tags` | Tỷ lệ số thẻ liên kết `<a>` trên tổng số thẻ HTML. |
| 10 | `ratio_img_tags` | Tỷ lệ số thẻ hình ảnh `<img>` trên tổng số thẻ HTML. |
| 11 | `kw2_title` | Phát hiện từ khóa deface nhóm 2 (`team`, `ghost`, `root`, `blackhat`,...) trong tiêu đề. |
| 12 | `kw2_meta` | Phát hiện từ khóa deface nhóm 2 trong thẻ `<meta>`. |
| 13 | `kw2_body` | Phát hiện từ khóa deface nhóm 2 trong nội dung phần `<body>`. |
| 14 | `title_by` | Dấu hiệu hacker xưng danh (`by`, `hacked by`, `pwned by`) trong tiêu đề. |
| 15 | `has_contact` | Dấu hiệu thông tin liên hệ hacker (`telegram`, `t.me`, `discord`, `email`, `@`,...). |

---

## ⚖️ Cơ Chế Adaptive Late Fusion Giải Quyết Xung Đột

Thuật toán kết hợp quyết định thích ứng (**Adaptive Late Fusion**) tự động xử lý các tình huống khó nhằn:

1. **Xung đột 1: Vision báo nguy hiểm cao (>70%), nhưng DOM báo rất an toàn (<25%)**:
   - *Trường hợp A (Giao diện tối bình thường)*: Không có từ khóa hacker mạnh và số thẻ HTML $\ge 15$ $\rightarrow$ Hệ thống nhận diện đây là website Dark Theme / Hacker Style hợp pháp $\rightarrow$ **Ưu tiên DOM** ($W_{\text{vision}} = 0.25, W_{\text{dom}} = 0.75$).
   - *Trường hợp B (Deface bằng banner ảnh)*: Trang có quá ít thẻ HTML ($< 15$) $\rightarrow$ Nghi vấn hacker xóa sạch DOM và chỉ chèn 1 ảnh deface $\rightarrow$ **Ưu tiên Vision** ($W_{\text{vision}} = 0.75, W_{\text{dom}} = 0.25$).
2. **Xung đột 2: Vision bị đánh lừa (<40%), nhưng DOM phát hiện bất thường (>60%)**:
   - Kẻ tấn công ẩn giấu nội dung trực quan hoặc giao diện chưa tải hết nhưng mã nguồn chứa dấu vết deface $\rightarrow$ **Ưu tiên DOM** ($W_{\text{vision}} = 0.25, W_{\text{dom}} = 0.75$).
3. **Trường hợp Đồng thuận hoặc Mức độ trung bình**:
   - Hai nhánh phân bổ tỷ lệ cân bằng ($W_{\text{vision}} = 0.50, W_{\text{dom}} = 0.50$).

---

## 📁 Cấu Trúc Thư Mục Dự Án

```
Extension_Web_Defaced/
│
├── Defacement_extension/           # Mã nguồn Chrome Extension (Manifest V3)
│   ├── manifest.json               # Cấu hình Extension (permissions, service worker,...)
│   ├── background.js               # Service Worker chụp ảnh tab, lấy HTML & gọi API
│   ├── observer.js                 # Content script giám sát định kỳ mỗi 3 giây
│   ├── popup.html                  # Giao diện xem thống kê chi tiết khi click icon
│   └── popup.js                    # Xử lý logic hiển thị dữ liệu trên Popup
│
├── Demo_Model/                     # Backend API & Giao diện thử nghiệm AI
│   ├── api_server.py               # FastAPI Backend Endpoint (/scan) cho Extension
│   ├── app_fusion_demo.py          # Ứng dụng Web Demo tương tác bằng Gradio
│   ├── resnet50_vision_best.pth    # Trọng số mô hình thị giác ResNet-50 (~96.5 MB)
│   └── dom_model_best.pkl          # Trọng số mô hình XGBoost & danh sách 15 features
│
├── requirements.txt                # Danh sách thư viện Python cần cài đặt
├── .gitignore                      # Cấu hình bỏ qua các tệp không cần thiết khi git push
└── README.md                       # Hướng dẫn chi tiết dự án
```

---

## 🚀 Hướng Dẫn Cài Đặt (Installation)

### 1. Yêu cầu hệ thống
- Hệ điều hành: Windows, Linux hoặc macOS.
- **Python**: Phiên bản `3.8` trở lên (Khuyến nghị `3.10` hoặc `3.11`).
- Trình duyệt: **Google Chrome**, **Microsoft Edge**, **Brave** hoặc trình duyệt nền Chromium hỗ trợ Extension Manifest V3.

### 2. Tải mã nguồn & Cài đặt môi trường

Mở Terminal / PowerShell và thực hiện:

```bash
# 1. Clone repository từ GitHub
git clone https://github.com/<tai-khoan-cua-ban>/<ten-repo>.git
cd <ten-repo>

# 2. Khởi tạo môi trường ảo Python (khuyên dùng)
python -m venv venv

# Kích hoạt môi trường ảo:
# Trên Windows (PowerShell):
venv\Scripts\Activate.ps1
# Trên Windows (cmd):
venv\Scripts\activate.bat
# Trên Linux / macOS:
source venv/bin/activate

# 3. Cài đặt các thư viện cần thiết
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 🖥️ Hướng Dẫn Chạy Hệ Thống

Dự án cung cấp **2 cách chạy** tùy theo nhu cầu:
1. **Chế độ 1**: Chạy API Backend + Chrome Extension để bảo vệ trình duyệt theo thời gian thực.
2. **Chế độ 2**: Chạy Giao diện Web tương tác (Gradio) để kiểm thử độc lập từng tệp HTML và hình ảnh.

---

### Cách 1: Chạy Giám Sát Thời Gian Thực (FastAPI + Chrome Extension)

#### Bước 1: Khởi động API Server
Chạy lệnh sau tại thư mục gốc của dự án:

```bash
python Demo_Model/api_server.py
```
*Hoặc di chuyển vào thư mục `Demo_Model` rồi chạy:*
```bash
cd Demo_Model
python api_server.py
```

Khi khởi động thành công, màn hình sẽ hiển thị:
```text
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```
> [!NOTE]
> Bạn có thể mở trình duyệt truy cập tài liệu Swagger UI tự động tại: `http://127.0.0.1:8000/docs`.

---

#### Bước 2: Cài đặt Extension vào Trình duyệt

1. Mở trình duyệt Google Chrome (hoặc Edge/Brave/Cốc Cốc).
2. Nhập vào thanh địa chỉ:
   - Trên Chrome: `chrome://extensions/`
   - Trên Edge: `edge://extensions/`
3. Bật chế độ nhà phát triển (**Developer mode**) ở góc trên bên phải màn hình.
4. Nhấn vào nút **Load unpacked** (Tải tiện ích đã giải nén).
5. Điều hướng và chọn thư mục **`Defacement_extension`** trong dự án.
6. Extension sẽ xuất hiện với tên **Multimodal Web Defacement Detector**. Hãy ghim (pin) icon tiện ích lên thanh công cụ của trình duyệt.

---

#### Bước 3: Trải nghiệm thực tế
- Khi bạn mở hoặc chuyển sang bất kỳ tab web nào, Extension sẽ tự động:
  - Chụp màn hình hiện tại.
  - Lấy mã HTML của trang.
  - Gửi tới `http://127.0.0.1:8000/scan`.
- **Nếu trang An Toàn**:
  - Badge trên icon extension hiện chữ **`SAFE`** màu xanh lá.
- **Nếu trang Bị Deface**:
  - Badge trên icon extension hiện chữ **`HACK`** màu đỏ.
  - Một **Banner cảnh báo màu đỏ** hiển thị trực tiếp ở đầu trang web với thông số chi tiết xác suất deface.
  - Nhấp vào icon Extension trên thanh công cụ để mở **Popup** xem điểm số cụ thể của nhánh Vision, nhánh DOM, phân bổ trọng số và chế độ thích ứng.

---

### Cách 2: Chạy Giao Diện Web Thử Nghiệm Tương Tác (Gradio UI)

Nếu bạn muốn kiểm tra thử một hình ảnh chụp màn hình bất kỳ hoặc một tệp HTML cụ thể mà không cần mở trình duyệt quét trực tiếp:

```bash
python Demo_Model/app_fusion_demo.py
```

Truy cập giao diện tại:
👉 **`http://127.0.0.1:7860`**

**Các tính năng trên giao diện Gradio:**
- 📸 **Tải ảnh chụp màn hình**: Kéo thả ảnh định dạng `.png` hoặc `.jpg`.
- 📄 **Tải mã nguồn HTML**: Upload file `.html` hoặc dán trực tiếp chuỗi HTML.
- 🎚️ **Thanh trượt Trọng số (Late Fusion Sliders)**: Cho phép tinh chỉnh thủ công tỷ lệ đóng góp của nhánh Vision và nhánh DOM từ `0.0` đến `1.0`.
- 🚀 **Nút "CHẠY QUÉT DỰ ĐOÁN"**: Trả về nhãn đánh giá tổng thể (Benign vs Defaced) và báo cáo phân tích chi tiết.

---

## 📡 Tài Liệu API Reference (`POST /scan`)

FastAPI cung cấp endpoint chính để tiếp nhận dữ liệu từ Extension hoặc các client ngoại vi.

- **URL**: `http://127.0.0.1:8000/scan`
- **Method**: `POST`
- **Content-Type**: `application/json`

### Request Body:
```json
{
  "url": "https://example.com/login",
  "html_content": "<html><head><title>Hacked By Team Ghost</title></head><body>...</body></html>",
  "image_base64": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA..."
}
```

### Response Body:
```json
{
  "url": "https://example.com/login",
  "is_defaced": true,
  "p_fusion": 88.75,
  "p_vision": 92.50,
  "p_dom": 85.00,
  "w_vision": 50,
  "w_dom": 50,
  "fusion_mode": "Balanced (Cân bằng 50:50)"
}
```

---

## ⚠️ Lưu Ý Quan Trọng Khi Đẩy Dự Án Lên GitHub (Git LFS)

Trong thư mục `Demo_Model/` có tệp trọng số mô hình:
- **`resnet50_vision_best.pth`**: Dung lượng xấp xỉ **~96.5 MB**.

GitHub có chính sách cảnh báo với tệp trên 50MB và chặn (reject) các tệp vượt quá 100MB. Để đẩy mã nguồn lên GitHub mượt mà và an toàn nhất, bạn nên sử dụng **Git LFS (Large File Storage)**:

```bash
# 1. Cài đặt Git LFS trên máy (nếu chưa có)
# Windows: tải từ https://git-lfs.com hoặc dùng choco/winget: winget install GitHub.GitLFS
# Ubuntu/Debian: sudo apt install git-lfs

# 2. Khởi tạo Git LFS trong thư mục dự án
git lfs install

# 3. Khai báo theo dõi các tệp trọng số lớn
git lfs track "*.pth"
git lfs track "*.pkl"

# 4. Thêm tệp cấu hình gitattributes
git add .gitattributes

# 5. Commit và đẩy mã nguồn lên GitHub
git add .
git commit -m "feat: init multimodal web defacement detection with chrome extension"
git branch -M main
git remote add origin https://github.com/<username>/<repo-name>.git
git push -u origin main
```

---

## 🛠️ Công Nghệ Sử Dụng (Technologies & Libraries)

| Thành Phần | Công Nghệ / Thư Viện | Mục Đích Sử Dụng |
|:---|:---|:---|
| **Deep Learning** | `PyTorch`, `Torchvision` | Mô hình phân loại ảnh ResNet-50 |
| **Machine Learning**| `XGBoost`, `Scikit-learn`, `Joblib` | Trích xuất và phân loại đặc trưng DOM HTML |
| **Data Processing** | `Pandas`, `Numpy`, `BeautifulSoup4`, `Pillow` | Xử lý dữ liệu dạng bảng, ảnh và parse HTML |
| **API Server** | `FastAPI`, `Uvicorn`, `Pydantic` | Cung cấp RESTful API hiệu năng cao |
| **Interactive UI** | `Gradio` | Giao diện web trực quan cho người dùng thử nghiệm |
| **Browser Extension**| `Chrome Manifest V3`, `JavaScript` | Chụp màn hình, trích xuất DOM & hiển thị cảnh báo |

---

## 🤝 Đóng Góp & Phát Triển (Contributing)

Mọi đóng góp, báo cáo lỗi (issues) và đề xuất cải tiến (pull requests) đều được hoan nghênh:
1. Fork dự án.
2. Tạo nhánh tính năng mới (`git checkout -b feature/AmazingFeature`).
3. Commit các thay đổi (`git commit -m 'Add some AmazingFeature'`).
4. Đẩy lên nhánh của bạn (`git push origin feature/AmazingFeature`).
5. Mở một Pull Request trên GitHub.

---

## 📄 Bản Quyền (License)

Dự án được phát hành theo giấy phép [MIT License](LICENSE).
Tự do sử dụng, chỉnh sửa và phân phối cho mục đích nghiên cứu, học tập và thương mại.
