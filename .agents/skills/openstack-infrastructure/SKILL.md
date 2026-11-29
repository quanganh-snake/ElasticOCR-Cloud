---
name: openstack-infrastructure
description: 'Use this skill when setting up, repairing, or verifying the ElasticOCR Cloud IaaS lab: install Ubuntu/DevStack on the Windows VMware host, validate nested KVM or QEMU, size the all-in-one cloud, or troubleshoot Nova, Glance, Keystone, Placement and Horizon/API access. Trigger for VM boot/scheduling failures (cài OpenStack, lỗi NoValidHost, /dev/kvm), even when DevStack is not named. Do not use for guest cloud-init, Neutron-only connectivity, or scaling logic.'
---


# OpenStack infrastructure

## Workflow
1. Đọc `.agents/context/environment.md` và `project-brief.md` từ repo root. Xác định host, OS, RAM/disk rảnh, virtualisation, release đã dùng. Đừng cài lại nếu lỗi chỉ ở một service.
2. Chạy preflight chỉ đọc theo [runbook](references/runbook.md). Nếu KVM không dùng được, báo bằng chứng, đề xuất lựa chọn và xin xác nhận trước đổi BIOS/Windows hoặc fallback QEMU.
3. Chọn release DevStack hỗ trợ Ubuntu hiện tại theo docs; pin branch/commit, xác minh dependencies. Đề xuất `local.conf` tối thiểu có service lõi, IP thực tế, mật khẩu qua cách quản lý an toàn. Không bật toàn bộ OpenStack.
4. Trước `stack.sh`, xác nhận đúng VM lab, snapshot/backup nếu được phép, dung lượng đủ; ghi log cài đặt đã redaction. Không tự chạy `unstack.sh`, `clean.sh` khi chưa đánh giá tác động.
5. Nghiệm thu token/API, compute service, hypervisor, image/flavor/network thực tế và boot thử VM. Phân luồng lỗi guest sang provisioning, lỗi Internet sang networking.

## Gotchas
- VM VMware bật nested virtualization chưa chứng minh KVM hoạt động; kiểm tra `/dev/kvm` và quyền.
- Horizon mở được không chứng minh Nova tạo VM được. `ACTIVE` không chứng minh app sẵn sàng.
- NoValidHost: kiểm tra Placement allocation, compute service, capacity/quota và scheduler logs trước khi tăng overcommit.
- DevStack dùng cho lab, không hardcode IP hoặc password ví dụ thành cấu hình thật.

## Kết quả
Ghi host/release/commit, preflight, service status, image/flavor, evidence GUI + API + VM UUID; phân biệt PASS/FAIL/NOT RUN cho 1a/1c. Đọc runbook khi cần lệnh hoặc xử lý lỗi.
