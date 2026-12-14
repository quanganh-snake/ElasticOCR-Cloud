# Module contracts — baseline để nhóm thống nhất

## Identity và cấu hình

- Worker được nhận diện bằng project UUID và pool marker chuyên biệt (`autoscale_pool=ocr-workers` là giá trị đề xuất cho Nova metadata). Dùng UUID instance làm identity; hostname/IP chỉ để hiển thị/định tuyến. Không chọn VM để xóa chỉ dựa trên prefix tên. Xác minh SDK/API release hỗ trợ metadata/discovery phù hợp.
- Cấu hình externalized: `OS_CLOUD`/credential ngoài repo, project/pool, network/image/flavor UUID hoặc lookup duy nhất được xác minh, security group, HAProxy control endpoint, Prometheus URL. Không commit credential. Dùng một pool chuyên biệt cho bài demo.
- VM mặc định được tạo bằng template user-data được quản lý version. Với VM tạo từ Horizon: cung cấp image có agent được preinstall + tự start, hoặc luồng launch template tự động bắt buộc; không coi thao tác paste cloud-init thủ công cho từng VM là đáp ứng tự động 2a. Nếu hỗ trợ VM ngoài pool, xác định phạm vi với giảng viên.

## App, traffic, monitoring

- FastAPI port dự kiến 8000: `GET /health` trả 200 khi app sẵn sàng; `GET /instance` trả hostname/instance nhận diện được; `GET /` phục vụ UI; `POST /api/ocr` nhận multipart `file`, `language` (vie/eng), trả JSON theo `ocr-workload.md`; `GET /metrics` cung cấp app metrics. OCR có giới hạn input, concurrency và timeout. HAProxy frontend port dự kiến 8080, health check `/health`; JMeter truy cập frontend, không hardcode từng backend.
- Node Exporter :9100, Prometheus :9090, Grafana :3000 là defaults dự kiến. Chỉ mở trên mạng/nguồn cần thiết. Prometheus là pull; target labels phải được kiểm tra bằng `/api/v1/targets`. Chuẩn hóa `instance_id`, `pool`, `job` từ discovery metadata có thật; nếu release không expose pool marker, dùng dedicated project hoặc registry file_sd sinh từ OpenStack API có filter chính xác. Không tự giả định relabel key tồn tại. Nếu service chạy trong container, kiểm tra đường đi từ chính container.
- CPU % từ delta/rate của `node_cpu_seconds_total{mode="idle"}`; chuẩn hóa theo VM, rồi tính trung bình trên worker đủ điều kiện (ready và freshness đạt). Không coi missing/NaN/stale là 0. So sánh số worker mong đợi và số sample hợp lệ trước scale.

## Scaling baseline

- min=1, initial=1, max=3; CPU >=80% liên tục 60s -> +1; CPU <=20% liên tục 120s -> -1. Poll 15s, cooldown 120s tính sau khi hành động hoàn tất. Các giá trị là đề xuất cấu hình, không phải kết quả benchmark.
- Chỉ một mutation đang diễn ra/pool. Count gồm VM ACTIVE/BUILD và tài nguyên đang xóa cho tới khi xác nhận biến mất; chặn scale mới khi lifecycle chưa ổn định. Chỉ scale khi đủ metrics của pool ready; không scale trong bootstrap/reconcile lỗi.
- Out: tạo VM qua Nova SDK, chờ ACTIVE + app healthy + metrics hợp lệ, reconcile membership HAProxy; timeout -> log và reconcile, không tạo bản sao mù. In: chọn worker thuộc pool (ưu tiên mới nhất còn đủ capacity), drain khỏi HAProxy, chờ session và OCR in-flight về 0, kiểm chứng trên worker; nếu timeout hoặc không xác minh được thì HOLD/rollback drain, không xóa, xóa bằng Nova API, xác nhận VM biến mất và target/backend được dọn. Không xóa VM unmanaged.
- Sau restart đọc lại Nova, Prometheus, HAProxy; không dựa vào counter trong RAM. Persist operation ID/UUID hoặc reconcile được trạng thái; timeout API là kết quả chưa biết, không tự retry mutation khi chưa xác minh. Không scale-in nếu không có metrics hoặc không drain an toàn.

## Evidence

Log controller: UTC timestamp, pool, metric window/coverage, desired/current count, decision/reason, operation/instance ID, result; redact secrets. Cùng timeline Grafana, JMeter, Nova và HAProxy. Tất cả kết quả live phải có bằng chứng; biểu đồ giả lập ghi rõ synthetic.

OCR metrics contract: xem `ocr-workload.md`; chỉ thu thập số liệu tổng hợp, không label filename, text, request ID hoặc dữ liệu cá nhân. Không dùng app metrics thiếu hoặc stale làm bằng chứng drain an toàn.
