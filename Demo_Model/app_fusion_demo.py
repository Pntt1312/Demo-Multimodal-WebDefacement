import os
import re
import joblib
import torch
import torch.nn as nn
import numpy as np
import pandas as pd
import gradio as gr
from PIL import Image
from bs4 import BeautifulSoup
from torchvision import transforms
from torchvision.models import resnet50

# ==============================================================================
# 1. KHỞI TẠO VÀ LOAD 2 MÔ HÌNH (VISION & DOM)
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEIGHTS_VISION = os.path.join(BASE_DIR, "resnet50_vision_best.pth")
WEIGHTS_DOM = os.path.join(BASE_DIR, "dom_model_best.pkl")

# 1.1 Load ResNet50 Vision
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

# 1.2 Load DOM Model từ Dictionary (Tách Model & Danh sách 15 Features)
dom_dict = joblib.load(WEIGHTS_DOM)
dom_model = dom_dict['model']
dom_features = dom_dict['features']

# ==============================================================================
# 2. CÁC HÀM XỬ LÝ TRÍCH XUẤT ĐẶC TRƯNG & THỜI GIAN THỰC
# ==============================================================================
def predict_vision(img_numpy):
    """Tính xác suất Defaced từ ảnh màn hình"""
    if img_numpy is None:
        return 0.5
    img_rgb = Image.fromarray(img_numpy).convert('RGB')
    tensor = vision_transform(img_rgb).unsqueeze(0)
    with torch.no_grad():
        outputs = vision_model(tensor)
        probs = torch.softmax(outputs, dim=1)[0]
        return float(probs[1]) # Trả về % xác suất bị Defaced

def get_max_depth(element):
    """Hàm phụ tính chiều sâu tối đa của cây DOM (max_depth)"""
    if not hasattr(element, 'children'):
        return 0
    children = [c for c in element.children if c.name is not None]
    if not children:
        return 1
    return 1 + max(get_max_depth(c) for c in children)

def extract_dom_features_df(html_content, feature_names):
    """Trích xuất đúng 15 đặc trưng HTML và đóng gói thành Pandas DataFrame"""
    soup = BeautifulSoup(html_content, 'html.parser')
    html_lower = html_content.lower()
    
    # 1. Chiều sâu cây DOM (max_depth)
    max_depth = get_max_depth(soup)
    
    # 2. Thẻ Title (has_title, title_len)
    title_tag = soup.find('title')
    title_text = title_tag.string.strip() if (title_tag and title_tag.string) else ""
    title_lower = title_text.lower()
    has_title = 1 if title_text else 0
    title_len = len(title_text)
    
    # 3. Trích xuất văn bản Body & Meta tags
    meta_tags = soup.find_all('meta')
    meta_text = " ".join([m.get('content', '') for m in meta_tags if m.get('content')]).lower()
    
    body_tag = soup.find('body')
    body_text = body_tag.get_text().lower() if body_tag else soup.get_text().lower()
    
    # 4. Danh sách từ khóa Defaced
    kw_words = ['hacked', 'defaced', 'pwned', 'security', 'hack', 'own3d', 'algerian', 'shadowsec', 'notice', 'audit']
    kw2_words = ['team', 'ghost', 'system', 'root', 'cyber', 'army', 'blackhat']
    
    kw_title = 1 if any(w in title_lower for w in kw_words) else 0
    kw_meta = 1 if any(w in meta_text for w in kw_words) else 0
    kw_body = 1 if any(w in body_text for w in kw_words) else 0
    
    kw2_title = 1 if any(w in title_lower for w in kw2_words) else 0
    kw2_meta = 1 if any(w in meta_text for w in kw2_words) else 0
    kw2_body = 1 if any(w in body_text for w in kw2_words) else 0
    
    # 5. Tỷ lệ thẻ & Văn bản
    total_tags = max(len(soup.find_all()), 1)
    html_len = max(len(html_content), 1)
    
    ratio_text_html = len(body_text) / html_len
    ratio_script_tags = len(soup.find_all('script')) / total_tags
    ratio_a_tags = len(soup.find_all('a')) / total_tags
    ratio_img_tags = len(soup.find_all('img')) / total_tags
    
    # 6. Từ khóa tác giả & Thông tin liên hệ
    title_by = 1 if any(k in title_lower for k in ['by', 'hacked by', 'pwned by']) else 0
    has_contact = 1 if any(c in html_lower for c in ['@', 'telegram', 't.me', 'discord', 'contact', 'email', 'facebook.com']) else 0

    # 7. Đóng gói dữ liệu đúng tên 15 cột yêu cầu
    raw_data = {
        'max_depth': max_depth,
        'has_title': has_title,
        'title_len': title_len,
        'kw_title': kw_title,
        'kw_meta': kw_meta,
        'kw_body': kw_body,
        'ratio_text_html': ratio_text_html,
        'ratio_script_tags': ratio_script_tags,
        'ratio_a_tags': ratio_a_tags,
        'ratio_img_tags': ratio_img_tags,
        'kw2_title': kw2_title,
        'kw2_meta': kw2_meta,
        'kw2_body': kw2_body,
        'title_by': title_by,
        'has_contact': has_contact
    }
    
    feature_dict = {col: [raw_data.get(col, 0)] for col in feature_names}
    return pd.DataFrame(feature_dict)

