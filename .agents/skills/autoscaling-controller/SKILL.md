---
name: autoscaling-controller
description: 'Use this skill when implementing, reviewing, or debugging ElasticOCR Cloud automatic scale out/in by VM count: CPU thresholds and duration, min/max/cooldown, missing metrics, OpenStack SDK create/delete, operation concurrency, reconciliation, and HAProxy backend membership or safe drain of in-flight OCR. Trigger for VM không tự tăng/giảm, duplicate VM, repeated scale actions, or a worker created but not registered for traffic. Do not use for generating load, provisioning guest services, or building Grafana charts alone.'
---


# Auto Scaling controller

1. Đọc `.agents/context/contracts.md`; xác nhận pool, policy, lifecycle API và LB contract từ code/runtime. Đọc [state machine](references/runbook.md) trước khi sửa mutation; dùng [policy mẫu](assets/policy.example.yaml) khi cần config khởi đầu (không phải config live).
2. Tách policy thuần (snapshot -> decision/reason) khỏi SDK/metrics/LB adapters. Kiểm tra project + metadata marker bằng UUID, không scale VM ngoài pool. Count cả BUILD/deleting; giới hạn min/max dựa trên state reconcile.
3. Chỉ quyết định khi đủ metrics mới cho toàn tập ready, không có mutation đang chạy, cooldown hết. Ngưỡng inclusive và thời gian duy trì liên tục; reset timer khi mất sample hoặc điều kiện không còn đúng. Chống concurrent controller bằng single-writer/lock được kiểm chứng; lưu trạng thái hoặc reconcile restart.
4. Out: create qua SDK -> chờ ACTIVE, health, metrics -> đăng ký HAProxy -> xác nhận traffic. In: chọn VM managed, kiểm min -> drain -> xác nhận không còn active session và OCR in-flight=0 từ nguồn mới, chặn race; HOLD/rollback nếu không xác minh được -> delete SDK -> xác nhận absent, dọn target/backend. Timeout/unknown: reconcile trước retry, không mutate mù.
5. Test pure policy, mock adapters, failure/restart/concurrency, rồi dry-run trên live snapshot; chỉ enable mutation khi được phép. Ghi decisions có reason, UUID, timestamp, coverage, outcome. Chứng minh 3b qua Nova API và timeline, không sửa count giả.

## Gotchas
- Missing CPU không phải 0%; không scale-in vì scrape fail.
- Cooldown tính sau operation hoàn tất; không tạo liên tiếp trong BUILD.
- Runtime HAProxy changes có thể mất sau reload; reconcile desired state theo Nova, persist/config sync phù hợp.
- Không xóa VM theo tên, không xóa ngoài pool; fail closed khi ownership/metrics/drain không rõ.
