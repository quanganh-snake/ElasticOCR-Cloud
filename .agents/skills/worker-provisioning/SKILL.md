---
name: worker-provisioning
description: 'Use this skill when making OpenStack workers automatically ready at launch: build or verify cloud images, cloud-init/user-data, install and start Node Exporter, FastAPI and local Tesseract with vie/eng language data, ensure repeatable boot and readiness, or diagnose cloud-init/systemd/bootstrap failures (VM mới chưa có agent, cài tự động). Trigger for zero-touch setup from Horizon or the scaling controller. Do not use for Prometheus scrape/PromQL after the exporter is healthy, or Nova scheduling failures.'
---


# Worker provisioning

1. Đọc `.agents/context/contracts.md` và `project-brief.md`, xác định image/cloud-init version và luồng tạo VM (Horizon, CLI, controller). Ưu tiên image chuẩn có agent preinstall tự start, hoặc launch template tự áp dụng user-data; không yêu cầu paste script mỗi VM.
2. Xây bootstrap idempotent: pin versions, package availability, non-root OCR app service, Tesseract executable + vie/eng traineddata, exporter service; ghi log, exit status rõ, không nhúng credential. Tách readiness khỏi trạng thái Nova.
3. Tạo/sửa template theo [runbook](references/runbook.md); validate YAML/cloud-init schema và systemd units trên môi trường phù hợp trước live launch. Đảm bảo lỗi bootstrap không bị nuốt.
4. Boot VM mới thuộc pool từ đúng template; không SSH cài tay để cứu demo. Dùng SSH/console chỉ để quan sát lỗi. Kiểm tra `tesseract --version`, `tesseract --list-langs`, một OCR fixture được phép, app `/health`, Node Exporter `/metrics`, cloud-init status, service enabled/active; reboot thử nếu được phép.
5. Bàn giao UUID, image/version, thời gian readiness, output redacted cho monitoring/controller. Nếu boot lỗi trước cloud-init, chuyển infrastructure; nếu exporter healthy nhưng unreachable, kiểm networking.

## Gotchas
- cloud-init thường chạy per-instance, không phải mỗi reboot; service cần tự start.
- Image clone không được chứa machine identity/credential cũ; cloud-init clean theo docs trước tạo image, không chạy trên worker live tùy tiện.
- Internet/package repository gián đoạn làm bootstrap fail; cân nhắc image prebuilt và checksum để demo lặp lại.
- Nova ACTIVE không phải worker ready; không add vào HAProxy sớm.
