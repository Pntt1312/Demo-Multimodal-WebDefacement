const API_URL = "http://127.0.0.1:8000/scan";
const scanningTabs = new Set(); // Khóa chống gửi dồn dập khi server đang xử lý

// 1. Quét ngay lần đầu khi trang vừa tải xong
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === "complete" && tab.url && tab.active) {
    if (isRestrictedUrl(tab.url)) return;
    setTimeout(() => {
      scanTab(tabId, tab.windowId, tab.url);
    }, 600);
  }
});

// 2. Nhận tín hiệu quét định kỳ mỗi vài giây từ observer.js
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.action === "PERIODIC_SCAN" && sender.tab) {
    const tab = sender.tab;
    if (tab.active && !isRestrictedUrl(tab.url)) {
      scanTab(tab.id, tab.windowId, tab.url);
    }
  }
  return true;
});

function isRestrictedUrl(url) {
  return !url || url.startsWith("chrome://") || url.startsWith("about:") || url.startsWith("edge://");
}

async function scanTab(tabId, windowId, url) {
  // Nếu tab này đang trong quá trình quét thì bỏ qua nhịp này
  if (scanningTabs.has(tabId)) return;
  scanningTabs.add(tabId);

  try {
    // 1. Lấy mã nguồn HTML hiện tại trên trình duyệt
    const htmlResults = await chrome.scripting.executeScript({
      target: { tabId: tabId },
      func: () => document.documentElement.outerHTML
    });
    const htmlContent = htmlResults[0]?.result || "";

    // 2. Chụp ảnh màn hình tab đang hiển thị
    const imageBase64 = await chrome.tabs.captureVisibleTab(windowId, { format: "png" });

    // 3. Gửi về Python Backend API
    const response = await fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url: url,
        html_content: htmlContent,
        image_base64: imageBase64
      })
    });

    const data = await response.json();

    // 4. Lưu kết quả cho Popup
    await chrome.storage.local.set({ [`tab_${tabId}`]: data });

    // 5. Cập nhật trạng thái cảnh báo
    if (data.is_defaced) {
      chrome.action.setBadgeText({ text: "HACK", tabId: tabId });
      chrome.action.setBadgeBackgroundColor({ color: "#DC2626", tabId: tabId });

      chrome.scripting.executeScript({
        target: { tabId: tabId },
        func: showDefacedBanner,
        args: [data]
      });
    } else {
      chrome.action.setBadgeText({ text: "SAFE", tabId: tabId });
      chrome.action.setBadgeBackgroundColor({ color: "#16A34A", tabId: tabId });

      // Xóa thanh cảnh báo đỏ nếu trang web đã trở lại an toàn
      chrome.scripting.executeScript({
        target: { tabId: tabId },
        func: () => {
          const oldBanner = document.getElementById("ai-defacement-alert-banner");
          if (oldBanner) oldBanner.remove();
        }
      });
    }
  } catch (err) {
    console.error("Lỗi quét Defacement:", err);
  } finally {
    // Mở khóa để chuẩn bị cho chu kỳ 3 giây tiếp theo
    scanningTabs.delete(tabId);
  }
}

function showDefacedBanner(data) {
  let banner = document.getElementById("ai-defacement-alert-banner");
  if (!banner) {
    banner = document.createElement("div");
    banner.id = "ai-defacement-alert-banner";
    banner.style.cssText = `
      position: fixed; top: 0; left: 0; width: 100%; z-index: 2147483647;
      background: #DC2626; color: #FFFFFF; font-family: system-ui, sans-serif;
      padding: 14px 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.4);
      display: flex; justify-content: space-between; align-items: center;
      font-size: 15px; border-bottom: 3px solid #7F1D1D;
    `;
    document.body.prepend(banner);
  }

  banner.innerHTML = `
    <div>
      <strong>🚨 CẢNH BÁO AN NINH: TRANG WEB CÓ DẤU HIỆU BỊ DEFACED (${data.p_fusion}%)</strong><br>
      <span style="font-size: 13px; opacity: 0.95;">
        Vision: ${data.p_vision}% (Trọng số ${data.w_vision}%) | 
        DOM: ${data.p_dom}% (Trọng số ${data.w_dom}%) — <i>${data.fusion_mode}</i>
      </span>
    </div>
    <button id="close-ai-banner" style="
      background: #7F1D1D; color: white; border: none; padding: 6px 12px;
      border-radius: 4px; cursor: pointer; font-weight: bold; margin-right: 30px;
    ">Đóng</button>
  `;

  document.getElementById("close-ai-banner").onclick = () => banner.remove();
}
