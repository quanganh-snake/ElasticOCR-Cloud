# Zero-Cost & Self-Hosted First

Ràng buộc của nhóm: chi phí phần mềm và dịch vụ cloud bổ sung = 0 VNĐ cho đồ án trên laptop hiện có; không bao gồm điện, Internet, hao mòn. Không yêu cầu GPU, API key thương mại hay thẻ tín dụng.

- Hạ tầng: VMware Workstation Pro bản miễn phí phù hợp điều khoản hiện hành hoặc Linux/KVM được người dùng duyệt, Ubuntu, OpenStack/DevStack. Kiểm tra giấy phép và điều kiện tải bản chính thức. Không chuyển sang VPS nếu gặp lỗi nested KVM.
- App: FastAPI, Tesseract, PyTesseract, OpenCV, Pillow; dữ liệu ngôn ngữ vie/eng chạy local. Không Google Vision, Textract, Azure AI Vision hoặc API LLM.
- Monitoring/traffic: Prometheus, Node Exporter, Grafana OSS, HAProxy Community, JMeter. Docker Engine + Compose trên Ubuntu, không yêu cầu Docker Desktop. Git local hoặc GitHub Free tùy chọn.
- Trước thêm dependency: ghi tên/version, license, nguồn, chức năng, chi phí và khả năng offline/self-host. Nếu không xác minh miễn phí hoặc điều khoản không phù hợp, không cài; đề xuất lựa chọn miễn phí và báo blocker. Không tự mua, đăng ký trial, mở billing hoặc cấp quyền tài khoản.
- Không upload dữ liệu OCR ra Internet; chỉ tải package/image từ nguồn đáng tin cậy. Không mở lab công khai. Windows 10 đã hết hỗ trợ thông thường; xác minh trạng thái cập nhật và giữ lab nội bộ, không tự tắt bảo mật.
- Nghiệm thu: inventory phiên bản/license, không billing dependency; kiểm OCR hoạt động không cần outbound sau bootstrap, vẫn kiểm VM Internet theo rubric. Ghi các ngoại lệ được người dùng xác nhận; không tuyên bố đã nghiệm thu khi chưa chạy.
