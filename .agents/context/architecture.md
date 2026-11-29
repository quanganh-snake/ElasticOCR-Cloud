# Architecture — baseline đề xuất, chưa triển khai

```mermaid
flowchart TD
  J[JMeter trên Windows] --> H[HAProxy]
  H --> W[OpenStack OCR workers / FastAPI + Tesseract]
  P[Prometheus] -->|scrape :9100| W
  P -->|instance discovery| O[OpenStack APIs]
  G[Grafana] --> P
  A[Python Auto Scaler] -->|query| P
  A -->|create/delete| O
  A -->|reconcile membership| H
  O -->|boot image + user data| W
  B[Browser] --> H
  B --> D[Horizon]
  D --> O
```

OpenStack All-in-One chạy bên trong Ubuntu cloud-host. Nova, Neutron, Glance, Keystone, Placement và Horizon là tập lõi; không cài thêm Heat/Octavia/Ceph mặc định. Cinder nếu boot volume cần thiết và tài nguyên cho phép. Docker Compose có thể đóng gói dịch vụ phụ trợ Prometheus, Grafana, controller, HAProxy; không dùng container thay worker VM. Network phải cho Windows truy cập các endpoint được phép; worker có đường ra Internet, monitoring và HAProxy có đường đến worker qua fixed IP nếu khả thi. Floating IP chỉ khi cần; kiểm chứng thực tế.

Luồng: tạo worker từ image + user-data mặc định -> cloud-init cài/khởi động FastAPI, Tesseract + dữ liệu ngôn ngữ vie/eng và Node Exporter -> Prometheus discovery/scrape -> readiness (Nova ACTIVE, health, metrics hợp lệ) -> đăng ký HAProxy -> JMeter tạo tải -> controller đánh giá metrics -> tạo hoặc drain/xóa VM trong pool. Nova ACTIVE không đồng nghĩa dịch vụ sẵn sàng.

## Ownership đề xuất

- Infra: `infrastructure/` (DevStack, image/flavor, network).
- Provisioning: `provisioning/` (cloud-init, bootstrap).
- App: `application/`; traffic: `load-balancer/`, `load-testing/`.
- Metrics: `monitoring/`; controller: `autoscaler/`.
- Compose và script vận hành: root + `scripts/`; tài liệu: `docs/`.

Các path trên là convention cho codebase tương lai, không phải file ứng dụng đã có trong gói Agent Skills. Không tạo trùng nếu codebase hiện tại có convention khác đã được duyệt. Mọi interface dùng chung xem `contracts.md`.

OCR đồng bộ, stateless, không queue/database: browser/JMeter gửi multipart qua HAProxy, worker xử lý cục bộ và trả JSON; browser cho tải text. CPU metrics là tín hiệu scaling, OCR metrics là evidence bổ sung. Dừng nhận traffic và chờ OCR đang chạy kết thúc trước xóa. Xem `ocr-workload.md`; không cần GPU hoặc API cloud.
