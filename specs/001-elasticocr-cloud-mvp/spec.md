# Feature Specification: Hoàn thiện ElasticOCR Cloud MVP

**Feature Branch**: `001-elasticocr-cloud-mvp`

**Created**: 2026-12-13

**Status**: Draft

**Input**: User description: "Tiếp tục từ nền tảng VM/OpenStack đã hoạt động để hoàn thiện dịch vụ OCR, giám sát, cân bằng tải, tự động co giãn và bộ bằng chứng nghiệm thu."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Cung cấp OCR tự động trên worker (Priority: P1)

Người vận hành tạo một worker từ mẫu chuẩn mà không đăng nhập thủ công. Khi worker sẵn sàng,
người dùng gửi một ảnh tài liệu và nhận kết quả văn bản cùng trạng thái xử lý có thể truy nguyên.

**Why this priority**: Đây là giá trị nghiệp vụ cốt lõi và là tiền đề cho giám sát, cân bằng tải và
co giãn.

**Independent Test**: Tạo một worker mới từ trạng thái không có worker, chờ worker báo sẵn sàng,
gửi fixture OCR đã biết và đối chiếu nội dung đầu ra; không thực hiện thao tác cài đặt trong worker.

**Acceptance Scenarios**:

1. **Given** nền tảng cloud và mẫu worker hợp lệ, **When** người vận hành yêu cầu một worker,
   **Then** worker tự cài dịch vụ, tự khởi động và báo sẵn sàng mà không cần đăng nhập thủ công.
2. **Given** có một worker sẵn sàng, **When** người dùng gửi ảnh PNG hoặc JPEG hợp lệ,
   **Then** hệ thống trả kết quả OCR thành công và định danh worker đã xử lý.
3. **Given** file sai loại, quá kích thước hoặc yêu cầu vượt giới hạn đồng thời, **When** người dùng
   gửi yêu cầu, **Then** hệ thống từ chối rõ ràng, không treo dịch vụ và không để lại file tạm.

---

### User Story 2 - Quan sát và phân phối tải (Priority: P2)

Người vận hành xem được sức khỏe, CPU, RAM và số request đang xử lý của mọi worker; người dùng chỉ
gọi một đầu vào ổn định trong khi yêu cầu được phân phối tới các worker đang sẵn sàng.

**Why this priority**: Autoscaling chỉ an toàn khi trạng thái worker và tải có thể quan sát được,
đồng thời worker lỗi không được nhận request mới.

**Independent Test**: Khởi tạo hai worker, gửi chuỗi request qua một endpoint chung, xác nhận cả hai
worker nhận tải, metric được thu tự động và worker không khỏe bị loại khỏi phân phối.

**Acceptance Scenarios**:

1. **Given** một worker mới vừa sẵn sàng, **When** hệ thống khám phá tài nguyên chạy,
   **Then** worker xuất hiện trong giám sát và nhóm phục vụ mà không sửa danh sách đích thủ công.
2. **Given** một worker không vượt qua health check, **When** người dùng gửi request mới,
   **Then** request không được chuyển tới worker đó và các worker khỏe tiếp tục phục vụ.

---

### User Story 3 - Co giãn an toàn theo tải (Priority: P3)

Người vận hành bật chế độ elastic để hệ thống tự tăng số worker khi tải cao kéo dài và giảm số
worker khi tải thấp kéo dài, trong giới hạn tài nguyên đã định.

**Why this priority**: Đây là mục tiêu chính của đề tài nhưng phụ thuộc trực tiếp vào dịch vụ OCR,
giám sát và phân phối tải đã hoạt động.

**Independent Test**: Bắt đầu với một worker, tạo tải đủ điều kiện, quan sát scale-out; sau đó giảm
tải, quan sát drain và scale-in, đồng thời xác nhận OCR vẫn phục vụ xuyên suốt.

**Acceptance Scenarios**:

1. **Given** tải vượt ngưỡng trong toàn bộ cửa sổ đánh giá và chưa trong cooldown, **When** bộ điều
   khiển reconcile, **Then** nó tạo không quá một worker cho chu kỳ và không vượt giới hạn tối đa.
2. **Given** tải dưới ngưỡng trong toàn bộ cửa sổ đánh giá, **When** một worker thuộc pool không còn
   request đang xử lý, **Then** worker được drain rồi thu hồi mà không xuống dưới giới hạn tối thiểu.
