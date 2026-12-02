import base64
from io import BytesIO
import joblib
import torch
import torch.nn as nn
import pandas as pd
from PIL import Image
from bs4 import BeautifulSoup
from torchvision import transforms
from torchvision.models import resnet50
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# ==============================================================================
# 1. KHỞI TẠO FASTAPI & LOAD MÔ HÌNH
# ==============================================================================
app = FastAPI(title="Multimodal Web Defacement Detection API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

WEIGHTS_VISION = "resnet50_vision_finetuned.pth"
WEIGHTS_DOM = "dom_model_finetuned.pkl"


def load_vision_model(path):
    model = resnet50(weights=None)
    num_ftrs = model.fc.in_features
    model.fc = nn.Sequential(
        nn.Dropout(0.4),
        nn.Linear(num_ftrs, 256),
        nn.ReLU(),
        nn.Dropout(0.3),
        nn.Linear(256, 2)
    )
    model.load_state_dict(torch.load(path, map_location=torch.device('cpu')))
    model.eval()
    return model


vision_model = load_vision_model(WEIGHTS_VISION)

vision_transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

dom_dict = joblib.load(WEIGHTS_DOM)
dom_model = dom_dict['model']
dom_features = dom_dict['features']


# ==============================================================================
# 2. TRÍCH XUẤT ĐẶC TRƯNG & DỰ ĐOÁN
# ==============================================================================
def predict_vision_from_base64(b64_string, temperature: float = 1.0):
    if not b64_string:
        return 0.5
    if "," in b64_string:
        b64_string = b64_string.split(",")[1]
    img_bytes = base64.b64decode(b64_string)
    img_rgb = Image.open(BytesIO(img_bytes)).convert('RGB')
    tensor = vision_transform(img_rgb).unsqueeze(0)
    with torch.no_grad():
        outputs = vision_model(tensor)
        probs = torch.softmax(outputs / temperature, dim=1)[0]
        return float(probs[1])


def get_max_depth(element):
    if not hasattr(element, 'children'):
        return 0
    children = [c for c in element.children if c.name is not None]
    if not children:
        return 1
    return 1 + max(get_max_depth(c) for c in children)


def extract_dom_features_df(html_content, feature_names):
    soup = BeautifulSoup(html_content, 'html.parser')
    html_lower = html_content.lower()

    max_depth = get_max_depth(soup)
    title_tag = soup.find('title')
    title_text = title_tag.string.strip() if (title_tag and title_tag.string) else ""
    title_lower = title_text.lower()

    meta_tags = soup.find_all('meta')
    meta_text = " ".join([m.get('content', '') for m in meta_tags if m.get('content')]).lower()

    body_tag = soup.find('body')
    body_text = body_tag.get_text().lower() if body_tag else soup.get_text().lower()

    # Giữ nguyên bộ từ khóa gốc để khớp 100% đặc trưng đầu vào của XGBoost
    kw_words = ['hacked', 'defaced', 'pwned', 'security', 'hack', 'own3d', 'algerian']
    kw2_words = ['team', 'ghost', 'system', 'root', 'cyber', 'army', 'blackhat']

    kw_title = 1 if any(w in title_lower for w in kw_words) else 0
    kw_meta = 1 if any(w in meta_text for w in kw_words) else 0
    kw_body = 1 if any(w in body_text for w in kw_words) else 0

    kw2_title = 1 if any(w in title_lower for w in kw2_words) else 0
    kw2_meta = 1 if any(w in meta_text for w in kw2_words) else 0
    kw2_body = 1 if any(w in body_text for w in kw2_words) else 0

    raw_tag_count = len(soup.find_all())
    total_tags = max(raw_tag_count, 1)
    html_len = max(len(html_content), 1)

    raw_data = {
        'max_depth': max_depth,
        'has_title': 1 if title_text else 0,
        'title_len': len(title_text),
        'kw_title': kw_title,
        'kw_meta': kw_meta,
        'kw_body': kw_body,
        'ratio_text_html': len(body_text) / html_len,
        'ratio_script_tags': len(soup.find_all('script')) / total_tags,
        'ratio_a_tags': len(soup.find_all('a')) / total_tags,
        'ratio_img_tags': len(soup.find_all('img')) / total_tags,
        'kw2_title': kw2_title,
        'kw2_meta': kw2_meta,
        'kw2_body': kw2_body,
        'title_by': 1 if any(k in title_lower for k in ['by', 'hacked by', 'pwned by']) else 0,
        'has_contact': 1 if any(c in html_lower for c in ['@', 'telegram', 't.me', 'discord', 'contact', 'email', 'facebook.com']) else 0
    }

    feature_dict = {col: [raw_data.get(col, 0)] for col in feature_names}

    # Tính các chỉ số cấu trúc phục vụ Adaptive Fusion
    structural_tags = len(soup.find_all(["nav", "header", "footer", "form", "input", "table", "ul", "article", "section"]))
    total_links = len(soup.find_all("a"))
    text_len = len(body_text.strip())

    # Từ khóa tấn công đặc trưng (tránh nhầm từ "security"/"hack" thông thường trên web bảo mật)
    deface_signatures = ['hacked by', 'defaced', 'pwned', 'own3d', 'owned by', 'greetz to']
    has_strong_kw = bool(
        kw_title
        or raw_data['title_by']
        or any(sig in body_text for sig in deface_signatures)
        or any(sig in meta_text for sig in deface_signatures)
    )

    meta_info = {
        "has_strong_kw": has_strong_kw,
        "raw_tag_count": raw_tag_count,
        "structural_tags": structural_tags,
        "total_links": total_links,
        "text_len": text_len
    }
    return pd.DataFrame(feature_dict), meta_info


# ==============================================================================
# 3. THUẬT TOÁN TỰ ĐIỀU CHỈNH TRỌNG SỐ KHI XUNG ĐỘT
# ==============================================================================
# def adaptive_fusion(p_vis: float, p_dom: float, meta_info: dict):
#     structural_tags = meta_info.get("structural_tags", 0)
#     total_links = meta_info.get("total_links", 0)
#     text_len = meta_info.get("text_len", 0)
#     has_strong_kw = meta_info.get("has_strong_kw", False)

#     conflict = abs(p_vis - p_dom)

#     # 1. NẾU HAI NHÁNH ĐỒNG THUẬN (Chênh lệch < 40%) -> Giữ cân bằng 50:50
#     if conflict < 0.40 and not has_strong_kw:
#         w_vis, w_dom = 0.50, 0.50
#         mode = "Balanced (Hai nhánh đồng thuận)"

#     # 2. NẾU XUNG ĐỘT LỚN (Chênh lệch >= 40%) -> Bắt buộc bật Adaptive để phân xử
#     else:
# # 2A. DOM bắt được từ khóa tấn công rõ ràng HOẶC cực kỳ chắc chắn (>= 85%) -> Tin DOM
#         if has_strong_kw or p_dom >= 0.85:
#             w_vis, w_dom = 0.20, 0.80
#             mode = "Adaptive (Ưu tiên DOM - Phát hiện mã độc/từ khóa ẩn)"

#         # 2B. Vision rất cao nhưng DOM sạch -> Dùng nội dung chữ & cấu trúc làm trọng tài
#         elif p_vis > p_dom:
#             if text_len >= 120 or structural_tags >= 4 or total_links >= 4:
#                 w_vis, w_dom = 0.20, 0.80
#                 mode = "Adaptive (Ưu tiên DOM - Giao diện đặc thù nhưng nội dung sạch)"
#             else:
#                 w_vis, w_dom = 0.80, 0.20
#                 mode = "Adaptive (Ưu tiên Vision - Nghi vấn Deface thuần hình ảnh)"

#         # 2C. DOM chỉ nghi ngờ nhẹ (50% - 85%) do HTML tĩnh tối giản, không có từ khóa độc hại -> Giữ cân bằng 50:50
#         else:
#             w_vis, w_dom = 0.50, 0.50
#             mode = "Balanced (HTML tối giản - Không có chữ ký tấn công)"

#     p_fusion = w_vis * p_vis + w_dom * p_dom
#     return p_fusion, w_vis, w_dom, mode


def adaptive_fusion(p_vis, p_dom, meta_info):
    has_strong_kw = meta_info["has_strong_kw"]
    tag_count = meta_info["raw_tag_count"]

    # Trường hợp đặc biệt: Trang không có cấu trúc DOM (VD: file PDF, ảnh mở trực tiếp) và không có từ khóa deface
    if tag_count < 15 and not has_strong_kw:
        w_vis, w_dom = 0.80, 0.20
        mode = "Adaptive (Ưu tiên Vision - Trang không có cấu trúc DOM)"

    # Xung đột 1: Vision báo nguy hiểm cao (>70%), nhưng DOM báo rất an toàn (<25%)
    elif p_vis > 0.70 and p_dom < 0.25:
        if not has_strong_kw and tag_count >= 15:
            # Giao diện Dark/Hacker-style nhưng mã nguồn chuẩn sạch -> Ưu tiên DOM
            w_vis, w_dom = 0.25, 0.75
            mode = "Adaptive (Ưu tiên DOM - Chống báo động giả giao diện tối)"
        else:
            # Trang quá ít thẻ HTML, nghi vấn hacker up ảnh banner -> Ưu tiên Vision
            w_vis, w_dom = 0.75, 0.25
            mode = "Adaptive (Ưu tiên Vision - Nghi vấn Deface bằng hình ảnh)"

    # Xung đột 2: Vision bị đánh lừa (<40%), nhưng DOM phát hiện bất thường (>60%)
    elif p_vis < 0.40 and p_dom > 0.60:
        w_vis, w_dom = 0.25, 0.75
        mode = "Adaptive (Ưu tiên DOM - Phát hiện Deface ẩn mình)"

    # Hai nhánh đồng thuận hoặc mức độ trung bình
    else:
        w_vis, w_dom = 0.50, 0.50
        mode = "Balanced (Cân bằng 50:50)"

    p_fusion = (w_vis * p_vis) + (w_dom * p_dom)
    return p_fusion, w_vis, w_dom, mode


# ==============================================================================
# 4. ENDPOINT NHẬN DỮ LIỆU TỪ EXTENSION
# ==============================================================================
class ScanRequest(BaseModel):
    url: str
    html_content: str
    image_base64: str


@app.post("/scan")
def scan_page(req: ScanRequest):
    p_vis = predict_vision_from_base64(req.image_base64)

    df_features, meta_info = extract_dom_features_df(req.html_content, dom_features)
    p_dom = float(dom_model.predict_proba(df_features)[0][1])

    p_fusion, w_vis, w_dom, mode = adaptive_fusion(p_vis, p_dom, meta_info)
    is_defaced = p_fusion >= 0.50

    print(
        f"[SCAN] {req.url[:50]} | Vis: {p_vis:.2f} | DOM: {p_dom:.2f} "
        f"| W: ({w_vis}/{w_dom}) -> Fusion: {p_fusion:.2f} ({'DEFACED' if is_defaced else 'SAFE'})"
    )

    return {
        "url": req.url,
        "is_defaced": is_defaced,
        "p_fusion": round(p_fusion * 100, 2),
        "p_vision": round(p_vis * 100, 2),
        "p_dom": round(p_dom * 100, 2),
        "w_vision": int(w_vis * 100),
        "w_dom": int(w_dom * 100),
        "fusion_mode": mode
    }


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
