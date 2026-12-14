# Phase 0 Research: ElasticOCR Cloud MVP

## Quyết định 1: Native services thay cho container orchestration

**Decision**: Chạy worker, controller, Prometheus, Grafana và HAProxy bằng package/virtualenv cùng
systemd trên Ubuntu.

**Rationale**: Runbook đã chọn native services; ngân sách lab nhỏ và Neutron/iptables đang hoạt động.
Cách này giảm một lớp networking, dễ xem journal và phù hợp yêu cầu không phụ thuộc dịch vụ trả phí.

**Alternatives considered**: Docker Compose giúp đóng gói nhưng thêm bridge/iptables và chưa cần cho
MVP; Kubernetes vượt quá phạm vi và tài nguyên.

## Quyết định 2: OCR đồng bộ có giới hạn

**Decision**: Worker nhận multipart PNG/JPEG, xử lý đồng bộ, giới hạn kích thước/concurrency/timeout,
trả JSON và dọn file tạm trong `finally`.

**Rationale**: Đủ cho workload JMeter và dễ gắn inflight metric để drain an toàn. Fixture nhỏ không
cần hàng đợi hoặc lưu trữ lâu dài.

**Alternatives considered**: Queue bất đồng bộ phù hợp tài liệu dài nhưng làm phát sinh broker,
trạng thái job và storage; PDF nhiều trang được hoãn khỏi MVP.

## Quyết định 3: Prometheus pull với OpenStack service discovery

**Decision**: Prometheus khám phá instance theo project/tag/metadata, relabel địa chỉ Floating IP và
scrape node exporter cùng metrics ứng dụng. Target chỉ được chấp nhận nếu thuộc pool.

**Rationale**: Worker mới tự xuất hiện mà không sửa file target, đồng thời metrics vẫn có nhãn instance
để controller và dashboard truy nguyên.

**Alternatives considered**: Danh sách target tĩnh không đáp ứng tự động; push gateway không phù hợp
metric máy chạy lâu và làm mờ health của target.

## Quyết định 4: HAProxy runtime API và health gate

**Decision**: Dùng các slot backend định trước, controller/reconciler cập nhật địa chỉ qua runtime
socket, chỉ enable worker khi `/readyz` PASS và disable trước khi drain.

**Rationale**: Không cần reload mỗi lần scale và tránh chuyển request đến worker đang boot hoặc bị lỗi.

**Alternatives considered**: Viết lại config rồi reload đơn giản hơn nhưng có race khi mutation liên
tục; proxy discovery động khác thêm dependency không cần thiết.

## Quyết định 5: Controller theo reconciliation loop

**Decision**: Mỗi chu kỳ đọc inventory thật, metrics đủ mới/coverage, các operation đang dở và cấu
hình policy; sau đó tối đa một mutation. Operation ID và ownership metadata làm retry idempotent.

**Rationale**: Cloud API có thể timeout sau khi đã nhận lệnh. Reconcile trước retry ngăn tạo/xóa trùng
và bảo vệ VM ngoài pool.

**Alternatives considered**: Script tuần tự theo cron không quản lý trạng thái dở dang; event-only
không đủ vì metric và inventory có thể mất sự kiện.

## Quyết định 6: Policy khởi đầu và tuning

**Decision**: Pool 1–3; lấy trung bình CPU của worker READY, yêu cầu metrics mới và đủ coverage;
scale-out khi tải cao liên tục 60 giây, scale-in khi tải thấp liên tục 120 giây, cooldown cấu hình được,
mỗi vòng thay đổi một worker. Ngưỡng CPU được khóa sau pilot và ghi trong manifest.

**Rationale**: Cửa sổ bất đối xứng giảm thrashing và phù hợp kịch bản demo trong runbook. Không đóng
đinh ngưỡng trước khi có baseline thật.

**Alternatives considered**: Một sample tức thời dễ dao động; step scaling nhiều worker vượt ngân sách
lab và khó chứng minh an toàn.

## Quyết định 7: Egress HTTPS qua proxy đã kiểm chứng

**Decision**: cloud-init cấu hình apt và biến proxy dùng `http://172.24.4.1:8888`; smoke test bắt buộc
kiểm tra HTTPS qua proxy trước khi cài package.

**Rationale**: Đường nested OVN qua VMware NAT có MTU hiệu dụng 1442 và direct TLS đã lỗi, trong khi
Tinyproxy trên br-ex đã vượt smoke test.

**Alternatives considered**: Ép MTU VMnet8 không giải quyết đường hiện tại; bridge vật lý làm tăng rủi
ro mạng và không cần cho lab nội bộ.

## Quyết định 8: Bằng chứng nghiệm thu và khả năng tái lập

**Decision**: Lưu JMX, raw JTL, manifest, log sự kiện đã lọc bí mật và dashboard export; fixed và elastic
dùng cùng fixture/checksum/load profile. Không commit dữ liệu tài liệu thật.

**Rationale**: Cho phép so sánh công bằng và kiểm tra kết luận. Closed-loop load phải báo cả offered
và completed rate.

**Alternatives considered**: Chỉ chụp dashboard không đủ tái lập; số liệu tổng hợp không có raw result
khó kiểm chứng.

## Kết luận nghiên cứu

Không còn `NEEDS CLARIFICATION`. Các thông số cần pilot (ngưỡng CPU, timeout OCR chính xác) là giá trị
cấu hình được và có task đo/khóa trước nghiệm thu, không làm thay đổi phạm vi hay kiến trúc.