3. **Given** lời gọi cloud bị timeout hoặc bộ điều khiển khởi động lại, **When** reconcile tiếp theo
   chạy, **Then** hệ thống đối chiếu trạng thái thật và không tạo hoặc xóa trùng tài nguyên.

---

### User Story 4 - Nghiệm thu bằng dữ liệu tái lập (Priority: P4)

Nhóm dự án chạy cùng một workload ở chế độ cố định và elastic, sau đó lưu bằng chứng đủ để giảng
viên hoặc thành viên khác kiểm tra lại kết quả.

**Why this priority**: Dự án chỉ hoàn tất khi hiệu quả và giới hạn được chứng minh bằng dữ liệu
thật, không phải bằng kịch bản hoặc số liệu giả.

**Independent Test**: Chạy hai thí nghiệm với cùng dataset và profile tải, tạo báo cáo chứa raw
result, metric, sự kiện scale và manifest phiên bản mà không chứa bí mật hoặc dữ liệu nhạy cảm.

**Acceptance Scenarios**:

1. **Given** fixture và profile tải đã khóa, **When** chạy fixed rồi elastic mode,
   **Then** báo cáo có offered load, throughput, p95, error rate, tài nguyên và timeline scaling.
2. **Given** một người đánh giá có runbook và artifact, **When** họ kiểm tra manifest,
   **Then** họ xác định được đúng phiên bản, image, cấu hình và điều kiện PASS/FAIL của từng giai đoạn.

### User Story 5 - Xem trước OCR và trình diễn tải qua trình duyệt (Priority: P4)

Người dùng mở trang demo trên endpoint chung của lab, tải ảnh PNG/JPEG và xem văn bản,
định danh worker, thời gian xử lý hoặc lỗi thực tế. Người vận hành chạy cùng bộ ảnh
kích thước lớn hợp lệ từ nhiều client, quan sát số VM thay đổi cùng bằng chứng tải.

**Independent Test**: Mở trang qua endpoint chung, gửi ảnh hợp lệ và ảnh vượt giới hạn;
chạy tải từ nhiều client với cùng fixture/checksum, đối chiếu kết quả OCR, số worker
trong inventory và sự kiện scale với số liệu thu thập thực.

**Acceptance Scenarios**:

1. **Given** endpoint chung có worker READY, **When** người dùng tải ảnh hợp lệ trên trang,
   **Then** trang hiển thị đúng kết quả OCR và worker xử lý, không giữ ảnh ở phía server.
2. **Given** ảnh vượt giới hạn hoặc không hợp lệ, **When** người dùng gửi ảnh,
   **Then** trang hiện lỗi rõ ràng và không tuyên bố thành công.
3. **Given** nhiều client gửi ảnh lớn hợp lệ đủ lâu để vượt cửa sổ policy,
   **When** chế độ elastic được bật, **Then** inventory VM và endpoint chung chứng minh
   scale-out rồi scale-in, không vượt giới hạn pool và không nhận request ở worker chưa READY.

---

### Edge Cases

- Worker ACTIVE nhưng dịch vụ OCR hoặc agent giám sát chưa READY.
- Tải cao do một request lỗi hoặc fixture quá lớn thay vì do nhu cầu hợp lệ.
- Metric thiếu, cũ hoặc chỉ thu được từ một phần worker trong cửa sổ đánh giá.
- Đạt quota, hết RAM/disk, image không tải được hoặc cloud API trả lỗi không xác định.
- Worker đang xử lý tài liệu khi điều kiện scale-in xuất hiện.
- Bộ điều khiển mất kết nối sau khi gửi lệnh tạo/xóa nhưng trước khi nhận phản hồi.
- Có VM cùng project nhưng không thuộc pool ElasticOCR.
- Đầu vào chứa file rỗng, file giả mạo MIME, ảnh hỏng hoặc văn bản không hỗ trợ ngôn ngữ.
- Một worker lỗi giữa lúc benchmark; hệ thống phải ghi nhận lỗi thay vì che giấu khỏi kết quả.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống MUST tạo worker từ một mẫu được quản lý phiên bản và hoàn tất cấu hình mà
  không cần đăng nhập thủ công.
- **FR-002**: Mỗi worker MUST cung cấp OCR cho PNG/JPEG, health, readiness, định danh instance và
  số request đang xử lý.
