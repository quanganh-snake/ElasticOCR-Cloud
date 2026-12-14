# Chẩn đoán theo hop

Đọc topology: `openstack network list`, `openstack subnet list`, `openstack router list`, `openstack router show <id>`, `openstack port list --server <uuid>`, `openstack floating ip list`, `openstack security group rule list <sg-id>`. Xác định đúng tenant/project. Dùng `ip -br a`, `ip route`, `getent hosts <domain>`, `curl -I --connect-timeout 5 https://<approved-test-domain>` trong guest; kiểm IP connectivity tới endpoint đã biết nếu DNS lỗi. Không coi domain bên ngoài luôn reachable.

Từ cloud-host và container có liên quan: `ip route get <worker-ip>`; `curl --connect-timeout 5 http://<worker-ip>:9100/metrics` hoặc `/health` port 8000. Nếu container thiếu curl, dùng công cụ đã có hoặc test container cùng network được phép; không cài package ngẫu nhiên.

Windows: `Test-NetConnection <cloud-host-ip> -Port <published-port>`; kiểm browser. Ghi riêng DNS, TCP, HTTP status, route, SG, router gateway. Chỉ tạo subnet/router khi plan có CIDR, overlap check, gateway/external network ID, rollback rõ ràng. Port 22 từ nguồn admin, 9100 từ monitoring, 8000 từ LB; các port khác theo topology thực tế.

Docs: https://docs.openstack.org/neutron/latest/ .
