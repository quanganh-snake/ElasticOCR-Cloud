# Tasks: Hoàn thiện ElasticOCR Cloud MVP

**Input**: Design documents from `/specs/001-elasticocr-cloud-mvp/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Test-first là bắt buộc theo constitution; mỗi phase phải đạt checkpoint trước phase sau.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể làm song song vì khác file và không phụ thuộc task chưa hoàn tất
- **[Story]**: Liên kết trực tiếp tới user story trong spec

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Tạo cấu trúc, tooling và baseline có thể tái lập.

- [X] T001 Khởi tạo Git repository, `.gitignore` bí mật/artifact lớn và `.gitattributes` LF cho shell trong `.gitignore` và `.gitattributes`
- [X] T002 Tạo cây thư mục đúng `plan.md` với placeholder package trong `services/`, `infra/`, `configs/`, `scripts/`, `tests/`, `load-testing/` và `docs/`
- [X] T003 [P] Khởi tạo package worker Python 3.12 và dependency lock trong `services/worker/pyproject.toml` và `services/worker/uv.lock`
- [X] T004 [P] Khởi tạo package controller Python 3.12 và dependency lock trong `services/controller/pyproject.toml` và `services/controller/uv.lock`
- [X] T005 [P] Cấu hình Ruff, mypy, pytest và coverage dùng chung trong `./pyproject.toml`
- [X] T006 [P] Thêm secret scan và lint shell/YAML/JSON vào `./.pre-commit-config.yaml`
- [X] T007 [P] Tạo fixture PNG/JPEG không nhạy cảm, expected text và SHA256 manifest trong `tests/fixtures/manifest.yaml`
- [X] T008 Ghi baseline thực tế gồm DevStack commit, image checksum, VM profile và proxy trong `docs/deployment-manifest.example.yaml`

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Contract, cấu hình, logging và helper OpenStack dùng chung trước mọi story.

**⚠️ CRITICAL**: Không bắt đầu user story trước khi phase này PASS.

- [X] T009 [P] Tạo validator contract từ `contracts/openapi.yaml` trong `tests/contract/test_openapi_contract.py`
- [X] T010 [P] Tạo validator JSON Schema từ `contracts/controller-config.schema.json` trong `tests/contract/test_controller_config_contract.py`
- [X] T011 [P] Định nghĩa cấu hình worker không chứa secret trong `configs/worker.example.env`
- [X] T012 [P] Định nghĩa cấu hình controller mẫu và quan hệ min/max, low/high trong `configs/controller.example.yaml`
- [X] T013 Tạo structured logging với redaction request/token/credential trong `services/worker/elasticocr_worker/logging.py` và `services/controller/elasticocr_controller/logging.py`
- [X] T014 Tạo helper smoke dùng OpenStack project `demo` và proxy nội bộ trong `scripts/lib/openstack-lab.sh`

**Checkpoint**: Contract/schema parse được, fixture checksum đúng, config không chứa credential.

## Phase 3: User Story 1 — Cung cấp OCR tự động trên worker (Priority: P1) 🎯 MVP

**Goal**: Tạo worker tự cấu hình và xử lý OCR hợp lệ mà không SSH cài thủ công.

**Independent Test**: Tạo một worker mới từ mẫu, chờ READY, gửi fixture và đối chiếu text/worker ID;
input sai bị từ chối và file tạm được dọn.

### Tests for User Story 1

- [X] T015 [P] [US1] Viết unit test lifecycle, validation và cleanup của OCRRequest trong `services/worker/tests/test_request_model.py`
- [X] T016 [P] [US1] Viết contract test `/healthz`, `/readyz`, `/api/ocr` và mã lỗi trong `tests/contract/test_worker_api.py`
- [X] T017 [P] [US1] Viết integration test OCR fixture, timeout, concurrency và temp cleanup trong `tests/integration/test_worker_ocr.py`
- [X] T018 [P] [US1] Viết smoke test cloud-init tạo worker không thao tác thủ công trong `scripts/smoke-worker-provision.sh`

### Implementation for User Story 1

- [X] T019 [US1] Implement OCRRequest model theo `data-model.md` mục `OCRRequest.request_id`, `OCRRequest.filename`, `OCRRequest.content_type`, `OCRRequest.size_bytes`, `OCRRequest.language`, `OCRRequest.received_at/completed_at`, `OCRRequest.status`, `OCRRequest.worker_id`, `OCRRequest.text`, `OCRRequest.error_code` trong `services/worker/elasticocr_worker/models.py`
- [X] T020 [US1] Implement bounded concurrency, deadline, Tesseract adapter và guaranteed cleanup trong `services/worker/elasticocr_worker/ocr_service.py`
- [X] T021 [US1] Implement health/readiness state và drain switch trong `services/worker/elasticocr_worker/health.py`
- [X] T022 [US1] Implement API đúng `contracts/openapi.yaml`, multipart validation và stable errors trong `services/worker/elasticocr_worker/api.py`
- [X] T023 [US1] Thêm app bootstrap, request ID middleware và graceful shutdown trong `services/worker/elasticocr_worker/main.py`
- [X] T024 [P] [US1] Tạo systemd unit hardened và env file reference trong `infra/systemd/elasticocr-worker.service`
- [X] T025 [P] [US1] Tạo cloud-init cài package, Tesseract `vie+eng`, proxy, node exporter và worker unit trong `infra/cloud-init/ocr-worker.yaml`
- [ ] T026 [US1] Tạo script build/validate golden image và ghi checksum/version trong `scripts/bootstrap-worker-image.sh`
- [X] T027 [US1] Tạo worker smoke runner dùng fixture manifest và kiểm tra cleanup trong `scripts/smoke-elasticocr.sh`

**Checkpoint**: US1 PASS độc lập; một worker mới phục vụ OCR và contract tests xanh.

## Phase 4: User Story 2 — Quan sát và phân phối tải (Priority: P2)

**Goal**: Worker tự xuất hiện trong metrics/backend; endpoint chung chỉ gửi tới worker READY.

**Independent Test**: Hai worker nhận request qua endpoint chung, target tự discover; worker unhealthy
bị loại trong 15 giây.

### Tests for User Story 2

- [X] T028 [P] [US2] Viết unit test metric label, inflight gauge và readiness trong `services/worker/tests/test_metrics.py`
- [X] T029 [P] [US2] Viết integration test OpenStack discovery lọc project/tag/pool trong `tests/integration/test_prometheus_discovery.py`
- [X] T030 [P] [US2] Viết integration test HAProxy READY/unhealthy và phân phối hai worker trong `tests/integration/test_haproxy_routing.py`

### Implementation for User Story 2

- [X] T031 [US2] Implement Worker model theo `data-model.md` mục `Worker.instance_id`, `Worker.name/address`, `Worker.ownership`, `Worker.lifecycle`, `Worker.readiness`, `Worker.inflight`, `Worker.cpu_percent/ram_percent`, `Worker.created_at/ready_at` trong `services/controller/elasticocr_controller/models.py`
- [X] T032 [US2] Export OCR counters, duration, inflight, readiness và worker identity trong `services/worker/elasticocr_worker/metrics.py`
- [X] T033 [P] [US2] Cấu hình Prometheus OpenStack discovery, relabel ownership và Floating IP trong `infra/prometheus/prometheus.yml`
- [X] T034 [P] [US2] Cấu hình HAProxy frontend `:8080`, health check `/readyz`, runtime socket và ba backend slot trong `infra/haproxy/haproxy.cfg`
- [X] T035 [P] [US2] Tạo Grafana dashboard cho CPU/RAM/inflight/latency/error/worker count trong `infra/grafana/elasticocr-dashboard.json`
- [X] T036 [US2] Tạo deploy/check script Prometheus, Grafana, HAProxy và permissions runtime socket trong `scripts/deploy-observability.sh`
- [X] T037 [US2] Mở rộng `scripts/smoke-elasticocr.sh` với gate discovery, load-balancer và unhealthy ejection

**Checkpoint**: US1+US2 PASS; dashboard/targets/backends hội tụ tự động.

## Phase 5: User Story 3 — Co giãn an toàn theo tải (Priority: P3)

**Goal**: Controller observe-only rồi elastic, reconcile idempotent và scale 1↔2 không mất request.

**Independent Test**: Tải cao tạo một worker, tải thấp drain/xóa một worker; restart/timeout không gây
duplicate và VM ngoài pool không bị tác động.

### Tests for User Story 3

- [X] T038 [P] [US3] Viết unit test policy freshness, coverage, windows, cooldown và step=1 trong `services/controller/tests/test_policy.py`
- [X] T039 [P] [US3] Viết unit test ownership guard và lựa chọn scale-in candidate trong `services/controller/tests/test_ownership.py`
- [X] T040 [P] [US3] Viết unit test operation state machine, ambiguous retry và idempotency trong `services/controller/tests/test_operations.py`
- [X] T041 [P] [US3] Viết contract test mọi field controller config và cross-field invariants trong `services/controller/tests/test_config.py`
- [X] T042 [P] [US3] Viết integration test mock provider cho create, timeout, reconcile, drain và delete trong `services/controller/tests/test_reconcile_integration.py`
- [X] T043 [P] [US3] Viết OpenStack lab test bảo vệ VM ngoài pool trong `tests/integration/test_controller_openstack.py`

### Implementation for User Story 3

- [X] T044 [US3] Implement WorkerPool model theo `data-model.md` mục `WorkerPool.pool_id`, `WorkerPool.min_workers/max_workers`, `WorkerPool.desired/current/ready`, `WorkerPool.image/flavor/network/security_group/key`, `WorkerPool.proxy_url` trong `services/controller/elasticocr_controller/models.py`
- [X] T045 [US3] Implement ScalingPolicy model theo `data-model.md` mục `ScalingPolicy.high_threshold/low_threshold`, `ScalingPolicy.high_window/low_window`, `ScalingPolicy.cooldown`, `ScalingPolicy.metric_max_age`, `ScalingPolicy.min_coverage`, `ScalingPolicy.mutation_enabled` trong `services/controller/elasticocr_controller/models.py`
- [X] T046 [US3] Implement ScalingOperation model theo `data-model.md` mục `ScalingOperation.operation_id`, `ScalingOperation.action`, `ScalingOperation.reason`, `ScalingOperation.target_instance_id`, `ScalingOperation.state`, `ScalingOperation.timestamps` trong `services/controller/elasticocr_controller/models.py`
- [X] T047 [US3] Implement schema loading, env secret references và cross-field validation trong `services/controller/elasticocr_controller/config.py`
- [X] T048 [P] [US3] Implement Prometheus query adapter với freshness/coverage trong `services/controller/elasticocr_controller/metrics_provider.py`
- [X] T049 [P] [US3] Implement OpenStack inventory/create/delete adapter với ownership metadata và operation ID trong `services/controller/elasticocr_controller/cloud_provider.py`
- [X] T050 [P] [US3] Implement HAProxy slot enable/disable/drain adapter trong `services/controller/elasticocr_controller/load_balancer.py`
- [X] T051 [US3] Implement reconciliation loop, observe/elastic mode, cooldown và ambiguous recovery trong `services/controller/elasticocr_controller/reconciler.py`
- [X] T052 [US3] Tạo controller entrypoint, systemd unit và deploy script trong `services/controller/elasticocr_controller/main.py`, `infra/systemd/elasticocr-controller.service` và `scripts/deploy-controller.sh`
- [ ] T053 [US3] Mở rộng `scripts/smoke-elasticocr.sh` với test scale-cycle, drain, restart và timeout reconciliation

**Checkpoint**: US1–US3 PASS; controller log chứng minh policy và ownership, pool không vượt 1–3.

## Phase 6: User Story 4 — Nghiệm thu bằng dữ liệu tái lập (Priority: P4)

**Goal**: Tạo workload và report fixed-vs-elastic có raw evidence, manifest và kết luận trung thực.

**Independent Test**: Hai run cùng fixture/profile tạo đủ JTL, metrics, scaling event và bảng kết quả.

### Tests for User Story 4

- [X] T054 [P] [US4] Viết smoke validation JMX không hardcode dataset/path và assertion tính lỗi trong `tests/contract/test_jmeter_plan.py`
- [X] T055 [P] [US4] Viết validator manifest/artifact completeness và secret scan trong `tests/contract/test_experiment_artifacts.py`

### Implementation for User Story 4

- [X] T056 [US4] Implement ExperimentRun manifest schema theo `data-model.md` mục `ExperimentRun.run_id`, `ExperimentRun.mode`, `ExperimentRun.fixture`, `ExperimentRun.load_profile`, `ExperimentRun.deployment`, `ExperimentRun.artifacts`; outcomes tính từ raw artifacts trong `docs/experiment-run.schema.json`
- [X] T057 [US4] Tạo JMeter plan tham số hóa dataset/threads/ramp/duration, assertions và không lưu body trong `load-testing/elasticocr.jmx`
- [X] T058 [P] [US4] Viết hướng dẫn pilot, fixed, elastic và thư mục result mới trong `load-testing/README.md`
- [X] T059 [P] [US4] Tạo Prometheus query/export script cho CPU/RAM/worker/latency timeline trong `scripts/export-experiment-metrics.py`
- [X] T060 [US4] Tạo script ghép JTL, manifest, metrics và event log thành summary trong `scripts/summarize-experiment.py`
- [X] T061 [US4] Ghi template báo cáo fixed-vs-elastic và checklist bằng chứng trong `docs/experiment-report.md`

**Checkpoint**: US4 PASS; mọi con số công bố truy ngược được raw artifact và manifest.

## Phase 6b: Browser demo và distributed heavy-image load

- [X] T069 [US5] Thêm trang preview `/demo` same-origin, upload PNG/JPEG, kết quả OCR/worker ID/thời gian/lỗi thật trong `services/worker/elasticocr_worker/` và kiểm thử hành vi trong `services/worker/tests/`.
- [X] T070 [US5] Tham số hóa JMeter cho ảnh lớn hợp lệ, endpoint chung và nhiều client trong `load-testing/elasticocr.jmx` cùng hướng dẫn chạy phân tán trong `load-testing/README.md`.
- [ ] T071 [US5] Ghi URL lab thực tế, cách mở trang demo và điều kiện bảo vệ trước khi public Internet trong `docs/operations.md`.
- [ ] T072 [US5] Chạy gate browser OCR, tải hai client, kiểm tra inventory Nova 1→2→1 và JTL/metrics thật; lưu kết quả PASS/FAIL cùng lý do trong `docs/deployment-manifest.yaml`.
- [X] T073 [US5] Mô phỏng riêng Nova create/ready/drain/delete cho upload OCR ≥1 MiB bằng `services/worker/elasticocr_worker/simulation.py`, timeline panel `/demo` và kiểm thử 1→2→1; nhãn rõ không phải VM thật.

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Hardening, vận hành và xác nhận toàn bộ quickstart.

- [ ] T062 [P] Cấu hình least-privilege cloud application credential/role và hướng dẫn tạo ngoài Git trong `docs/security.md`
- [X] T063 [P] Thêm retention cho temp/log/result và journal rate limit trong `docs/operations.md`
- [X] T064 [P] Thêm backup/restore cấu hình cùng rollback từng service trong `docs/operations.md`
- [X] T065 Chạy Ruff, mypy, pytest, shellcheck, schema validation và secret scan; ghi lệnh chuẩn trong `scripts/verify-all.ps1`
- [ ] T066 Chạy toàn bộ gate A–E trong `specs/001-elasticocr-cloud-mvp/quickstart.md` và lưu manifest PASS/FAIL thật trong `docs/deployment-manifest.yaml`
- [ ] T067 Cập nhật runbook theo đường dẫn, service, ngưỡng và sự cố thực tế trong `./Huong-dan-trien-khai-ElasticOCR-Cloud-Windows.md`
- [X] T068 Xóa Sync Impact Report tạm sau review và xác nhận constitution v1.0.0 trong `.specify/memory/constitution.md`

## Dependencies & Execution Order

```text
Phase 1 Setup
    ↓