- **FR-003**: Hệ thống MUST giới hạn loại file, kích thước file, số request đồng thời và thời gian xử
  lý; lỗi MUST có mã và thông điệp nhất quán.
- **FR-004**: File đầu vào và file tạm MUST được xóa sau khi request kết thúc, kể cả khi lỗi.
- **FR-005**: Worker mới MUST tự động xuất hiện trong hệ thống giám sát và nhóm phân phối tải sau
  khi READY, không cần sửa danh sách tĩnh.
- **FR-006**: Hệ thống MUST thu thập CPU, RAM, health, readiness, inflight request và định danh cho
  tất cả worker thuộc pool.
- **FR-007**: Endpoint phục vụ chung MUST chỉ phân phối request tới worker READY và tự loại worker
  không khỏe.
- **FR-008**: Bộ điều khiển MUST hỗ trợ chế độ quan sát không mutation và chế độ elastic có mutation.
- **FR-009**: Scale-out MUST dựa trên metric đủ mới, đủ coverage, vượt ngưỡng trong toàn bộ cửa sổ
  và hết cooldown.
- **FR-010**: Scale-in MUST dựa trên tải thấp kéo dài, hết cooldown, worker thuộc đúng pool, đã drain
  và có inflight bằng 0.
- **FR-011**: Số worker MUST luôn nằm trong khoảng cấu hình; mỗi chu kỳ chỉ được thay đổi một worker.
- **FR-012**: Mọi tài nguyên do bộ điều khiển quản lý MUST có định danh ownership và operation ID;
  tài nguyên ngoài pool MUST không bị sửa hoặc xóa.
- **FR-013**: Bộ điều khiển MUST reconcile trạng thái thật sau timeout, restart hoặc thao tác dở dang
  trước khi retry mutation.
- **FR-014**: Mọi quyết định scale MUST ghi metric đầu vào, điều kiện policy, hành động, UUID tài
  nguyên, thời gian và kết quả mà không ghi bí mật.
- **FR-015**: Hệ thống MUST cung cấp smoke test tự động cho worker, OCR endpoint, discovery, phân
  phối tải và vòng đời scale.
- **FR-016**: Bộ benchmark MUST dùng fixture không nhạy cảm, tham số hóa đường dẫn và tải, đồng thời
  xem 429, timeout và 5xx là thất bại.
- **FR-017**: Chế độ fixed và elastic MUST dùng cùng dataset, cấu hình OCR, giới hạn request và load
  profile để có thể so sánh.
- **FR-018**: Manifest nghiệm thu MUST ghi phiên bản nguồn, image/checksum, cấu hình giới hạn pool,
  ngưỡng policy và môi trường chạy.
- **FR-019**: Runbook MUST mô tả khởi động, smoke test, benchmark, dừng an toàn, rollback và xử lý các
  lỗi thường gặp theo trạng thái triển khai thật.
- **FR-020**: Trang demo trên cùng endpoint OCR MUST cho phép tải PNG/JPEG, hiển thị kết quả,
  định danh worker, thời gian xử lý và lỗi thật; MUST không trình bày metric/VM mô phỏng như dữ liệu thật.
- **FR-021**: Bộ tạo tải MUST hỗ trợ nhiều client, ảnh lớn trong giới hạn cấu hình,
  đường dẫn fixture và tải tham số hóa; MUST phân biệt file vượt giới hạn với tải hợp lệ.
- **FR-022**: Vị trí truy cập demo MUST được ghi trong runbook theo địa chỉ lab thực tế;
  không công bố địa chỉ Internet hoặc tuyên bố scale thành công khi chưa có bằng chứng VM.
- **FR-023**: Khi OCR ảnh hợp lệ ≥1 MiB thành công, trang demo MUST hiển thị timeline Nova
  1→2→1 từ backend mô phỏng cô lập; mọi trạng thái và lời gọi MUST được gắn nhãn
  SIMULATED/DEMO ONLY, không liên lạc OpenStack và không dùng làm bằng chứng Gate D/F.

### Key Entities

- **OCR Request**: Tài liệu đầu vào, ngôn ngữ, thời điểm, trạng thái, kết quả, lỗi và worker xử lý.
- **Worker**: Instance thuộc pool, định danh cloud, địa chỉ, trạng thái lifecycle, health, readiness,
  inflight và metric tài nguyên.
