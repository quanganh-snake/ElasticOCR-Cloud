# ElasticOCR Cloud — Agent Skills & Project Context

**Đề tài:** Xây dựng hệ thống đám mây riêng OpenStack tích hợp giám sát tài nguyên và tự động co giãn máy ảo cho dịch vụ nhận dạng ký tự quang học (OCR).

Gói hướng dẫn cho AI coding agent của nhóm HUST, không phải mã nguồn ứng dụng hoặc bộ cài OpenStack. Baseline: Windows 10 Pro / Acer i5-10500H / 32 GB RAM / 1 TB SSD, Ubuntu 24.04 + VMware + DevStack/OpenStack, Cloud-init, Prometheus/Node Exporter/Grafana, Python/OpenStack SDK, FastAPI/Tesseract/PyTesseract/OpenCV/Pillow/HAProxy/JMeter. Zero-Cost & Self-Hosted First. Nested KVM, release và toàn bộ runtime cần xác minh thực tế.

## Cài đặt

1. Giải nén và chép **cả thư mục ẩn `.agents/`**, `AGENTS.md`, `memory/` vào root repo `elastic-ocr-cloud`. Nếu repo đã có README/AGENTS/memory, merge có review, không ghi đè dữ liệu hiện có. README này có thể merge vào README chính.
2. Dùng coding agent có quyền đọc repo và hỗ trợ Agent Skills. Xác nhận client discover `.agents/skills/` và đọc `AGENTS.md`; nếu không hỗ trợ path mặc định, cấu hình theo tài liệu client hoặc yêu cầu đọc đúng file trực tiếp. Không sao chép memory sang dự án khác.
3. Prompt khởi đầu: `Đọc AGENTS.md, thực hiện giao thức memory đầu phiên, đọc project-brief và environment, dùng skill openstack-infrastructure để lập preflight chỉ đọc. Chưa cài đặt hay thay đổi BIOS/Windows.`
4. Tạo implementation theo module sau khi xác nhận môi trường; chạy từng nghiệm thu, không coi bundle là đã deploy.

## Cấu trúc

```text
ElasticOCR-Cloud-Agent-Skills/
├── AGENTS.md                         # routing, guardrails, memory lifecycle
├── README.md
├── memory/                           # /memory riêng của repo, ban đầu rỗng
│   └── .gitkeep
└── .agents/
    ├── context/                      # stable project context, không phải memory
    │   ├── project-brief.md
    │   ├── environment.md
    │   ├── architecture.md
    │   ├── contracts.md
    │   ├── memory-protocol.md
    │   ├── memory-review-log.md
    │   ├── ocr-workload.md
    │   ├── zero-cost.md
    │   └── sources.md
    ├── skills/
    │   ├── openstack-infrastructure/
    │   ├── openstack-networking/
    │   ├── worker-provisioning/
    │   ├── resource-monitoring/
    │   ├── autoscaling-controller/
    │   ├── ocr-document-processing/
    │   ├── load-testing/
    │   ├── integration-demo-report/
    │   └── project-memory/
    │       # mỗi skill có SKILL.md + references/; assets/scripts khi cần
    ├── evals/                        # 20 prompts mỗi skill; train/validation
    └── scripts/                      # local validator, trace scorer
```

## Skill boundaries

| Skill | Output chính |
|---|---|
| openstack-infrastructure | preflight, OpenStack service/GUI/API/VM evidence |
| openstack-networking | topology, connectivity và SG evidence |
| worker-provisioning | image/template/bootstrap, worker readiness |
| resource-monitoring | discovery, metrics contract, Grafana evidence |
| autoscaling-controller | policy, state machine, safe Nova/LB mutation |
| ocr-document-processing | OCR API/UI, validation, Tesseract, fixtures/tests |
| load-testing | HAProxy data plane, JMeter multipart và benchmark OCR |
| integration-demo-report | acceptance matrix, demo, report 10–15 trang |
| project-memory | retrieval/capture/consolidation/application audit |

