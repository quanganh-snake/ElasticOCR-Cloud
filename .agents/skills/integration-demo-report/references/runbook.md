# Acceptance matrix

| ID | Live action | Evidence required |
|---|---|---|
| 1a | Launch VM bằng OpenStack | Nova UUID + ACTIVE/console |
| 1b | VM truy cập Internet | guest DNS/TCP/HTTP test, topology |
| 1c | GUI và API | Horizon thao tác + API/CLI response đã redaction |
| 2a | Launch worker mới không cài tay | launch template/image, cloud-init/service status |
| 2b | Worker tự xuất hiện metrics | targets/metrics/Grafana, không static config per VM |
| 3a | JMeter tăng/giảm tải | JTL + CPU/RAM timeline, actual numbers |
| 3b | CPU vượt/giảm ngưỡng liên tục | controller decision + Nova create/delete UUID, count, readiness, LB drain |

Chạy 1→2→1 tối thiểu để chứng minh cả hướng; mục tiêu 1→2→3→2→1 khi host đủ capacity. Đảm bảo không vượt max, không dưới min, không xóa unmanaged. Đối chiếu JMeter/Prometheus/Nova/HAProxy timestamp; giữ ảnh và logs đã redaction trong thư mục evidence do nhóm chọn. Trước demo chuẩn bị rollback/dừng load và disable controller theo quy trình có sẵn; không teardown mù.

Báo cáo dự kiến: 1–2 trang yêu cầu, 2–3 kiến trúc/giải pháp, 2–3 triển khai, 2–3 kiểm thử/đánh giá, 1–2 phân công/hướng dẫn/tài liệu tham khảo (điều chỉnh tổng 10–15 theo thực tế). Không paste source code; có thể dùng sơ đồ, bảng, thuật toán diễn giải. Nêu rõ pull monitoring và xác nhận tiêu chí 2b nếu cần. Source provenance: URL, version/commit, scope reuse.

OCR evidence: fixture hash, upload and recognized text from non-sensitive fixture, engine/language version, JTL and matched CPU timeline, new VM processing actual OCR, scale-in after no active jobs. Run A fixed 1 VM and B autoscaling under comparable conditions; report throughput, p95, errors and host bottlenecks honestly. Check zero-cost/self-hosted inventory and note Prometheus pull interpretation still needs confirmation.
