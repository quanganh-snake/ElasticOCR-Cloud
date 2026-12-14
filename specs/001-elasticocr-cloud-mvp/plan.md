# Implementation Plan: Hoàn thiện ElasticOCR Cloud MVP

**Branch**: `001-elasticocr-cloud-mvp` | **Date**: 2026-12-13 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-elasticocr-cloud-mvp/spec.md`

## Summary

Xây dựng lát cắt MVP từ nền tảng OpenStack đã kiểm chứng: worker OCR tự cấu hình, metrics và
discovery tự động, HAProxy chỉ phục vụ worker READY, controller reconcile pool 1–3 worker và bộ
benchmark fixed-vs-elastic. Mỗi lớp được triển khai như dịch vụ native có systemd unit, cấu hình
versioned và test gate trước khi nối vào lớp sau.

## Technical Context

**Language/Version**: Python 3.12 trên Ubuntu Server 24.04 AMD64

**Primary Dependencies**: FastAPI, Uvicorn, Tesseract/pytesseract, prometheus-client,
openstacksdk, httpx, pydantic-settings; Prometheus, node_exporter, Grafana OSS và HAProxy

**Storage**: Filesystem tạm thời cho upload trong mỗi request; YAML/JSON cho cấu hình và manifest;
không có database trong MVP

**Testing**: pytest (unit/contract/integration), Ruff, mypy, shellcheck và smoke test Bash/PowerShell;
JMeter cho workload nghiệm thu

**Target Platform**: Worker Ubuntu 24.04 AMD64 do Nova/KVM tạo; controller/monitoring chạy trên
Ubuntu host của lab VMware

**Project Type**: Nhiều dịch vụ Python nhỏ cùng hạ tầng cấu hình native

**Performance Goals**: Pilot OCR đạt ít nhất 95% request thành công; worker/discovery hội tụ trong
60 giây; worker lỗi ngừng nhận request mới trong 15 giây; báo cáo p95 và throughput từ dữ liệu thật

**Constraints**: Host 6 vCPU/20 GiB RAM, pool 1–3 worker loại `ocr.small`; không dữ liệu nhạy cảm;
HTTPS egress từ worker qua `http://172.24.4.1:8888`; scale-in phải drain và bảo vệ ownership

**Scale/Scope**: Một OpenStack all-in-one, tối đa 3 worker, một controller active, một endpoint OCR,
fixture PNG/JPEG tiếng Việt/Anh; không PDF nhiều trang, queue, Swift, database, GPU hoặc HA controller

**Demo extension**: Trang preview same-origin do worker phục vụ tại `/demo`, đi qua HAProxy
như API; không công bố Internet khi thiếu DNS/TLS/xác thực. Load profile dùng ảnh lớn
hợp lệ và nhiều client qua endpoint chung; bằng chứng scale là inventory Nova và
Prometheus/JTL thật, không phải animation hoặc mock. Nếu host lab không thể truy cập,
URL chỉ là địa chỉ nội bộ và gate nghiệm thu giữ trạng thái chưa kiểm chứng.

Chế độ `observe` vẫn hội tụ HAProxy theo inventory worker sở hữu và readiness để
hoàn thành gate phân tải; chỉ mutation Nova (create/delete/address) bị cấm. Socket
chỉ nằm trong host, mọi slot phải giữ trạng thái disabled khi metrics thiếu hoặc cũ.

## Constitution Check

*GATE: PASS trước Phase 0; PASS lại sau Phase 1.*

| Nguyên tắc | Bằng chứng trong thiết kế | Kết quả |
|---|---|---|
| Hạ tầng thật | OpenStack/KVM hiện có là target; quickstart kiểm tra Nova, Neutron và request OCR thật | PASS |
| Tái lập | cloud-init, systemd, config và manifest nằm trong repo; không thao tác cài worker bằng tay | PASS |
| An toàn | config dùng tham chiếu secret ngoài repo; ownership guard và drain là bắt buộc | PASS |
| Quan sát trước autoscaling | metrics/discovery/health được hoàn thành trước controller mutation | PASS |
| Cổng chất lượng | task theo thứ tự unit → worker smoke → monitoring → LB → controller → benchmark | PASS |

Không có ngoại lệ cần ghi vào Complexity Tracking. Sau Phase 1, contracts đã quy định validation,
ownership, readiness và lỗi; data model đã quy định state transition và operation idempotency, nên
các gate vẫn PASS.

## Project Structure

### Documentation (this feature)

```text
specs/001-elasticocr-cloud-mvp/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── openapi.yaml
│   └── controller-config.schema.json
└── tasks.md
```

### Source Code (repository root)

```text
services/
├── worker/
│   ├── elasticocr_worker/
│   ├── pyproject.toml
│   └── tests/
└── controller/
    ├── elasticocr_controller/
    ├── pyproject.toml
    └── tests/

infra/
├── cloud-init/
├── systemd/
├── haproxy/
├── prometheus/
└── grafana/

configs/
├── worker.example.env
└── controller.example.yaml

scripts/
├── bootstrap-worker-image.sh
├── deploy-observability.sh
├── deploy-controller.sh
└── smoke-elasticocr.sh

tests/
├── contract/
├── integration/
└── fixtures/

load-testing/
├── elasticocr.jmx
└── README.md

docs/
├── deployment-manifest.example.yaml
└── operations.md
```

**Structure Decision**: Tách worker và controller thành hai package độc lập vì vòng đời, quyền và
target runtime khác nhau. Hạ tầng native được nhóm theo component để cloud-init chỉ tham chiếu artifact
đã version hóa. Test liên dịch vụ nằm ở `tests/`, còn unit test nằm cạnh từng service.

## Complexity Tracking

Không có vi phạm constitution. Hai service là ranh giới tối thiểu cần thiết: worker không được giữ
credential quản trị cloud, controller không được xử lý tài liệu OCR.
