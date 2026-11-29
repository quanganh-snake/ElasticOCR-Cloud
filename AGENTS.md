# AGENTS.md — ElasticOCR Cloud

## Phạm vi và nguồn sự thật

Đề tài: Xây dựng hệ thống đám mây riêng OpenStack tích hợp giám sát tài nguyên và tự động co giãn máy ảo cho dịch vụ nhận dạng ký tự quang học (OCR).

- Luôn ưu tiên yêu cầu người dùng hiện tại, đề bài gốc và trạng thái code/runtime được kiểm chứng. Đọc `.agents/context/project-brief.md` trước thay đổi ảnh hưởng phạm vi; đọc `.agents/context/architecture.md` khi thay đổi kiến trúc, và `.agents/context/contracts.md` khi thay đổi giao diện giữa module.
- Các giá trị trong context là thiết kế baseline, không phải trạng thái hệ thống đã chạy. Xem `.agents/context/environment.md` trước thao tác hạ tầng. Nếu code hoặc thực nghiệm khác baseline, báo sự khác biệt; chỉ cập nhật baseline khi quyết định đã được xác nhận. Không tự coi một giả định là bài học.
- Không tải toàn bộ skill/reference/memory. Chọn theo ý định nhiệm vụ, đọc `SKILL.md` tương ứng rồi chỉ đọc reference cần thiết. Với client không tự khám phá `.agents/skills/`, dùng bảng routing dưới đây để mở file trực tiếp.

## Routing

| Nhiệm vụ chính | Skill (`.agents/skills/<name>/SKILL.md`) |
|---|---|
| Host, ảo hóa, cài DevStack, Nova/Glance/Keystone/Horizon | `openstack-infrastructure` |
| Internet VM, Neutron, router, floating IP, SG, route | `openstack-networking` |
| Image, cloud-init, service bootstrap, VM readiness | `worker-provisioning` |
| Metrics, PromQL, Grafana, tự phát hiện VM | `resource-monitoring` |
| Quyết định scale, Nova SDK, lifecycle, backend membership | `autoscaling-controller` |
| OCR API, giao diện upload, Tesseract, tiền xử lý ảnh | `ocr-document-processing` |
| HAProxy data plane, JMeter multipart, benchmark OCR | `load-testing` |
| E2E, nghiệm thu 1a–3b, demo, báo cáo | `integration-demo-report` |
| Bảo trì bài học hoặc thực thi giao thức memory | `project-memory` |

Chỉ phối hợp nhiều skill khi nhiệm vụ thực sự qua ranh giới module; ví dụ VM mới không nhận request: kiểm tra readiness trước, rồi membership HAProxy hoặc mạng theo bằng chứng.

## GIAO THỨC BỘ NHỚ (bắt buộc trong mọi phiên làm việc dự án)

`/memory` trong hướng dẫn nghĩa là `<repo-root>/memory/`, không phải thư mục tuyệt đối của OS. Quy trình đầy đủ và template tại `.agents/context/memory-protocol.md`; skill `project-memory` dùng cho thao tác chuyên sâu. Nếu chưa có quyền đọc/ghi repo, nói rõ giới hạn; không giả vờ đã truy xuất hoặc lưu.

