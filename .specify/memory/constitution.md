# ElasticOCR Cloud Constitution

## Core Principles

### I. Nghiệm thu trên hạ tầng thật
Mọi khẳng định về co giãn tài nguyên MUST được kiểm chứng trên OpenStack chạy KVM lồng trong
Ubuntu AMD64. Nova MUST tạo VM thật; Neutron MUST cấp mạng và đường ra; Horizon và OpenStack
API MUST điều khiển cùng một trạng thái hạ tầng. Mock chỉ được dùng cho unit test, không được dùng
làm bằng chứng nghiệm thu. Lý do: mục tiêu của dự án là chứng minh hệ thống cloud riêng, không chỉ
chứng minh logic ứng dụng.

### II. Tự động hóa có thể tái lập
Việc cài OCR worker, node exporter, dịch vụ hệ thống và cấu hình mạng MUST được thực hiện bằng
cloud-init, image hoặc script được quản lý phiên bản. Không được yêu cầu đăng nhập thủ công vào
worker mới. Mọi phiên bản image, DevStack, package và checksum MUST được ghi lại. Lý do: worker
phải có thể bị tạo và thu hồi mà không làm thay đổi hành vi của hệ thống.

### III. An toàn dữ liệu và bí mật
Credential, private key, token, tài liệu người dùng và output OCR chứa dữ liệu thật MUST NOT được
commit. Worker MUST được coi là tài nguyên tạm thời; dữ liệu bền vững không được phụ thuộc vào
worker. Security group MUST chỉ mở các cổng cần thiết từ nguồn lab xác định. Controller MUST dùng
quyền project tối thiểu và chỉ được xóa VM thuộc pool do nó quản lý. Lý do: scale-in và việc chia sẻ
repository không được làm rò rỉ hoặc phá hủy dữ liệu ngoài phạm vi.

### IV. Quan sát được trước khi tự động co giãn
Mọi worker MUST có health check, metrics CPU/RAM, trạng thái request đang xử lý và định danh
instance. Prometheus discovery MUST tự phát hiện worker; HAProxy MUST chỉ đưa worker READY vào
backend. Mỗi quyết định scale MUST có log cấu trúc gồm metric, cửa sổ thời gian, ngưỡng, cooldown,
operation ID và kết quả reconcile. Lý do: không thể chứng minh hoặc vận hành autoscaling nếu không
truy nguyên được nguyên nhân và hiệu ứng.

### V. Kiểm thử theo cổng chất lượng
Mỗi giai đoạn MUST có điều kiện PASS độc lập. Unit test MUST bao phủ policy và ownership guard;
integration test MUST bao phủ OCR API, cloud-init, discovery, HAProxy và OpenStack lifecycle;
smoke test MUST chạy qua Floating IP/proxy thực. Benchmark MUST dùng cùng dataset và load profile
cho fixed và elastic mode, ghi offered load, throughput, p95 và error rate. Không được tạo số liệu
giả. Lý do: kết quả chỉ có giá trị khi tái lập và so sánh công bằng.

## Technical and Security Constraints

- Profile nghiệm thu là `lab-amd64`: Windows 10 Pro, VMware Workstation, Ubuntu Server 24.04
  AMD64 và DevStack `stable/2025.2` đã ghim commit.
- MVP MUST dùng dịch vụ native, OpenStack SDK, FastAPI/Tesseract, Prometheus, Grafana và HAProxy;
  thêm queue, Swift, database hoặc Kubernetes chỉ khi yêu cầu cốt lõi đã PASS và có lý do đo được.
- HTTPS từ nested worker MUST đi qua proxy `http://172.24.4.1:8888` cho tới khi đường MTU/NAT được
  thay thế bằng giải pháp đã kiểm chứng; cloud-init và apt MUST cấu hình proxy nhất quán.
- API OCR MUST giới hạn loại file, kích thước, concurrency và timeout; file tạm MUST được xóa sau
  request. Health endpoint không được thực hiện OCR nặng.
- Pool khởi đầu 1 worker, tối đa 3 trong ngân sách lab. Scale-in MUST drain, xác minh inflight bằng
  0 và chỉ xóa UUID có tag/metadata ownership hợp lệ.

## Delivery Workflow and Quality Gates

1. Mỗi thay đổi bắt đầu bằng spec có acceptance scenario đo được, sau đó plan, tasks và phân tích
   nhất quán trước implementation.
2. Mỗi task MUST nêu file đích và kiểm thử liên quan. Thay đổi hạ tầng MUST có rollback hoặc cách
   khôi phục an toàn.
3. Trước khi hợp nhất, MUST chạy unit test, lint, secret scan và các smoke/integration test phù hợp
   với phạm vi. Thất bại không được bỏ qua để tiếp tục giai đoạn sau.
4. Bản demo MUST lưu manifest phiên bản, UUID tài nguyên, log scaling đã lọc bí mật, JMeter JTL và
   dashboard/số liệu thật. Tài liệu vận hành MUST khớp với cấu hình đã triển khai.
5. Mọi ngoại lệ đối với constitution MUST được ghi trong plan với lý do, rủi ro, người chấp thuận
   và thời hạn loại bỏ.

## Governance

Constitution này ưu tiên hơn các thói quen hoặc hướng dẫn mâu thuẫn trong dự án. Sửa đổi MUST có
mô tả thay đổi, ảnh hưởng tới template/spec đang dùng và kế hoạch chuyển đổi nếu phá vỡ quy trình.
Phiên bản tuân theo semantic versioning: MAJOR cho thay đổi không tương thích hoặc bỏ nguyên tắc;
MINOR cho nguyên tắc/phần mới hoặc mở rộng đáng kể; PATCH cho làm rõ không đổi nghĩa. Mỗi spec,
plan và review MUST kiểm tra tuân thủ các nguyên tắc trên. Runbook
`Huong-dan-trien-khai-ElasticOCR-Cloud-Windows.md` là hướng dẫn vận hành; khi khác với trạng thái
đã kiểm chứng, manifest và bằng chứng chạy thực tế MUST được cập nhật trước khi tuyên bố PASS.

**Version**: 1.0.0 | **Ratified**: 2026-12-13 | **Last Amended**: 2026-12-13
