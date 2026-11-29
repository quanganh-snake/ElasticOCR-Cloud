# Project brief

Nguồn yêu cầu: `Project_details.pdf` (2 trang, tài liệu môn Điện toán đám mây HUST do người dùng cung cấp). Bản PDF không được sao chép vào bộ skill; đặt tài liệu gốc trong repo hoặc giữ ở nguồn được phép truy cập khi triển khai.

| ID | Yêu cầu từ đề bài | Tỷ trọng |
|---|---|---|
| 1a | IaaS mã nguồn mở cung cấp VM | Công việc 1: 30% |
| 1b | Mạng ảo cho VM truy cập Internet | |
| 1c | GUI và API điều khiển IaaS | |
| 2a | Công cụ giám sát tự triển khai trong VM khi tạo, không thao tác người dùng | Công việc 2: 40% |
| 2b | Dữ liệu giám sát tự động về máy chủ, không cấu hình người dùng | |
| 3a | Mô phỏng tải và theo dõi tải/tài nguyên | Công việc 3: 30% |
| 3b | Tự động scale out/in theo ngưỡng qua API IaaS | |

Đề bài nêu 80% và 20% CPU là ví dụ, không phải ngưỡng bắt buộc. Scale là thay đổi số VM, không phải nâng/hạ flavor. Tất cả yêu cầu phải demo thực tế. Nhóm 5 thành viên, ngôn ngữ tùy chọn, nộp chương trình + mã nguồn + báo cáo khoảng 10–15 trang; nộp muộn trừ 1 điểm/ngày. Báo cáo mô tả bài toán/giải pháp, phân chia công việc, hướng dẫn chạy/cài đặt mã nguồn, tài liệu/mã nguồn tham khảo; không chép code vào báo cáo. Dùng lại code/thư viện phải ghi rõ và hiểu chức năng; trường hợp không tham chiếu bị 0 điểm.

## Baseline nhóm đã chọn về hướng đề tài

ElasticOCR Cloud (`elastic-ocr-cloud`): OpenStack + Prometheus + Python Auto Scaler cho dịch vụ OCR tài liệu thực tế, Tesseract chạy CPU; các quyết định chi tiết trong architecture/contracts là đề xuất cần kiểm chứng. Monitoring pull được chọn vì Prometheus được đề bài gợi ý; nếu giảng viên yêu cầu agent chủ động push, cần xác nhận và thay đổi thiết kế trước khi chốt nghiệm thu 2b.

Không coi Kubernetes, public cloud, HA production, Ceph hay dịch vụ không phục vụ 1a–3b là phạm vi bắt buộc.

## Phạm vi sản phẩm và thực nghiệm

MVP: web upload ảnh PNG/JPEG, OCR tiếng Việt/Anh, trả text và tải TXT; worker stateless, tự giám sát và co giãn 1–3 VM. So sánh A (1 VM cố định) và B (auto scaling) với cùng workload và điều kiện. Không khẳng định cải thiện nếu chưa đo. Mọi phần mềm/dịch vụ phải đáp ứng Zero-Cost & Self-Hosted First. Các yêu cầu sản phẩm này là thiết kế nhóm, không phải tiêu chí bổ sung của giảng viên.