Progressive disclosure: client thấy `name` + `description`; khi intent phù hợp đọc `SKILL.md`; chỉ đọc runbook/template khi workflow yêu cầu. AGENTS.md chứa quy tắc bắt buộc; context tách theo chủ đề. Description dùng imperative intent, trigger ngầm, thuật ngữ Việt/Anh, near-miss boundaries. Không tải hết 9 skill mỗi lượt.

## Context và memory

- `.agents/context/`: yêu cầu, thiết kế baseline, hợp đồng module, môi trường, nguồn; chỉ cập nhật khi quyết định được xác nhận.
- `/memory` = `memory/` tại root repo: chỉ bài học mới, thực nghiệm, khó khám phá lại và không trùng nguồn khác. Không pre-seed bài học giả định.
- Đầu phiên quét dòng đầu, đọc bài học liên quan, áp dụng vào plan/test. Cuối phiên kiểm novelty, lưu riêng mỗi lesson và xác nhận tác động. Hằng tuần gộp/xóa bài học đã lỗi thời có căn cứ; hằng tháng đánh giá bằng evidence. Lịch đề xuất có trong protocol, không có scheduler nền.

```bash
python .agents/skills/project-memory/scripts/memory_scan.py --root .
python .agents/skills/project-memory/scripts/memory_scan.py --root . --check
```

Scanner chỉ đọc summary, không tự ghi/xóa file. Tên file kebab-case, dòng đầu actionable summary; template trong skill project-memory. File `.gitkeep` giữ thư mục rỗng, không tính là lesson.

## Kiểm tra bundle và activation

Python 3.10+; scanner/scorer standard library, validator cần PyYAML. Cài PyYAML vào virtual environment phù hợp, không cài global nếu không cần.

```bash
python -m pip install PyYAML
python .agents/scripts/validate_bundle.py
```

Nếu có `skills-ref` chính thức, chạy `skills-ref validate .agents/skills/<skill-name>` cho từng skill. Validator cục bộ không thay thế official validator. Các description đã được thiết kế/kiểm tra tĩnh theo spec; 180 prompt đã gắn nhãn (12 train + 8 validation mỗi skill). Xem `.agents/evals/README.md` để chạy actual activation, 3 lần/prompt, chấm trace JSONL. Xem `.agents/evals/output-quality.md` để kiểm output. **Chưa thực hiện model/client activation evaluation hoặc live OpenStack test**; không có kết quả accuracy/trigger rate thực nghiệm. Khi chọn client, chạy train và validation trước khi tuyên bố description đã tối ưu bằng dữ liệu.

## Nguồn

- https://agentskills.io/specification
- https://agentskills.io/skill-creation/best-practices
- https://agentskills.io/skill-creation/optimizing-descriptions
- Project_details.pdf (đề bài do người dùng cung cấp; không đóng gói lại PDF).
- `.agents/context/sources.md` chứa provenance và tài liệu kỹ thuật để xác minh theo release.

Chưa lựa chọn license cho bộ skill; nhóm quyết định trước khi công bố. Gói v2.0 là baseline thiết kế, cần tinh chỉnh dựa trên trace và trải nghiệm triển khai thực tế.

## Kiểm tra bàn giao v2.0

- Validator cục bộ: 9 skills, 180 labeled queries, 0 lỗi.
- Python script compile: PASS. Memory scanner: kho trống, first-line-only, malformed file và symlink rejection PASS.
- Trace scorer: PASS với dữ liệu fixture synthetic (đủ, thiếu, trùng, failure); không phải kết quả kích hoạt model.
- Official `skills-ref` chưa chạy (không có CLI trong môi trường tạo gói). Live activation, live OpenStack và output quality evaluation: NOT RUN.

## Thay đổi từ AutoScale Cloud v1.0

Đổi bài toán sang OCR tài liệu, thêm skill `ocr-document-processing`, cập nhật endpoint/pool/monitoring/provisioning/load-test/drain. Xem `.agents/context/ocr-workload.md` và `.agents/context/zero-cost.md`. Không nhập bài học từ dự án khác. Gói này không chứa implementation, bộ cài hoặc kết quả OCR thực nghiệm. Kiểm tra migration nếu repo đã có app `/compute` hoặc pool `web-workers`: không đổi/xóa pool đang chạy tự động; lập kế hoạch và xin xác nhận.
