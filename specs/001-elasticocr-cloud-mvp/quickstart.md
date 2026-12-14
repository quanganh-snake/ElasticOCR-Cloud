# Quickstart Validation: ElasticOCR Cloud MVP

Tài liệu này là cổng kiểm chứng dự kiến cho implementation. Chạy từ repository root trên Ubuntu host
trừ khi có ghi `[Windows]`. Không đưa password, token hoặc private key vào output lưu trữ.

## 1. Prerequisites

- VM Ubuntu host đang chạy; KVM, DevStack, br-ex, Tinyproxy và 20 unit DevStack active.
- Project `demo` có image `ubuntu-noble-amd64`, flavor `ocr.small`, network `private`, key `ocr-key`
  và security group `ocr-workers`.
- Python 3.12, Tesseract language data, Prometheus, Grafana, HAProxy và JMeter được cài bởi các task
  tương ứng; không cài thủ công trong worker.
- Tạo file cấu hình thật ngoài Git từ các file `.example` và cung cấp credential qua permission 0600.

## 2. Gate A — Infrastructure baseline

```bash
./run-openstack-smoke-test.sh
```

Expected: KVM/nested VM/network/cloud-init/DNS/HTTPS proxy đều PASS, không có failed systemd unit.

## 3. Gate B — Worker image and OCR contract

```bash
./scripts/bootstrap-worker-image.sh --validate-only
./scripts/bootstrap-worker-image.sh --prepare-host
./scripts/smoke-worker-provision.sh
./scripts/smoke-elasticocr.sh worker
```

Expected: worker được tạo không cần SSH cài đặt; `/healthz` và `/readyz` PASS; fixture OCR trả 200,
`request_id`, `worker_id`, text kỳ vọng; input sai trả đúng lỗi theo [OpenAPI](contracts/openapi.yaml).

## 4. Gate C — Observability and load balancing

```bash
./scripts/deploy-observability.sh --check
./scripts/deploy-controller.sh --mode observe
./scripts/smoke-elasticocr.sh discovery
./scripts/smoke-elasticocr.sh load-balancer
```

Expected: mọi worker READY xuất hiện trong targets trong 60 giây; endpoint chung chia request cho ít
nhất hai worker; khi một worker unhealthy, nó bị loại trong 15 giây.
Chế độ observe chỉ hội tụ backend cho worker thuộc pool và READY; không tạo/xóa VM.
Hai worker được tạo bằng provision smoke riêng để kiểm tra phân tải trước khi bật elastic.

## 5. Gate D — Controller observe-only then mutation

```bash
./scripts/deploy-controller.sh --mode observe
pytest -q services/controller/tests tests/contract
./scripts/smoke-elasticocr.sh controller-observe
```

Review log quyết định. Chỉ khi ownership, freshness, coverage và policy đều đúng mới bật mutation:

```bash
./scripts/deploy-controller.sh --mode elastic
./scripts/smoke-elasticocr.sh scale-cycle
```

Expected: 1→2 khi tải cao đủ cửa sổ; 2→1 sau tải thấp, drain và inflight=0; không có duplicate và
không tác động VM ngoài pool.

## 6. Gate E — Fixed vs elastic experiment

`[Windows]` dùng cùng fixture SHA256 cho cả hai lượt:

```powershell
& $JMeter -n -t .\load-testing\elasticocr.jmx -Jmode=fixed `
  -Jdataset=$Dataset -Jthreads=4 -Jduration=180 -l $FixedJtl
& $JMeter -n -t .\load-testing\elasticocr.jmx -Jmode=elastic `
  -Jdataset=$Dataset -Jthreads=4 -Jduration=180 -l $ElasticJtl
```

Expected: cả hai JTL, manifest, metric và event log được lưu; báo cáo ghi offered/completed rate,
success, p95, error class, CPU/RAM, worker count và provisioning timeline. Không kết luận hiệu năng
tăng nếu dữ liệu thật không chứng minh.

## 6b. Gate F — Browser preview và distributed heavy-image demo

Mở `/demo` qua cùng endpoint HAProxy được ghi trong manifest, gửi một fixture hợp lệ
và một file vượt giới hạn; kiểm tra nội dung, worker ID và lỗi đúng trên trình duyệt.
Chạy JMeter từ ít nhất hai client với fixture ảnh lớn hợp lệ và profile cố định;
giữ tải qua toàn bộ high window, sau đó dừng qua low window. Lưu JTL của từng client,
inventory Nova trước/sau, timeline Prometheus và sự kiện controller. Chỉ ghi PASS
khi inventory thật chứng minh 1→2→1, pool không vượt 3 và OCR qua endpoint chung
vẫn hợp lệ. Không đổi nhãn FAIL thành PASS khi thiếu lab hoặc quyền truy cập.

Mục **OpenStack scaling simulation** trên `/demo` chỉ mô phỏng lời gọi Nova và
timeline 1→2→1 từ ID tạm thời stateless sau khi OCR ảnh ≥1 MiB thành công.
Nó **không gọi OpenStack, không tạo hoặc xóa VM thật**, không chứng minh Gate D/F
và không thay thế inventory/Prometheus/JTL nêu trên.

## 7. Safe stop

Tắt mutation, dừng load, chờ inflight=0, giữ tối thiểu một worker hoặc thu hồi toàn bộ theo chính
sách phiên; sau đó dừng controller. Chỉ shutdown Ubuntu host sau khi kiểm tra Nova state. Không dùng
`clean.sh` như thao tác dừng định kỳ.