Phase 2 Foundation
    ↓
US1 Worker OCR (MVP)
    ↓
US2 Observability + HAProxy
    ↓
US3 Autoscaling Controller
    ↓
US4 Experiment Evidence
    ↓
US5 Browser demo + distributed load
    ↓
Polish + Full Quickstart
```

- US1 bắt đầu sau Foundation và tạo MVP độc lập.
- US2 phụ thuộc health/metrics của US1; cấu hình Prometheus, HAProxy và Grafana có thể làm song song.
- US3 phụ thuộc metrics và backend drain của US2; adapter metrics/cloud/LB làm song song sau models/config.
- US4 có thể chuẩn bị JMX/schema sau Foundation nhưng chỉ chạy nghiệm thu khi US1–US3 PASS.
- US5 hiển thị preview qua endpoint chung và chỉ ghi PASS khi kiểm tra VM thật sau US3.

## Parallel Examples

- Sau T002: T003–T007 có thể chạy song song.
- US1: T015–T018 viết song song trước implementation; T024 và T025 khác file.
- US2: T028–T030 viết song song; T033–T035 triển khai song song.
- US3: T038–T043 viết song song; T048–T050 là ba adapter độc lập.
- US4: T054–T055 và T058–T059 có thể chia cho các thành viên khác nhau.

## Implementation Strategy

### MVP First

1. Hoàn tất T001–T014.
2. Hoàn tất T015–T027 và dừng tại checkpoint US1.
3. Chứng minh một worker tự cài và OCR thật trước khi thêm monitoring/controller.

### Incremental Delivery

1. US1: OCR thật trên worker tự động.
2. US2: target discovery, dashboard và endpoint chung.
3. US3: observe-only, sau đó mới bật mutation và chạy scale-cycle.
4. US4: cố định fixture/profile, chạy fixed-vs-elastic và báo cáo dữ liệu thật.
5. US5: preview trình duyệt, tải ảnh lớn hợp lệ từ nhiều client, ghi inventory và kết quả thật.

## Format Validation

- Tổng cộng 73 task: T001–T068 nền tảng, T069–T072 mở rộng demo và T073 mô phỏng cô lập.
- Mọi task đều có checkbox, ID, mô tả hành động và đường dẫn file cụ thể.
- Task phase user story có nhãn `[US1]`–`[US5]`; task song song có `[P]`.
- Tất cả field có constraint trong `data-model.md` được trích dẫn bằng entity.field ở task model tương ứng.
