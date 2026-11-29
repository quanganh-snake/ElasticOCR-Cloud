# State machine và test

`OBSERVE -> HOLD | OUT_PENDING | IN_PENDING -> RECONCILE -> COOLDOWN -> OBSERVE`. Lỗi hoặc timeout vào `RECONCILE`, chặn mutation cho tới khi xác minh state. Dùng monotonic clock cho duration/cooldown trong process, policy restart bảo thủ (reset timer nếu không phục hồi được state tin cậy). Log wall-clock UTC riêng.

Inputs: authoritative pool inventory (UUID, lifecycle, project marker), ready set (app health + metrics), timestamped CPU map, pending operation, cooldown, policy. Output thuần: action HOLD/OUT/IN, reason, optional candidate UUID. Validate `1 <= min <= initial <= max`, `0 <= lower < upper <= 100`, duration/check/cooldown >0. Kiểm threshold liên tục theo cadence, không đếm sample duplicate hoặc gap dài. Với policy scale-in, không xóa nếu còn <= min hoặc capacity/traffic không an toàn. Dùng SDK `conn.compute.create_server(...)` / `delete_server(...)` với ID thực và API tương thích; kiểm args theo release. `wait_for_server` hoặc polling bounded không thay readiness. SDK request timeout không bảo đảm create/delete chưa xảy ra; reconcile operation correlation marker trước retry.

Test bắt buộc: exact 80/20; chưa đủ duration; reset timer; missing/NaN/stale; empty pool; max/min; BUILD; API timeout sau create; restart; 2 controller cạnh tranh; drain fail; HAProxy reload; unmanaged VM; partial readiness. Unit tests dùng fake clock, không sleep thật; mock SDK xác nhận UUID và số lần call. Live test 1→2→3→2→1 hoặc 1→2→1 nếu đủ rubric/được duyệt, không tạo vượt quota. Nếu initial pool rỗng, bootstrap theo policy riêng được duyệt, không suy CPU=0.

Docs: https://docs.openstack.org/openstacksdk/latest/ ; https://docs.haproxy.org/ .

OCR drain test: start a bounded long OCR request, initiate drain, verify no new dispatch including persistent connections, wait for actual active sessions and fresh app in-flight=0. If stale gauge/timeout or worker unavailable, HOLD/rollback drain; never force delete a busy worker. Validate no request lost and min capacity respected; use fake metrics for unit tests and real request for authorized live test.
