const SCAN_INTERVAL_MS = 3000; // Chu kỳ quét lại: 3000ms = 3 giây (có thể đổi thành 5000 = 5 giây)

console.log(`[AI Guard] Đã bật chế độ giám sát định kỳ mỗi ${SCAN_INTERVAL_MS / 1000} giây.`);

setInterval(() => {
  // Chỉ quét khi tab này đang được người dùng mở xem (tránh chụp nhầm ảnh của tab khác)
  if (document.visibilityState === "visible") {
    chrome.runtime.sendMessage({ action: "PERIODIC_SCAN" }).catch(() => {
      // Bỏ qua lỗi kết nối tạm thời nếu Extension vừa được reload
    });
  }
}, SCAN_INTERVAL_MS);
