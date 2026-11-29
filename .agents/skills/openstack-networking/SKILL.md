---
name: openstack-networking
description: Use this skill when connecting ElasticOCR Cloud VMs to the internet, making Horizon/HAProxy/Prometheus reach the right endpoints, or diagnosing Neutron networks, subnets, routers, NAT, floating IPs, security groups, routes and DNS. Trigger for VM cannot ping/curl, port 9100 or 8000 unreachable, or lỗi mạng/không ra Internet, including container-to-guest routing. Do not use for app health failures after connectivity is proven, or general DevStack installation.
---


# OpenStack networking

1. Đọc `.agents/context/environment.md`, `architecture.md`, `contracts.md`. Xác định nguồn/đích, protocol, port, namespace/container, fixed/floating IP và đường đi mong đợi.
2. Thu thập topology thực tế theo [runbook](references/runbook.md) trước khi sửa. Kiểm tra DHCP/DNS, route, router external gateway và security group theo từng hop.
3. Ưu tiên fixed IP cho monitoring/HAProxy nếu có route; floating IP chỉ khi cần truy cập ngoài tenant. Với Windows -> cloud-host, kiểm tra adapter VMware, host firewall và port bind. Không hardcode subnet trùng NAT/host-only.
4. Thay đổi tối thiểu một lớp tại một thời điểm. Hạn chế inbound theo nguồn hợp lệ; không mở tất cả port/0.0.0.0/0 để chữa lỗi. Không thay default route/router chung khi chưa xin phép.
5. Kiểm tra lại từ chính VM/container/Windows có liên quan, không chỉ từ host. Ghi command, đường đi, before/after và trạng thái 1b.

## Gotchas
- ICMP bị chặn không chứng minh TCP/Internet hỏng; DNS và IP connectivity cần kiểm riêng.
- Nova VM ACTIVE nhưng chưa DHCP hoặc security group chưa attach.
- Prometheus trong container có routing khác host; `localhost` là chính container.
- External gateway/NAT Neutron và VMware NAT là hai lớp khác nhau.
