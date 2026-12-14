# Preflight và nghiệm thu IaaS

Windows PowerShell (chỉ đọc): `Get-CimInstance Win32_Processor | Select Name,VirtualizationFirmwareEnabled,SecondLevelAddressTranslationExtensions`; `Get-CimInstance Win32_ComputerSystem | Select TotalPhysicalMemory,HypervisorPresent`. Giá trị cần diễn giải trong ngữ cảnh Hyper-V/VMware. Không thay đổi security features tự động.

Ubuntu cloud-host:
```bash
cat /etc/os-release
free -h; df -h; nproc
lscpu | grep -Ei 'virtualization|hypervisor'
ls -l /dev/kvm
lsmod | grep kvm
ip -br addr; ip route
```
Nếu có `virt-host-validate`, kiểm tra KVM; thiếu tool không đồng nghĩa lỗi KVM. Kiểm tra user thực thi libvirt/QEMU có quyền. Đối chiếu release docs DevStack. `local.conf` mẫu phải sinh theo branch, HOST_IP, backend mạng thực tế; không sao chép biến cũ thiếu kiểm chứng. DevStack thường chạy dưới non-root user có sudo theo docs.

Sau khi nạp credential bằng cơ chế repo đã duyệt (không in biến bí mật):
```bash
openstack token issue -f value -c expires
openstack compute service list
openstack hypervisor list
openstack image list
openstack flavor list
openstack network list
openstack server list
```
Nếu boot lỗi: `openstack server show <uuid>`, kiểm tra fault, `openstack console log show <uuid>`, service logs theo unit thực tế. Kiểm tra GUI Horizon và thực hiện thao tác API/CLI với worker thử được phép tạo; lưu UUID, trạng thái, bằng chứng thời điểm. Không xóa worker không rõ ownership.

Docs: https://docs.openstack.org/devstack/latest/ ; https://docs.openstack.org/nova/latest/ ; https://docs.openstack.org/placement/latest/ . Kiểm tra release cụ thể trước khi dùng option.