def predict_dom(html_file, html_text):
    """Tính xác suất Defaced từ nội dung HTML"""
    content = ""
    
    # 1. Ưu tiên lấy từ ô Dán mã HTML
    if html_text and html_text.strip():
        content = html_text.strip()
    # 2. Lấy từ file upload
    elif html_file is not None:
        try:
            file_path = html_file.name if hasattr(html_file, 'name') else str(html_file)
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except Exception as e:
            print(f"[-] Lỗi đọc file HTML: {e}")
            return 0.5
    else:
        return 0.5

    # 3. Trích xuất đặc trưng & Dự đoán qua XGBoost/MLP
    try:
        df_features = extract_dom_features_df(content, dom_features)
        probs = dom_model.predict_proba(df_features)[0]
        return float(probs[1])
    except Exception as e:
        print(f"[-] Lỗi mô hình DOM predict: {e}")
        return 0.5

# ==============================================================================
# 3. LATE FUSION PIPELINE & DỰ ĐOÁN TỔNG HỢP
# ==============================================================================
def scan_web_fusion(image_input, html_file_input, html_text_input, w_vision=0.5, w_dom=0.5):
    # 1. Chạy độc lập 2 nhánh
    p_vision = predict_vision(image_input)
    p_dom = predict_dom(html_file_input, html_text_input)

    # 2. Chuẩn hóa trọng số
    total_w = w_vision + w_dom
    w_vis_norm = w_vision / total_w
    w_dom_norm = w_dom / total_w

    # 3. Tính xác suất tổng hợp Late Fusion
    p_fusion = (w_vis_norm * p_vision) + (w_dom_norm * p_dom)

    # 4. Đưa ra phán quyết cuối cùng
    is_defaced = p_fusion >= 0.5
    status_label = "🚨 WEB BỊ DEFACED (HACKED)" if is_defaced else "✅ WEB AN TOÀN (BENIGN)"

    # Format bảng điểm phân tích chi tiết
    details_markdown = f"""
    ### 📊 Báo Cáo Phân Tích Đa Thức (Late Fusion Detail)
    * **Phán quyết cuối cùng:** **`{status_label}`**
    * **Độ nguy hiểm tổng hợp:** `{p_fusion * 100:.2f}%`

    ---
    #### 🔍 Điểm số từng nhánh mô hình:
    1. **Nhánh Vision (ResNet50 - Ảnh giao diện):** `{p_vision * 100:.2f}%` (Trọng số: {w_vis_norm*100:.0f}%)
    2. **Nhánh DOM (XGBoost - Mã HTML):** `{p_dom * 100:.2f}%` (Trọng số: {w_dom_norm*100:.0f}%)
    """

    results_chart = {
        "An toàn (Benign)": 1.0 - p_fusion,
        "Bị Defaced (Hacked)": p_fusion
    }

    return results_chart, details_markdown

# ==============================================================================
# 4. GIAO DIỆN WEB DEMO DÙNG GRADIO
# ==============================================================================
with gr.Blocks(title="Hệ thống Phát hiện Web Defacement - Multimodal Fusion") as demo:
    gr.Markdown("# 🛡️ Hệ Thống Phát Hiện Web Defacement Đa Thức (Vision + DOM)")
    gr.Markdown("Tải ảnh màn hình và/hoặc file HTML của trang web để hệ thống Late Fusion phân tích độ nguy hiểm.")

    with gr.Row():
        with gr.Column():
            gr.Markdown("### 📥 Đầu Vào Tải Lên")
            img_in = gr.Image(type="numpy", label="1. Ảnh chụp màn hình Web (.png / .jpg)")
            html_file_in = gr.File(label="2. File mã nguồn HTML (.html)", file_types=[".html", ".htm"])
            html_text_in = gr.Textbox(lines=4, placeholder="...hoặc dán trực tiếp mã HTML vào đây...", label="3. Dán mã HTML (Tùy chọn)")
            
            with gr.Accordion("⚙️ Cấu hình trọng số Late Fusion", open=False):
                w_vis_slider = gr.Slider(0.0, 1.0, value=0.5, step=0.1, label="Trọng số Nhánh Vision")
                w_dom_slider = gr.Slider(0.0, 1.0, value=0.5, step=0.1, label="Trọng số Nhánh DOM")

            btn_scan = gr.Button("🚀 CHẠY QUÉT DỰ ĐOÁN", variant="primary")

        with gr.Column():
            gr.Markdown("### 📈 Kết Quả Quét Đa Thức")
            label_out = gr.Label(num_top_classes=2, label="Đánh giá tổng thể")
            details_out = gr.Markdown()

    # Gán sự kiện khi bấm nút Quét
    btn_scan.click(
        fn=scan_web_fusion,
        inputs=[img_in, html_file_in, html_text_in, w_vis_slider, w_dom_slider],
        outputs=[label_out, details_out]
    )

if __name__ == "__main__":
    demo.launch(server_name="127.0.0.1", server_port=7860)
