# Sources and provenance

- Đề bài môn học: `Project_details.pdf` do người dùng cung cấp, trang 1–2; tóm tắt ở `project-brief.md`.
- Laptop và quy trình memory: thông tin, yêu cầu người dùng trong cuộc trao đổi thiết kế bộ skills.
- Thiết kế kỹ thuật: baseline do trợ lý đề xuất và người dùng đồng ý hướng đề tài; chưa có code/runtime/incident thực nghiệm.
- Agent Skills: https://agentskills.io/specification ; https://agentskills.io/skill-creation/best-practices ; https://agentskills.io/skill-creation/optimizing-descriptions . Đã đối chiếu ba trang này khi xây gói.

## Tài liệu kỹ thuật cần đối chiếu theo phiên bản đang chạy

Các link sau là điểm bắt đầu cho agent khi triển khai, không phải chứng nhận đã thử lệnh trên laptop:

- https://docs.openstack.org/devstack/latest/ ; https://docs.openstack.org/nova/latest/ ; https://docs.openstack.org/neutron/latest/
- https://docs.openstack.org/openstacksdk/latest/ ; https://docs.openstack.org/python-openstackclient/latest/
- https://cloudinit.readthedocs.io/ ; https://cloud-images.ubuntu.com/
- https://prometheus.io/docs/prometheus/latest/configuration/configuration/ ; https://prometheus.io/docs/prometheus/latest/querying/functions/ ; https://github.com/prometheus/node_exporter
- https://grafana.com/docs/ ; https://fastapi.tiangolo.com/ ; https://docs.haproxy.org/ ; https://jmeter.apache.org/usermanual/ ; https://docs.docker.com/compose/

Khi sử dụng lại mã nguồn hoặc thư viện, bổ sung URL, phiên bản/commit, license nếu có, mục đích và phạm vi dùng vào tài liệu nguồn của Project. Không bịa citation hoặc bằng chứng chạy.

## Nguồn OCR và chi phí (đối chiếu version/license trước triển khai)

- https://tesseract-ocr.github.io/tessdoc/ ; https://github.com/tesseract-ocr/tesseract ; https://github.com/tesseract-ocr/tessdata ; https://github.com/madmaze/pytesseract
- https://docs.opencv.org/ ; https://pillow.readthedocs.io/ ; https://fastapi.tiangolo.com/tutorial/request-files/ ; https://prometheus.github.io/client_python/
- https://docs.docker.com/engine/ ; https://grafana.com/oss/grafana/ ; https://www.vmware.com/products/desktop-hypervisor/workstation-and-fusion
- Baseline OCR/zero-cost từ trao đổi người dùng; chưa thử OCR/live cloud. Agent Skills spec, best practices và description guide đã được đối chiếu lại khi cập nhật v2.0.