1. **Đầu phiên / truy xuất:** trước khi sửa code hoặc chạy lệnh thay đổi hệ thống, quét đúng dòng đầu của mọi `memory/*.md`. Chỉ mở đầy đủ bài học liên quan trực tiếp; nêu tên bài học và cách dự kiến áp dụng, hoặc ghi rõ không có bài học phù hợp. Có thể dùng `python .agents/skills/project-memory/scripts/memory_scan.py --root .`. Trước nhiệm vụ mới trong cùng phiên, quét lại nếu chủ đề thay đổi.
2. **Trong phiên / áp dụng:** dùng bài học để thay đổi kế hoạch, kiểm tra hoặc triển khai; kiểm tra điều kiện áp dụng còn đúng với runtime. Ghi nhận phát hiện mới tạm thời, không lưu log phiên tràn lan.
3. **Cuối phiên / ghi lại:** đối chiếu code, docs, lịch sử chat nếu truy cập được và memory; mỗi bài học thực sự mới, có bằng chứng và đáng để tránh tái khám phá được lưu riêng. Nếu không đủ bằng chứng hoặc không kiểm tra được nguồn quan trọng, hoãn ghi và báo lý do. Không ghi secrets, thông tin khách hàng hoặc kiến thức dự án khác.
4. **Cuối phiên / xác nhận áp dụng:** nêu bài học đã dùng và thay đổi thực tế; nếu không có, xác nhận không có. Báo file đã thêm/sửa/xóa (hoặc không có thay đổi).
5. **Hằng tuần / hợp nhất:** khi đến kỳ review, kiểm tra toàn bộ memory, gộp trùng, loại sai/lỗi thời, xác nhận số bài học và từng dòng tóm tắt. Chỉ xóa trong phạm vi memory dự án, review diff trước khi thực hiện; không xóa thay đổi chưa rõ chủ sở hữu. Mỗi tháng đánh giá tác động dựa trên các phiên có bằng chứng. Không tự tạo lịch nền nếu client không có scheduler.

## Zero-Cost & Self-Hosted First (bắt buộc)

- Chỉ dùng công nghệ mã nguồn mở hoặc miễn phí phù hợp mục đích đồ án, trên laptop hiện có. Không dùng VPS, public cloud trả phí, API OCR/AI thương mại, free trial có hạn hoặc dịch vụ yêu cầu thẻ thanh toán. Không tự mở tài khoản/gói trả phí. Dùng Docker Engine + Compose trên Ubuntu, Grafana OSS, HAProxy Community, Tesseract chạy CPU offline; kiểm tra license và nguồn chính thức trước thêm dependency. Chi phí điện/Internet/hao mòn không nằm trong cam kết 0 đồng phần mềm.
- Không gửi ảnh, văn bản OCR, credentials ra dịch vụ bên ngoài; dùng fixture tổng hợp hoặc tài liệu được phép, không ghi nội dung OCR vào log/metrics/memory. Xem `.agents/context/ocr-workload.md` khi làm app/test/provisioning và `.agents/context/zero-cost.md` khi chọn công nghệ.
- Phạm vi MVP: PNG/JPEG, tiếng Việt/Anh, web upload, TXT download; OCR đồng bộ stateless, có giới hạn input/concurrency/timeout. PDF, chữ viết tay, queue, database, GPU ngoài MVP. Không quay về workload /compute giả để chứng minh demo OCR.

## Quy tắc thực thi

- Xác định môi trường Windows host / Ubuntu cloud-host / OpenStack worker trước khi chạy lệnh; không chạy nhầm trên Windows hoặc máy khác. Kiểm tra phiên bản và endpoint thực tế trước dùng lệnh trong reference.
- Đọc/kiểm tra trước, thay đổi nhỏ, kiểm tra lại. Với thao tác có thể phá dữ liệu, reset DevStack, thay đổi Windows security/BIOS, router mặc định, quota, xóa VM ngoài scaling policy đã được phê duyệt: trình bày tác động và yêu cầu xác nhận. Không tự vô hiệu hóa bảo mật Windows.
- Secrets chỉ qua biến môi trường, credential file được bảo vệ hoặc cơ chế được nhóm duyệt; không đưa token/mật khẩu vào repo, log, báo cáo, memory. Không cấp inbound toàn mạng chỉ để làm demo.
- Không báo PASS nếu chưa quan sát thực tế. Phân biệt unit/mock test với live test. Khi không có cloud/API, tạo kế hoạch và test offline rồi ghi rõ phần chưa chạy.
- Cập nhật README/tài liệu và test khi đổi contract; lưu nguồn tham khảo cho code/thư viện dùng lại. Báo cáo không chép mã nguồn chương trình.

## Definition of done cho một nhiệm vụ

Nêu yêu cầu liên quan (1a–3b nếu có), file thay đổi, kiểm tra đã chạy và kết quả thực tế, rủi ro/giả định còn mở, trạng thái memory. Không đánh dấu hoàn thành toàn Project khi chỉ hoàn thành một module.
