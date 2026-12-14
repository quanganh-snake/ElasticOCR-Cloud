# Data Model: ElasticOCR Cloud MVP

## OCRRequest

| Trường | Kiểu logic | Quy tắc |
|---|---|---|
| request_id | UUID | Sinh ở ingress, không tái sử dụng |
| filename | string | Chỉ tên an toàn, không chứa path |
| content_type | enum | `image/png` hoặc `image/jpeg` |
| size_bytes | integer | >0 và không vượt giới hạn cấu hình |
| language | string | Danh sách cho phép, mặc định theo cấu hình |
| received_at/completed_at | timestamp | UTC, completed >= received |
| status | enum | `accepted`, `processing`, `succeeded`, `rejected`, `failed`, `timed_out` |
| worker_id | string | Instance ID xử lý request |
| text | string/null | Chỉ có khi succeeded |
| error_code | string/null | Bắt buộc cho rejected/failed/timed_out |

Chuyển trạng thái: `accepted → processing → succeeded|failed|timed_out`; request không hợp lệ đi
thẳng `rejected`. File tạm phải bị xóa ở mọi trạng thái kết thúc.

## Worker

| Trường | Kiểu logic | Quy tắc |
|---|---|---|
| instance_id | UUID | Khóa theo inventory cloud |
| name/address | string | Address chỉ dùng sau khi route và health PASS |
| ownership | object | project ID, pool ID, managed tag bắt buộc cho mutation |
| lifecycle | enum | `building`, `active`, `draining`, `deleting`, `error` |
| readiness | enum | `unknown`, `not_ready`, `ready`, `unhealthy` |
| inflight | integer | >=0, metric phải mới trước scale-in |
| cpu_percent/ram_percent | number | 0..100, có timestamp |
| created_at/ready_at | timestamp | Dùng đo provisioning time |

`active + ready` mới được enable trong HAProxy. `draining` phải disable backend trước, sau đó chờ
`inflight=0`; chỉ worker có ownership hợp lệ mới chuyển `deleting`.

## WorkerPool

| Trường | Kiểu logic | Quy tắc |
|---|---|---|
| pool_id | string | Ổn định, gắn vào metadata mọi worker |
| min_workers/max_workers | integer | `1 <= min <= max <= 3` trong profile lab |
| desired/current/ready | integer | Không vượt min/max; current lấy từ inventory thật |
| image/flavor/network/security_group/key | ref | Phải resolve đúng một tài nguyên đã kiểm chứng |
| proxy_url | URI | Không chứa credential |

## ScalingPolicy

| Trường | Kiểu logic | Quy tắc |
|---|---|---|
| high_threshold/low_threshold | percent | `0 <= low < high <= 100` |
| high_window/low_window | duration | Dương; low window >= high window |
| cooldown | duration | Dương, áp dụng sau mutation thành công |
| metric_max_age | duration | Sample cũ hơn bị loại |
| min_coverage | ratio | 0..1; không mutation nếu thiếu coverage |
| mutation_enabled | boolean | `false` là observe-only |

## ScalingOperation

| Trường | Kiểu logic | Quy tắc |
|---|---|---|
| operation_id | UUID | Gắn vào log và resource metadata |
| action | enum | `scale_out`, `scale_in`, `noop`, `blocked` |
| reason | string | Bao gồm snapshot policy/metric, không chứa secret |
| target_instance_id | UUID/null | Bắt buộc khi scale-in; cập nhật sau create khi scale-out |
| state | enum | `planned`, `submitted`, `observed`, `completed`, `failed`, `ambiguous` |
| timestamps | object | UTC cho planned/submitted/completed |

`ambiguous` bắt buộc reconcile inventory trước khi retry. Cùng operation không được tạo hơn một
worker hoặc xóa hơn một worker.

## ExperimentRun

| Trường | Kiểu logic | Quy tắc |
|---|---|---|
| run_id | string | Duy nhất, dùng trong tên thư mục kết quả |
| fixture | object | path tương đối, SHA256, MIME, ngôn ngữ; không PII |
| load_profile | object | threads/arrival model, ramp, duration, timeout |
| deployment | object | Commit, image/checksum, policy và package versions |
| outcomes | object | Sinh từ raw JTL/metrics; offered/completed rate, success, p95, error classes, resource peaks |
| artifacts | object | Đường dẫn JTL, metric, log sự kiện; giữ raw artifact |

Fixed và elastic run được ghép cặp khi fixture, load profile và application manifest tương đương.
