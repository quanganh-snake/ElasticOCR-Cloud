# Monitoring runbook

- Trước reload: `promtool check config <prometheus.yml>` trong môi trường có tool đúng version. Kiểm `/api/v1/targets`, `discoveredLabels`, `labels`, `lastError`, `lastScrape` (redact credentials). OpenStack SD `role: instance` theo docs release; không giả định tag/metadata label cụ thể. Lọc project/pool; xác minh port 9100 và fixed IP được route, IPv6 address formatting nếu cần.
- Query mẫu sau khi có labels đúng:
```promql
100 * (1 - avg by (instance_id, pool) (rate(node_cpu_seconds_total{job="workers",mode="idle"}[1m])))
100 * (1 - node_memory_MemAvailable_bytes{job="workers"} / node_memory_MemTotal_bytes{job="workers"})
```
Cửa sổ 1m chỉ phù hợp khi scrape đủ dày; ví dụ 10–15s, cần ít nhất đủ samples và test thực tế. Kiểm duplicate series/CPU labels. Pool mean phải lọc đúng eligible UUID set, đối chiếu Nova và freshness. `timestamp()` trên raw metric cùng `up` và số sample/cadence hỗ trợ kiểm tra stale; không chỉ dựa trên timestamp của biểu thức đã tính. Không `or vector(0)` cho scaling metric.
- Disk: lọc filesystem giả/readonly theo mục đích; network: tránh double count loopback/virtual interface. Grafana không đưa số liệu synthetic vào evidence thực tế.
- Kiểm 2b: từ launch đến target UP và sample đầu tiên, xóa worker được phép rồi quan sát SD refresh; không chỉnh config thủ công mỗi VM.

Docs: https://prometheus.io/docs/prometheus/latest/configuration/configuration/ ; https://prometheus.io/docs/prometheus/latest/querying/functions/ ; https://grafana.com/docs/ .

OCR app metrics: use separate scrape job for :8000, same `instance_id`/pool identity as node :9100. See `.agents/context/ocr-workload.md`. Throughput from rate of successful `ocr_requests_total`; p95 via histogram_quantile over aggregated bucket rates with `le` preserved; gauge freshness before drain. No filename/text/user labels. Do not mix app series into CPU aggregation. Confirm dashboard with actual JMeter sample and no response text in telemetry.
