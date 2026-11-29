---
name: resource-monitoring
description: Use this skill when making resource metrics appear automatically for new OpenStack workers or diagnosing Prometheus, Node Exporter, OpenStack service discovery, Grafana and OCR application metrics, scrape targets, PromQL, CPU/RAM/disk/network charts, missing or stale samples (giám sát, target DOWN, VM mới không hiện dashboard). Trigger for measuring worker/pool utilization used by autoscaling. Do not use for installing the guest agent itself, generating traffic, or deciding/performing VM scaling.
---


# Resource monitoring

1. Đọc `.agents/context/contracts.md` và `project-brief.md` (2a/2b). Xác định metric, pool, exporter readiness, monitoring location, release.
2. Ưu tiên Prometheus OpenStack SD; dùng metadata có thật từ target discovery để lọc đúng project/pool. Nếu marker không được expose, chọn dedicated project hoặc file_sd tự sinh từ API; không static IP từng VM. Xem [runbook](references/runbook.md) cho kiểm chứng và PromQL.
3. Validate config (`promtool check config` với version tương ứng); reload an toàn. Xác minh routes/SG từ Prometheus. Không lộ exporter ra Internet. Test VM mới tự xuất hiện và VM xóa tự biến mất.
4. Chuẩn hóa identity `instance_id`, pool label, job; kiểm trùng target. Tính CPU theo từng VM rồi aggregate trên tập đủ điều kiện. Báo coverage/freshness, không biến mất dữ liệu thành 0; hợp đồng readiness/eligibility với controller.
5. Grafana: dashboard OCR throughput, p95, error rate, in-flight, CPU/RAM/disk/network, pool và instance variables, số worker và trạng thái; tách query count từ Nova nếu cần authoritative count. Căn giờ UTC, units, window; chứng minh tự động bằng live evidence.

## Gotchas
- Prometheus pull, không phải agent push; đề bài gợi ý Prometheus nhưng cần xác nhận cách chấm 2b nếu yêu cầu push literal.
- `up=1` không bảo đảm CPU sample đầy đủ; kiểm metric age và count.
- `rate` cần đủ sample, counter reset xử lý bằng rate; không dùng raw counter làm CPU percent.
- Dashboard không phải nguồn quyết định scaling; controller dùng API + coverage.
