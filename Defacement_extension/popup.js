document.addEventListener("DOMContentLoaded", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const result = await chrome.storage.local.get(`tab_${tab.id}`);
  const data = result[`tab_${tab.id}`];
  const container = document.getElementById("content");

  if (!data) {
    container.innerHTML = "<p style='font-size:13px; color:#94a3b8;'>Hãy tải lại trang (F5) để kích hoạt quét tự động.</p>";
    return;
  }

  const statusClass = data.is_defaced ? "hacked" : "safe";
  const statusText = data.is_defaced 
    ? `🚨 BỊ DEFACED (${data.p_fusion}%)` 
    : `✅ AN TOÀN (${data.p_fusion}% rủi ro)`;

  container.innerHTML = `
    <div class="status-box ${statusClass}">${statusText}</div>
    <div class="row"><span>👁️ Nhánh Vision (ResNet50):</span> <strong>${data.p_vision}%</strong></div>
    <div class="row"><span>🧬 Nhánh DOM (XGBoost):</span> <strong>${data.p_dom}%</strong></div>
    <div class="row"><span>⚖️ Phân bổ trọng số:</span> <strong>${data.w_vision}% Vis / ${data.w_dom}% DOM</strong></div>
    <div class="mode-tag">⚙️ <strong>Chế độ:</strong> ${data.fusion_mode}</div>
  `;
});