- **Worker Pool**: Tập worker được quản lý với min/max, ownership marker và đầu vào phục vụ chung.
- **Scaling Policy**: Ngưỡng cao/thấp, cửa sổ, cooldown, yêu cầu freshness/coverage và giới hạn bước.
- **Scaling Operation**: Operation ID, quyết định, worker mục tiêu, thời gian, kết quả và lỗi.
- **Experiment Run**: Mode, dataset, load profile, manifest phiên bản, raw results và số liệu tổng hợp.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Một worker mới chuyển từ yêu cầu tạo sang nhận OCR hợp lệ mà không cần thao tác thủ
  công trong VM; 3 lần tạo liên tiếp đều thành công.
- **SC-002**: 100% worker READY xuất hiện trong giám sát và nhóm phục vụ trong vòng 60 giây; worker
  không khỏe ngừng nhận request mới trong vòng 15 giây.
- **SC-003**: Bộ fixture chuẩn đạt ít nhất 95% request thành công ở pilot load; không còn file tạm
  của request sau 60 giây kể từ khi hoàn tất.
- **SC-004**: Tải cao kéo dài đủ cửa sổ tạo thêm một worker, tải thấp kéo dài đủ cửa sổ thu hồi một
  worker, không vượt min/max và không làm mất request đang xử lý.
- **SC-005**: Sau một timeout giả lập hoặc restart controller, vòng reconcile kế tiếp không tạo/xóa
  trùng và không tác động VM ngoài pool.
- **SC-006**: Trong demo scale-out và scale-in, endpoint OCR chung vẫn trả kết quả hợp lệ và toàn bộ
  lỗi 429/timeout/5xx được phản ánh trong kết quả test.
- **SC-007**: Báo cáo fixed-vs-elastic chứa đủ offered load, completed throughput, p95, error rate,
  CPU/RAM, số worker và provisioning timeline cho 100% lượt chạy được công bố.
- **SC-008**: Một thành viên khác có thể chạy lại smoke test từ runbook trong 30 phút sau khi lab
  đã boot, không cần bí mật nằm trong repository và không cần sửa worker thủ công.
- **SC-009**: Một người dùng mở trang demo qua endpoint chung, gửi ảnh hợp lệ và nhìn thấy
  văn bản cùng worker ID; ảnh sai loại/quá giới hạn hiện lỗi thay vì kết quả giả.
- **SC-010**: Một lượt thử tải từ ít nhất hai client lưu raw results và inventory trước/sau,
  chứng minh 1→2→1 VM khi điều kiện policy đạt; nếu hạ tầng chưa sẵn sàng, gate được ghi FAIL
  thay vì coi mô phỏng là nghiệm thu.
- **SC-011**: Với ảnh OCR hợp lệ ≥1 MiB trong giới hạn upload, panel mô phỏng hiển thị
  create → READY → drain/delete → absent và 1→2→1; ảnh nhỏ hoặc OCR lỗi không
  khởi tạo timeline. OCR vẫn chạy trên worker gốc, không nhận nhầm VM giả là VM Nova thật.

## Assumptions

- Nền tảng VMware/Ubuntu/OpenStack, image AMD64, mạng private/public, keypair và security group hiện
  có đã vượt qua smoke test; feature này bắt đầu từ trạng thái đó.
- MVP xử lý đồng bộ ảnh PNG/JPEG không nhạy cảm và trả JSON/TXT; PDF nhiều trang, lưu trữ lâu dài,
  hàng đợi và GPU nằm ngoài phạm vi feature đầu tiên.
- Pool mặc định có tối thiểu 1 và tối đa 3 worker; giá trị ngưỡng cuối cùng được khóa sau pilot nhưng
  phải nhất quán giữa code, config và báo cáo.
- Đường HTTPS từ worker sử dụng proxy nội bộ đã kiểm chứng cho đến khi có giải pháp mạng thay thế.
- Monitoring theo mô hình pull được chấp nhận cho tiêu chí agent tự động; nếu yêu cầu môn học thay
  đổi, spec phải được sửa trước khi triển khai.
- Source application chưa tồn tại khi lập plan ban đầu; implementation tạo code và tests theo
  plan, không coi các đoạn mẫu trong runbook là code production.
- Demo chỉ phục vụ trong mạng lab theo mặc định; URL công khai cần DNS, TLS, xác thực và
  đường mạng được cung cấp riêng, không được suy ra từ bind loopback.
