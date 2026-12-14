# Bootstrap validation

Dùng `cloud-init schema --config-file <user-data.yaml>` nếu release hỗ trợ, xác minh `#cloud-config` và YAML. Trong guest sau boot: `cloud-init status --long`, `journalctl -u cloud-final --no-pager`, `systemctl is-enabled <service>`, `systemctl is-active <service>`, `curl -fsS http://127.0.0.1:8000/health`, `curl -fsS http://127.0.0.1:9100/metrics` (chỉ lưu sample đã lọc). `cloud-init status --wait` có timeout ở caller; không chạy bên trong chính cloud-init hook.

Bootstrap contract: identity marker từ Nova; config app không chứa secret; service restart policy bounded; exporter listen ở interface cần thiết; port theo contracts. Image có cloud-init hỗ trợ OpenStack datasource. Để chứng minh 2a, ghi thao tác launch, image ID, thời điểm status và metrics; người demo không cài/config trong guest. Nếu Horizon launch không áp template mặc định, dùng golden image hoặc flow được kiểm chứng và ghi giới hạn. Test 2 worker khác nhau và reboot một worker (nếu được phép), không sao chép secrets từ image.

Docs: https://cloudinit.readthedocs.io/ ; https://github.com/prometheus/node_exporter ; https://cloud-images.ubuntu.com/ .

OCR image: verify Tesseract packages, `vie` and `eng`, pinned Python dependencies, bounded OCR config and systemd app readiness. Prebuild language data to avoid Internet dependency at OCR runtime; test fixture OCR after boot without manual install and check cleanup. Read `.agents/context/ocr-workload.md`. Do not copy user documents into image.
