# OCR workload — contract đề xuất, chưa triển khai

MVP: ảnh PNG/JPEG in rõ, tiếng Việt (`vie`) và Anh (`eng`), web HTML/CSS/JS upload, hiển thị text dưới dạng text an toàn, download UTF-8 TXT. Không PDF, chữ viết tay, bảng biểu nâng cao, database, queue, huấn luyện hoặc GPU. Stateless synchronous: mỗi request độc lập, file tạm được dọn dù lỗi; không lưu ảnh/text lâu dài.

## HTTP contract

- FastAPI :8000; HAProxy :8080. `GET /` UI; `GET /health` 200 khi service và engine/language sẵn sàng (check nhẹ/cached, không chạy OCR mỗi probe); `GET /instance` trả worker identity; `GET /metrics` nội bộ.
- `POST /api/ocr`: multipart `file` (PNG/JPEG), `language` mặc định `vie`, chỉ `vie`/`eng`. Success 200 JSON: `status: success`, `worker`, `language`, `processing_time_ms` (OCR pipeline elapsed), `text`. Worker là hostname hiển thị, dùng UUID cho quản lý cloud. UI escape text, không innerHTML.
- Proposed limits: 5 MiB upload, 12 megapixels sau decode, 1 OCR concurrent/worker, 30s engine deadline; điều chỉnh sau pilot và đồng bộ proxy/app/JMeter. Đọc upload theo chunk với giới hạn, kiểm magic/decode và pixel limit trước cấp phát lớn; không tin filename/MIME, không dùng tên file người dùng làm path. Không chấp nhận remote URL. 400/415 input sai, 413 vượt limit, 429 bận (bounded/no unbounded queue), 504 OCR timeout, 503 engine not ready; lỗi JSON không chứa nội dung/đường dẫn nhạy cảm. FastAPI validation có thể trả 422; document nhất quán. HAProxy/JMeter timeout lớn hơn deadline + overhead đã đo.
- Dùng Tesseract CPU qua PyTesseract với timeout; process cancellation/cleanup được test. `OMP_THREAD_LIMIT=1` là baseline cần đo. Tiền xử lý Pillow/OpenCV (grayscale, threshold tùy fixture) không bắt buộc mọi ảnh; kiểm chất lượng trên fixture tiếng Việt/Anh. Không giả lập bằng sleep hoặc tính số nguyên tố.

## Metrics contract (tên đề xuất)

- `ocr_requests_total{outcome}` counter; outcome tập hữu hạn: success, invalid, busy, timeout, error. Đếm mỗi request một lần; 429/error theo contract. `ocr_request_duration_seconds` histogram end-to-end app; `ocr_processing_duration_seconds` histogram cho pipeline thực sự chạy; `ocr_inflight_requests` gauge chỉ các OCR đã nhận và chưa kết thúc (finally decrement, single process hoặc aggregate chính xác). Không label nội dung, file, user, request ID. Prometheus scrape app :8000 và exporter :9100 thành job riêng; identity thống nhất instance_id/pool. CPU policy chỉ lấy node metrics.
- Drain: HAProxy ngừng dispatch, kiểm active sessions và inflight=0 qua nguồn đủ mới, có guard tránh race/persistent connection; nếu không xác minh hoặc timeout, không xóa VM. Có thể dùng endpoint trạng thái nội bộ riêng nếu metrics scrape không đủ freshness, phải cập nhật contract. Đo worker mới nhận OCR thật.

## Evidence

Fixture tổng hợp hoặc có quyền sử dụng, không PII; manifest SHA256, language, expected text hoặc normalized matching. Pilot tải và giới hạn host. A fixed 1 VM vs B autoscale 1–3 VM: cùng arrival schedule, corpus, thời lượng, seed, warmup và host; ghi actual offered/completed throughput, p95, errors/429, CPU/RAM host+guest, instance events và drain; closed-loop JMeter có thể đổi offered rate theo latency nên ghi rõ hoặc dùng profile arrival-rate khả thi. Không khẳng định tăng tuyến tính, không dùng dữ liệu giả làm kết quả.
