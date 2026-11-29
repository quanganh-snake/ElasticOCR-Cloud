---
name: integration-demo-report
description: Use this skill when integrating ElasticOCR Cloud modules, planning or executing end-to-end acceptance against HUST requirements 1a–3b, preparing a live demonstration, evidence, troubleshooting cross-module regressions, or writing the 10–15 page report and team contribution/install/reference sections (bảo vệ, báo cáo, nghiệm thu). Trigger for checking whether the entire project meets the assignment. Do not use for a single isolated implementation bug unless it affects cross-module acceptance.
---


# Integration, demo and academic report

1. Đọc `.agents/context/project-brief.md`, `architecture.md`, `contracts.md`. Lập matrix yêu cầu -> test -> bằng chứng; dùng [acceptance checklist](references/runbook.md) và [evidence template](assets/acceptance-template.md).
2. Preflight: xác thực Nova/Neutron/Horizon, image/template, monitoring discovery, app/LB, controller dry-run, quota/capacity, thời gian đồng bộ; không có live access thì chỉ lập plan, ghi NOT RUN.
3. Chạy theo thứ tự 1a–1c, 2a–2b, 3a–3b. Chỉ chuyển bước khi dependency pass hoặc ghi blocker. Tạo VM từ flow chuẩn, quan sát không cài tay; JMeter qua LB; quan sát controller gọi API, VM mới ready, target/backend tự xuất hiện, drain/delete khi low load.
4. Lưu timeline có UTC, UUID, screenshot/log redacted, config/version. Phân biệt actual và expected; không lấy chart minh họa thay live evidence. Với lỗi, xác định module owner rồi kích hoạt skill tương ứng.
5. Viết báo cáo 10–15 trang: bài toán/giải pháp, kiến trúc, phân chia 5 thành viên thực tế, hướng dẫn cài/chạy mã nguồn, kết quả demo, hạn chế, tài liệu/mã nguồn tham khảo. Không chép code vào báo cáo, không gán thành tích chưa xác nhận.

## Gotchas
- Đề bài chấm 30/40/30; 2a/2b phải zero-touch, không chỉ agent cài sẵn thủ công sau boot.
- API create/delete phải là tự động, không nhấn Horizon để thay thế 3b.
- Đề bài nêu ngưỡng CPU ví dụ; ghi threshold đã dùng thực tế.
- Trích dẫn code/thư viện tái sử dụng; nếu chưa biết đóng góp nhóm, dùng placeholder rõ ràng.

## OCR acceptance

Demonstrate PNG/JPEG OCR in vie/eng, automatic engine and exporter provisioning, JMeter multipart through HAProxy, safe drain and A/B fixed versus elastic comparison. Include zero-cost dependency inventory and distinguish planned versus observed performance. OCR product scope is group design, not an extra rubric requirement.
