# Hướng dẫn triển khai ElasticOCR Cloud trên Windows 10 Pro (AMD64)

> Đề tài: Xây dựng hệ thống đám mây riêng OpenStack tự động co giãn tài nguyên cho dịch vụ nhận dạng ký tự quang học (OCR) khi tải xử lý tài liệu tăng cao.
>
> Phiên bản hướng dẫn: 1.2 — 14/12/2026. Profile: `lab-amd64`. Hợp đồng OCR đã có trong mã nguồn và đã kiểm thử cục bộ; các gate Nova/HAProxy/JMeter trên VM thật chưa được nghiệm thu trong phiên làm việc này.

## 0. Phạm vi và quy ước

Hướng dẫn dành cho laptop Acer Windows 10 Pro, Intel Core i5-10500H (6 nhân/12 luồng), RAM 32 GB, GTX 1650, SSD 1 TB. Mac Mini M4 là máy phát triển chính; Acer là máy tích hợp và bảo vệ. Hai máy dùng chung Git repository nhưng tự xây dựng môi trường Linux theo kiến trúc CPU riêng. Không chép VM ARM64, Python virtualenv, binary hoặc image container đơn kiến trúc từ Mac sang Windows.

- **[Windows]**: chạy trong PowerShell trên Acer (chỉ dùng Administrator khi được nêu).
- **[Host Ubuntu]**: chạy trong Ubuntu Server AMD64 bên trong VMware; SSH từ Windows hoặc Mac.
- **[Worker]**: chạy trong VM do Nova tạo, không phải Host Ubuntu.
- **[Chưa nghiệm thu]**: kịch bản cần chạy trên lab thật trước khi đánh dấu PASS; logic đã có test cục bộ không thay thế bằng chứng VM.
- Giá trị ví dụ như `192.168.233.128`, `172.24.4.1`, URL repository cần thay bằng giá trị thật; không sao chép địa chỉ IP một cách máy móc.
- Mỗi giai đoạn có điều kiện PASS; không tiếp tục nếu nền tảng trước đó chưa hoạt động.
- Không mở dịch vụ lab ra Internet, không yêu cầu dịch vụ trả phí, không tự ý tắt tính năng bảo mật. Windows 10 Pro đã hết hỗ trợ thông thường từ 14/10/2025 (trừ các trường hợp được gia hạn cập nhật thích hợp). Giữ lab nội bộ và cập nhật host trong khả năng cho phép.
- Lệnh triển khai và rollback hiện hành nằm trong `docs/operations.md`, gate trong `specs/001-elasticocr-cloud-mvp/quickstart.md`, trạng thái thực trong `docs/deployment-manifest.yaml`. Các đoạn cấu hình minh họa cũ ở dưới không thay thế artifact trong `infra/` và `scripts/`.

## 1. Kiến trúc, tài nguyên và thứ tự triển khai

```mermaid
flowchart TD
    W[Windows: Browser, JMeter, VS Code] -->|NAT + SSH tunnel| H
    subgraph L[VMware: Ubuntu Server 24.04 AMD64]
      H[HAProxy :8080] --> A[OCR Worker VM 1]
      H --> B[OCR Worker VM 2]
      H --> C[OCR Worker VM 3]
      P[Prometheus :9090] -->|Scrape 9100, 8000| A
      P --> B
      P --> C
      G[Grafana :3000] --> P
      S[Python Auto Scaling Controller] --> P
      S -->|Nova / Neutron API| O[OpenStack All-in-One]
      S -->|Runtime socket| H
      O --> A
      O --> B
      O --> C
    end
```

| Lớp | Cấu hình khởi điểm |
|---|---|
| VMware VM | `elasticocr-amd64`, 6 vCPU, 20 GiB RAM, ổ ảo 145 GB cấp phát động (manifest hiện tại) |
| Windows và công cụ | giữ đủ RAM vật lý để VMware không swap |
| Ubuntu + OpenStack | ngân sách theo telemetry thực, mục tiêu không quá 10 GiB |
| Monitoring + HAProxy + Controller | mục tiêu không quá 2 GiB |
| 1–3 OCR Worker | 1 vCPU, 2 GiB RAM mỗi VM; tối đa 6 GiB guest đã cấp phát |
| Dự phòng trong Ubuntu | tối thiểu 2 GiB cho hypervisor và transient boot |
| Disk vật lý | theo `docs/deployment-manifest.example.yaml`, cần dư cho image/JTL/snapshot |

Ngân sách 20 GiB là giới hạn, không phải phép cộng tài nguyên độc lập: theo dõi
RSS thực của DevStack và host trước khi mở tối đa 3 worker. Nếu không đủ RAM,
giảm pool max xuống 2 trong cấu hình/báo cáo; không giả vờ đạt gate 1–3.

| Giai đoạn | Kết quả cần đạt | Artifact / hướng dẫn hiện có |
|---|---|---|
| 1–3 | Windows, VMware, Ubuntu, SSH, Git | Mục 2–4 của tài liệu này |
| 4–6 | OpenStack, network, VM thực, Internet | `run-openstack-smoke-test.sh`, `docs/demo-setup.md` |
| 7–8 | OCR, cloud-init, monitoring tự động | `services/worker/`, `infra/cloud-init/`, `scripts/deploy-observability.sh` |
| 9–10 | HAProxy và Controller | `infra/haproxy/`, `services/controller/`, `docs/operations.md` |
| 11–13 | JMeter, benchmark, demo, vận hành | `load-testing/`, `docs/experiment-report.md` |

## 2. Giai đoạn 1 — Kiểm tra Windows và ảo hóa

### 2.1. Kiểm tra cấu hình [Windows]

```powershell
winver
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors,VirtualizationFirmwareEnabled,SecondLevelAddressTranslationExtensions
Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory,HypervisorPresent
Get-Volume | Select-Object DriveLetter,FileSystem,SizeRemaining,Size
systeminfo
```

Mở Task Manager → Performance → CPU → kiểm tra `Virtualization: Enabled`. Nếu Disabled, vào BIOS/UEFI Acer (thường F2 khi khởi động; tùy model), tìm Intel Virtualization Technology (VT-x) và bật nếu bạn có quyền. Không thay đổi Secure Boot, TPM hay các tùy chọn khác chỉ để thử nghiệm.

### 2.2. Kiểm tra Hyper-V/VBS [Windows, PowerShell Administrator]

Chỉ đọc thông tin:

```powershell
Get-WindowsOptionalFeature -Online | Where-Object FeatureName -match 'Hyper-V|VirtualMachinePlatform|HypervisorPlatform' | Select-Object FeatureName,State
Get-CimInstance -Namespace root\Microsoft\Windows\DeviceGuard -ClassName Win32_DeviceGuard | Select-Object VirtualizationBasedSecurityStatus,SecurityServicesRunning
bcdedit /enum '{current}'
```

Mở `msinfo32`, xem Virtualization-based security. VMware có thể chạy VM thông thường thông qua Windows Hypervisor Platform nhưng không nhất thiết truyền được VT-x/EPT cho guest. Nếu lỗi `Virtualized Intel VT-x/EPT is not supported on this platform`, xác minh Hyper-V/VBS theo tài liệu Broadcom [2].

**Không tự động tắt Hyper-V, Memory Integrity hoặc Credential Guard.** Nếu bạn đồng ý đánh đổi và đã ghi lại cấu hình trước đó, có thể thử riêng thay đổi boot sau (ảnh hưởng WSL2/Docker Desktop và các bảo vệ dựa trên hypervisor):

```powershell
# Chỉ khi đã được chủ máy cho phép; cần khởi động lại.
bcdedit /set hypervisorlaunchtype off
# Khôi phục nếu giá trị ban đầu là Auto:
# bcdedit /set hypervisorlaunchtype auto
```

Nếu thiết bị được quản lý bằng chính sách tổ chức hoặc vẫn không truyền được VT-x/EPT, không ép tắt thêm bảo mật. Có thể dùng Ubuntu trực tiếp/KVM (phải có kế hoạch sao lưu và phân vùng riêng) hoặc QEMU emulation cho smoke test với một VM; không xem QEMU là benchmark tương đương KVM. Không cài DevStack trước khi chốt phương án ảo hóa.

## 3. Giai đoạn 2 — Cài VMware Workstation và Ubuntu AMD64

1. Tải VMware Workstation Pro từ trang chính thức [1], chọn bản hỗ trợ Windows 10 trên máy. Bản Workstation Pro được công bố miễn phí cho mọi mục đích từ 11/11/2024; không mua license hay dùng trial.
2. Tải Ubuntu Server 24.04 LTS **AMD64** [3] (ví dụ `ubuntu-24.04.5-live-server-amd64.iso`). ISO ARM64 trên Mac không dùng cho Acer. Đối chiếu SHA256 với `SHA256SUMS` của đúng release:

```powershell
Get-FileHash -Algorithm SHA256 'C:\Downloads\ubuntu-24.04.5-live-server-amd64.iso'
```

3. VMware → Create a New Virtual Machine → Typical → chọn ISO hoặc `I will install the operating system later` → Linux / Ubuntu 64-bit → tên `elasticocr-amd64`.
4. Chọn thư mục lưu VM trên ổ còn trống, ví dụ `D:\VMs\ElasticOCR\elasticocr-amd64` (nếu không có D: thì chọn ổ khác). Disk 150 GB, không preallocate toàn bộ; không lưu VMDK trong Git.
5. Customize Hardware: Memory 24576 MB, Processors 1 processor × 8 cores; Network Adapter **NAT**, CD/DVD gắn ISO, tắt 3D acceleration nếu không cần. Trong Processors bật `Virtualize Intel VT-x/EPT or AMD-V/RVI` khi VM đã power off.
6. Boot ISO → Ubuntu Server → network DHCP → mirror mặc định → storage dùng toàn bộ **ổ đĩa ảo**, không phải SSD vật lý Windows. Nếu LVM chỉ cấp một phần disk cho `/`, kiểm tra và mở rộng có chủ đích ở bước sau. Đặt hostname `elasticocr-amd64`, user ví dụ `clouddev`; chọn Install OpenSSH server; không cài thêm snap không cần thiết.
7. Reboot, tháo ISO nếu trình cài đặt yêu cầu. Đăng nhập console VMware.

### 3.1. Xác nhận KVM [Host Ubuntu]

```bash
uname -m                       # x86_64
lsb_release -ds                # Ubuntu 24.04 LTS
lscpu | grep -Ei 'virtualization|hypervisor'
grep -m1 -o vmx /proc/cpuinfo
sudo apt update
sudo apt install -y cpu-checker qemu-kvm libvirt-clients
sudo kvm-ok
ls -l /dev/kvm
free -h
lsblk
sudo vgs; sudo lvs
df -h /
```

Nếu `/` nhỏ hơn dự kiến và `vgs` còn dung lượng, xác định LV đúng bằng `findmnt -no SOURCE /` và `lvs`; chỉ sau khi xác nhận mới dùng `sudo lvextend -r -l +100%FREE <ROOT_LV>` nếu thực sự muốn cấp hết phần trống cho root. Không dùng nguyên placeholder, không chạy với disk vật lý Windows.

**PASS:** `x86_64`, `/dev/kvm` tồn tại, `kvm-ok` xác nhận tăng tốc KVM, ổ root đủ dung lượng. Nếu không PASS, quay lại 2.2. Sau khi tắt VM sạch, có thể tạo một snapshot nền sạch nếu SSD đủ chỗ; snapshot không thay thế backup.

## 4. Giai đoạn 3 — SSH, mạng NAT và đồng bộ mã nguồn

### 4.1. Thiết lập Ubuntu host [Host Ubuntu]

```bash
sudo apt update
sudo apt upgrade -y
sudo apt install -y openssh-server git curl wget ca-certificates jq python3-venv python3-pip socat
sudo systemctl enable --now ssh
ip -br address
ip route
hostname -I
curl -I https://ubuntu.com
```

Ghi lại địa chỉ IPv4 trên NIC NAT. Ví dụ `192.168.233.128`. VMware NAT (VMnet8) thường cho Windows host kết nối trực tiếp vào guest. Giữ IP ổn định bằng cấu hình DHCP reservation hoặc IP tĩnh hợp lệ ngoài pool DHCP của mạng NAT sau khi kiểm tra gateway/DNS. Không tự gán IP trùng; IP đổi có thể làm endpoint DevStack hỏng. Giữ VMware console mở khi chỉnh mạng.

### 4.2. Kết nối từ Windows [Windows]

```powershell
$CloudHost = '192.168.233.128' # THAY IP THẬT
Test-NetConnection $CloudHost -Port 22
ssh clouddev@$CloudHost
```

Nếu chưa có OpenSSH Client: Settings → Apps → Optional features → OpenSSH Client. Tạo SSH key riêng nếu chưa có; không ghi đè key cũ:

```powershell
ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\elasticocr-acer"
Get-Content "$env:USERPROFILE\.ssh\elasticocr-acer.pub" | ssh clouddev@$CloudHost 'umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys; chmod 600 ~/.ssh/authorized_keys'
ssh -i "$env:USERPROFILE\.ssh\elasticocr-acer" clouddev@$CloudHost
```

Có thể thêm alias vào `%USERPROFILE%\.ssh\config`:

```sshconfig
Host elasticocr-acer
    HostName 192.168.233.128
    User clouddev
    IdentityFile ~/.ssh/elasticocr-acer
```

Dùng VS Code → Remote - SSH → Connect to Host → `elasticocr-acer`. Không sao chép private key từ Mac sang Windows. Nếu Mac cần SSH vào Acer, NAT IP của Ubuntu thường không định tuyến được trực tiếp từ Mac; chỉ cấu hình VMware NAT port forwarding/SSH jump host giới hạn mạng LAN khi thật sự cần và đã được phép. Không mở router Internet.

### 4.3. Clone repository [Host Ubuntu]

```bash
mkdir -p ~/dev
cd ~/dev
# Thay URL bằng remote GitHub thật của project:
git clone https://github.com/YOUR-ACCOUNT/elastic-ocr-cloud.git ElasticOCR-Cloud
cd ElasticOCR-Cloud
git status
git rev-parse HEAD
test -f infra/cloud-init/ocr-worker.yaml && test -f configs/controller.example.yaml
```

Nếu repo private, dùng SSH key riêng hoặc xác thực Git phù hợp; không nhúng token trong URL. Có thể clone thêm trên Windows để chỉnh tài liệu, nhưng runtime Linux nên chạy từ repo nằm trên filesystem Ubuntu, tránh lỗi permission/CRLF của shared folders. Đồng bộ cùng commit đã kiểm thử giữa Windows và Ubuntu.

Duy trì `.gitignore` cho `.env`, `clouds.yaml` chứa secret, `*.pem`, `*.iso`, `*.img`, `*.qcow2`, `*.vmdk`, `.venv/`, dataset cá nhân, output OCR, kết quả test dung lượng lớn. `.gitattributes`: `*.sh text eol=lf`, `*.yaml text eol=lf`. Chỉ lưu template cấu hình, không lưu credential và không dùng path tuyệt đối Mac trong source.

**PASS:** SSH ổn định, Ubuntu có Internet, clone đúng commit; có đủ Worker, cloud-init, Controller và runbook `docs/operations.md`. Đọc `AGENTS.md` và context `.agents/` để biết thiết kế ban đầu, nhưng dùng code/config và bằng chứng mới nhất làm nguồn triển khai.

## 5. Giai đoạn 4 — Cài đặt DevStack All-in-One

### 5.1. Chuẩn bị user và release [Host Ubuntu]

Chỉ cài trên Ubuntu VM dành riêng cho lab. Baseline đề xuất OpenStack `2025.2` (không phải yêu cầu đề bài); kiểm tra branch còn tồn tại trước khi dùng. Không trộn nhánh Nova/Neutron/Keystone. Nếu branch không có, chọn một release được hỗ trợ có tài liệu tương ứng và ghi rõ quyết định.

```bash
sudo useradd -s /bin/bash -d /opt/stack -m stack
sudo chmod 755 /opt/stack
printf '%s\n' 'stack ALL=(ALL) NOPASSWD: ALL' | sudo tee /etc/sudoers.d/stack >/dev/null
sudo chmod 440 /etc/sudoers.d/stack
sudo visudo -cf /etc/sudoers.d/stack
sudo -iu stack
# Từ đây chạy bằng user stack, không chạy stack.sh bằng root.
git ls-remote --exit-code --heads https://opendev.org/openstack/devstack refs/heads/stable/2025.2
git clone --branch stable/2025.2 https://opendev.org/openstack/devstack ~/devstack
cd ~/devstack
git rev-parse HEAD
```

Nếu user hoặc repo đã có, kiểm tra trạng thái thay vì tạo lại. Nếu clone thất bại dừng tại đây. Ghi commit của DevStack và các service sau cài để tái lập.

### 5.2. Cấu hình local.conf [Host Ubuntu, stack]

```bash
cd ~/devstack
umask 077
nano local.conf
```

Nội dung mẫu (thay IP thật và mật khẩu riêng chỉ gồm chữ/số):

```ini
[[local|localrc]]
HOST_IP=192.168.233.128
ADMIN_PASSWORD=REPLACE_WITH_ALPHANUMERIC_SECRET
DATABASE_PASSWORD=$ADMIN_PASSWORD
RABBIT_PASSWORD=$ADMIN_PASSWORD
SERVICE_PASSWORD=$ADMIN_PASSWORD
LIBVIRT_TYPE=kvm
LOGFILE=/opt/stack/logs/stack.sh.log
LOGDAYS=2
```

Giữ network mặc định DevStack: private project network, floating subnet ví dụ `172.24.4.0/24`, `br-ex` nội bộ có NAT ra ngoài [5]. Trước khi cài, kiểm tra các CIDR này không đè lên VMnet8, VPN hay LAN hiện có (`ip route` trong Ubuntu, `route print` trong Windows). Nếu trùng, chỉnh `IPV4_ADDRS_SAFE_TO_USE`, `FLOATING_RANGE` và `PUBLIC_NETWORK_GATEWAY` nhất quán theo tài liệu release. Không thiết lập `PUBLIC_INTERFACE` vào NIC SSH/NAT chỉ để truy cập Worker từ Windows. Không cần public IP Internet.

Giữ các dịch vụ mặc định DevStack trước; chưa cài Swift, Heat, Octavia hay Kubernetes. Cinder có thể là mặc định nhưng không cần sử dụng trong MVP. DevStack tự quản lý các dịch vụ nội bộ như MariaDB, RabbitMQ, Memcached.

### 5.3. Cài và kiểm tra [Host Ubuntu, stack]

```bash
cd ~/devstack
./stack.sh
```

Nếu thất bại, đọc phần cuối log trước khi thử lại:

```bash
tail -n 100 /opt/stack/logs/stack.sh.log
systemctl --failed
sudo journalctl -u devstack@n-cpu -n 100 --no-pager
free -h
df -h /
```

Sau khi thành công:

```bash
source ~/devstack/openrc admin admin
openstack token issue
openstack service list
openstack compute service list
openstack hypervisor list
openstack network agent list
openstack endpoint list
openstack image list
systemctl list-units 'devstack@*' --no-pager
sudo grep -n 'virt_type' /etc/nova/nova.conf
```

Nếu đường dẫn Nova config khác, kiểm tra `systemctl cat devstack@n-cpu` để tìm config thực tế. Chỉ dùng log và command đã được xác nhận trên release đang chạy.

[Windows] Mở `http://<IP_UBUNTU>/dashboard/` (thay bằng URL Horizon mà `stack.sh` in ra), đăng nhập tài khoản lab admin. Kiểm tra Project/Compute/Instances và Network Topology. Không chụp token/mật khẩu vào báo cáo.

**PASS:** Keystone cấp token, Nova compute `up/enabled`, Glance/Neutron hoạt động, Horizon đăng nhập được. Tạo snapshot khi Ubuntu tắt sạch nếu muốn checkpoint; không chạy `clean.sh` như một cách sửa lỗi thông thường.

## 6. Giai đoạn 5 — Chuẩn bị tài nguyên OpenStack (project demo)

Dùng project `demo` mặc định DevStack để cô lập tài nguyên Worker khỏi admin. Nếu nhóm đã thiết lập project riêng, thay toàn bộ tham chiếu `demo` một cách nhất quán, không dùng tài khoản admin cho Controller.

[Host Ubuntu, stack] Import image và flavor một lần:

```bash
source ~/devstack/openrc admin admin
mkdir -p ~/cloud-images
cd ~/cloud-images
BASE=https://cloud-images.ubuntu.com/noble/current
wget "$BASE/noble-server-cloudimg-amd64.img"
wget "$BASE/SHA256SUMS"
grep 'noble-server-cloudimg-amd64.img$' SHA256SUMS | sha256sum -c -
# Chỉ upload khi checksum OK. Nên xác minh chữ ký SHA256SUMS theo hướng dẫn Ubuntu.
openstack image create ubuntu-noble-amd64 --disk-format qcow2 --container-format bare --public --file noble-server-cloudimg-amd64.img
openstack flavor create --vcpus 1 --ram 2048 --disk 10 ocr.small
openstack image show ubuntu-noble-amd64
openstack flavor show ocr.small
```

`current` thay đổi theo thời gian: ghi lại checksum/serial/URL release và giữ image đã kiểm chứng ngoài Git. Kiểm tra format bằng `qemu-img info` nếu chưa chắc. Public ở đây nghĩa là chia sẻ image trong cloud lab, không phải mở ra Internet. Nếu tài nguyên tồn tại, dùng lại đúng UUID sau khi xác minh thay vì tạo trùng.

Chuyển sang tài khoản thường:

```bash
source ~/devstack/openrc demo demo
openstack token issue
openstack network list
openstack subnet list
openstack router list
openstack network list --external
openstack quota show
```

DevStack thường có `private`, `public`, router nối hai mạng. Kiểm tra private subnet, DNS, gateway, external gateway và SNAT. Nếu không có private network sử dụng được, tạo riêng (chỉ khi đã xác nhận CIDR không trùng):

```bash
openstack network create ocr-private
openstack subnet create --network ocr-private --subnet-range 10.77.0.0/24 ocr-subnet
openstack router create ocr-router
openstack router add subnet ocr-router ocr-subnet
openstack router set --external-gateway public ocr-router
```

Sau đó dùng `ocr-private` thay cho `private` trong tất cả lệnh/Controller; nếu network external không tên `public`, thay bằng UUID thực tế. Nếu DNS mặc định không hoạt động, dùng resolver hợp lệ có thể truy cập từ lab và kiểm tra lại.

### 6.1. SSH key và Security Group [Host Ubuntu, stack]

```bash
# Tạo key nếu chưa có; giữ private key chỉ trong Ubuntu host.
ssh-keygen -t ed25519 -f ~/.ssh/ocr-worker
openstack keypair create --public-key ~/.ssh/ocr-worker.pub ocr-key
openstack security group create ocr-workers
ip -br addr show br-ex
ip route show
```

Giả định `br-ex` sử dụng IP `172.24.4.1`. Xác nhận sau khi có Floating IP bằng `ip route get <FLOATING_IP>`; nếu địa chỉ nguồn khác, cập nhật rule theo nguồn thực. Chỉ cho host lab kết nối vào Worker:

```bash
MONITOR_SOURCE=172.24.4.1/32 # THAY ĐÚNG NGUỒN CỦA HOST
for p in 22 8000 9100; do
  openstack security group rule create --ingress --ethertype IPv4 --protocol tcp --dst-port "$p" --remote-ip "$MONITOR_SOURCE" ocr-workers
done
openstack security group rule create --ingress --ethertype IPv4 --protocol icmp --remote-ip "$MONITOR_SOURCE" ocr-workers
openstack security group rule list ocr-workers
```

Kiểm tra egress cho DNS, HTTP/HTTPS và NAT theo chính sách. Không mở 9100/8000 cho toàn Internet. Không tắt firewall toàn hệ thống để xử lý lỗi. Nếu dịch vụ chạy trong container thì kiểm tra source IP và route từ chính container; runbook chọn native services trên Ubuntu để giảm xung đột Docker/Neutron.

## 7. Giai đoạn 6 — VM smoke test và chứng minh IaaS

[Host Ubuntu, stack] `source ~/devstack/openrc demo demo` trước các lệnh.

```bash
openstack server create --image ubuntu-noble-amd64 --flavor ocr.small --network private --security-group ocr-workers --key-name ocr-key --wait ocr-smoke
openstack server show ocr-smoke
FIP_ID=$(openstack floating ip create public -f value -c id)
FIP=$(openstack floating ip show "$FIP_ID" -f value -c floating_ip_address)
openstack server add floating ip ocr-smoke "$FIP"
ip route get "$FIP"
ssh -i ~/.ssh/ocr-worker ubuntu@"$FIP"
```

Nếu FIP đã cấp nhưng SSH lỗi, không tạo thêm FIP liên tục; kiểm tra `openstack floating ip list`, route, source IP, security group, console log, trạng thái cloud-init. FIP là IP nội bộ trên `br-ex`; không kỳ vọng Windows truy cập trực tiếp.

[Worker]

```bash
hostname
ip -br addr
ip route
getent hosts ubuntu.com
curl -I --connect-timeout 10 https://ubuntu.com
cloud-init status --wait
exit
```

[Host Ubuntu, stack]

```bash
openstack server list
openstack console log show --lines 50 ocr-smoke
```

[Windows] Horizon: thấy VM, network topology và trạng thái ACTIVE. Chụp bằng chứng tạo VM/API và truy cập Internet từ Worker. Xóa smoke VM và FIP của chính nó trước khi tạo pool chính (đây là lệnh phá hủy, xác nhận tên/UUID và không có dữ liệu cần giữ):

```bash
openstack server delete --wait ocr-smoke
openstack floating ip delete "$FIP_ID"
```

**PASS 1a–1c:** VM thật chạy KVM, truy cập Internet qua Neutron, GUI và CLI/API hoạt động. Smoke VM chưa phải bằng chứng monitoring tự động.

## 8. Giai đoạn 7 — Xây dựng ứng dụng OCR và provisioning tự động

### 8.1. Hợp đồng ứng dụng [Đã triển khai trong repository]

Mã nguồn hiện hành không dùng cây `application/`/`provisioning/` riêng. Các đường dẫn cần sử dụng:

```text
services/worker/elasticocr_worker/          # FastAPI, OCR, UI, Prometheus
services/worker/tests/                       # kiểm thử Worker
services/worker/requirements.lock            # dependency có hash cho Worker
infra/cloud-init/ocr-worker.yaml              # user-data chung cho Worker
infra/systemd/elasticocr-worker.service      # unit chạy trong VM
infra/haproxy/haproxy.cfg                     # frontend/backend mẫu
infra/prometheus/prometheus.yml               # discovery và scrape
services/controller/                          # controller và policy
scripts/bootstrap-worker-image.sh            # đóng gói, phát artifact
scripts/smoke-worker-provision.sh             # tạo VM smoke có ownership
scripts/smoke-elasticocr.sh                   # kiểm tra OCR/discovery
specs/001-elasticocr-cloud-mvp/contracts/openapi.yaml
```

Python 3.12, FastAPI/Uvicorn, Pillow, Tesseract/PyTesseract và prometheus-client; dùng virtualenv và lock đã commit, không `sudo pip`. `.agents/context/ocr-workload.md`, `.agents/context/contracts.md` và các skill `ocr-document-processing`/`worker-provisioning` là baseline thiết kế được giữ từ remote; nếu metadata `autoscale_pool` hoặc health check `/health` trong baseline khác code hiện hành, ưu tiên `infra/`, `configs/` và OpenAPI versioned của ứng dụng.

| API | Chức năng |
|---|---|
| `GET /` | Giao diện tải PNG/JPEG, chọn `vie`/`eng`, xem văn bản bằng `textContent`, tải TXT |
| `GET /health` | 200 nếu Worker nhận request và Tesseract có đủ ngôn ngữ đã cấu hình; ngược lại 503 |
| `GET /healthz`, `GET /readyz` | Liveness và readiness cho HAProxy; `/readyz` không thay thế kiểm tra OCR engine tại `/health` |
| `GET /instance` | Trả `worker` (UUID Nova trên VM do template tạo, hostname theo mặc định local) |
| `POST /api/ocr` | multipart `file`, `language=vie` hoặc `eng` (mặc định `vie`) |
| `GET /metrics` | Prometheus metrics của Worker; bảo vệ bằng phạm vi truy cập lab/tunnel, xem mục 10 |

Phản hồi thành công gồm `status=success`, `worker`, `language`, `processing_time_ms`, `text` (cùng `request_id`, `worker_id`, `duration_ms` cho các consumer đang dùng). Chỉ PNG/JPEG tối đa **5 MiB** và **12.000.000 pixels**; một OCR đang chạy/Worker, deadline OCR **30 giây**. Lỗi: 400 file rỗng/hỏng hoặc ngôn ngữ không hỗ trợ; 415 MIME không phải PNG/JPEG; 413 quá byte/pixels; 429 bận (`Retry-After: 1`); 504 timeout. Thân HTTP được giới hạn trước bước parse multipart. File tạm được xóa sau request; không lưu lâu dài hoặc ghi ảnh/văn bản vào log. `/demo` là giao diện mô phỏng riêng, không phải bằng chứng Nova scaling.

[Windows, local] Làm theo `docs/demo-setup.md` để cài Python 3.12+, `uv`, Tesseract và cả `eng`/`vie` traineddata. Trong PowerShell ở thư mục gốc repo, đặt PATH/TESSDATA_PREFIX như `docs/demo-setup.md`, sau đó:

```powershell
uv sync --locked
$env:ELASTICOCR_HOST = '127.0.0.1'
$env:ELASTICOCR_PORT = '8765'
$env:ELASTICOCR_LANGUAGES = 'vie,eng'
$env:ELASTICOCR_TEMP_DIR = Join-Path $env:TEMP 'elasticocr-demo'
uv run --locked elasticocr-worker
```

Ở cửa sổ khác với cùng cấu hình Tesseract, chạy `curl.exe -fsS http://127.0.0.1:8765/health`, mở `http://127.0.0.1:8765/` và OCR ảnh không nhạy cảm bằng hai ngôn ngữ; `/demo` chỉ là mô phỏng. Máy chỉ cài `eng` có thể đặt `ELASTICOCR_LANGUAGES=eng` để thử English nhưng **chưa chứng minh** OCR tiếng Việt; phải cài traineddata `vie` trước khi chạy contract đầy đủ. Không đưa khóa hoặc tài liệu thật vào repo.

### 8.2. Đóng gói và phát artifact Worker [Host Ubuntu, `clouddev` có sudo]

Không dùng bản cloud-init smoke nhúng Python/`pip install` không pin của hướng dẫn cũ. Template **đang sử dụng** là `infra/cloud-init/ocr-worker.yaml`; nó cài Tesseract `eng` và `vie`, node-exporter, tạo service user và tải wheel/unit/requirements đã khóa hash từ host `172.24.4.1:8090`. Các địa chỉ proxy/artifact trong template là cấu hình lab; xác minh chúng trước khi dùng ở mạng khác. `infra/systemd/elasticocr-worker.service` chạy ứng dụng trong venv. Dùng **cùng** template này cho VM thử nghiệm và VM do Controller tạo, không sửa/paste user-data từng VM.

Từ thư mục gốc repo **trên Ubuntu host** (Python ≥3.12, `python3-venv`, `python3-yaml` và môi trường OpenStack demo đã chuẩn bị theo các giai đoạn trước):

```bash
./scripts/bootstrap-worker-image.sh --validate-only
./scripts/bootstrap-worker-image.sh --prepare-host
curl --noproxy '*' -fsSI http://172.24.4.1:8090/elasticocr-worker.whl
```

`--prepare-host` tạo wheel, chép requirements/unit với checksum SHA256 và bật artifact service; không tạo golden image OpenStack. Nếu địa chỉ trên không truy cập được từ **mạng Worker**, sửa cấu hình lab, rebuild artifact và kiểm tra lại trước khi tạo VM; không vô hiệu kiểm tra checksum. Không đưa token/credential vào user-data. Xem `docs/operations.md` để backup và rollback artifact.

### 8.3. Tạo Worker và chứng minh provisioning/monitoring tự động [Host Ubuntu, stack]

```bash
source ~/devstack/openrc demo demo
./scripts/smoke-worker-provision.sh
```

Script dùng image `ubuntu-noble-amd64`, flavor `ocr.small`, security group `ocr-workers`, key `ocr-key`, template `infra/cloud-init/ocr-worker.yaml`; mặc định VM là `elasticocr-worker-smoke`. Nó kiểm tra project, trạng thái ACTIVE và ownership `elasticocr_managed=true`, `elasticocr_pool=elasticocr-workers`, gán FIP nếu chưa có, đợi cloud-init/systemd và xác nhận `/readyz` có UUID. **Không chạy** nếu tên VM smoke đã được người khác dùng; kiểm tra `openstack server show elasticocr-worker-smoke` và đặt `ELASTICOCR_SMOKE_SERVER` riêng khi cần. Script có thể tạo VM/FIP thật, chỉ dùng trong project demo đã xác nhận.

Lấy FIP thực từ dòng `Provisioning smoke passed: ... (<FIP>)`, không đoán IP. Thay biến sau bằng địa chỉ vừa quan sát:

```bash
export WORKER_FIP='<FIP-vừa-cấp>'
export ELASTICOCR_WORKER_ENDPOINT="http://$WORKER_FIP:8000"
curl --noproxy '*' -fsS "http://$WORKER_FIP:8000/health"
curl --noproxy '*' -fsS "http://$WORKER_FIP:8000/instance"
curl --noproxy '*' -fsS "http://$WORKER_FIP:8000/metrics" | sed -n '/^elasticocr_ready/p'
curl --noproxy '*' -fsS "http://$WORKER_FIP:9100/metrics" | sed -n '/^node_cpu_seconds_total/p' | sed -n '1p'
./scripts/smoke-elasticocr.sh worker
```

Chạy thêm `curl --noproxy '*' -fsS -F 'file=@tests/fixtures/elasticocr-vie-eng.png;type=image/png' -F 'language=eng' "http://$WORKER_FIP:8000/api/ocr"` để kiểm tra English riêng. Smoke script kiểm tra checksum fixture, OCR tiếng Việt theo manifest và dọn file tạm; yêu cầu `python3-yaml`. `/readyz` không kiểm tra Tesseract nên **phải** kiểm tra `/health` 200 và OCR thật trước khi xác nhận Worker sẵn sàng ứng dụng. SSH chỉ dùng chẩn đoán, không cài app/agent thủ công vào VM.

**Điều kiện PASS (chỉ đánh dấu sau khi chạy lab):** VM thuộc đúng project/pool, cloud-init và service ACTIVE, `/health` 200, `/metrics` ứng dụng và node-exporter có dữ liệu, OCR thật `vie`/`eng` thành công. Sau đó kiểm tra thêm Worker mới tự xuất hiện trong Prometheus/Grafana (giai đoạn 8); `ACTIVE` hoặc smoke cục bộ trên Windows không đủ chứng minh 2a–2b. Nếu tiêu chí yêu cầu mọi VM tạo trực tiếp từ Horizon tự có agent, cần golden image hoặc launch template được chấp thuận; script cấp VM có user-data không tự chứng minh tình huống ấy. Chỉ xóa VM/FIP smoke của chính mình sau khi kiểm tra UUID, quyền sở hữu và dữ liệu cần giữ theo quy trình rollback.

## 9. Giai đoạn 8 — Prometheus, Grafana và Service Discovery

### 9.1. Cài Prometheus, HAProxy và Grafana [Host Ubuntu, clouddev có sudo]

Trước khi thay file hệ thống, sao lưu các cấu hình hiện có theo `docs/operations.md`. Script `scripts/deploy-observability.sh` cài service native, kiểm tra cấu hình bằng `promtool`/`haproxy -c`, triển khai `infra/prometheus/prometheus.yml`, `infra/haproxy/haproxy.cfg` và Grafana provisioning. Nó từ chối reload HAProxy khi các slot Worker đang hoạt động; không chạy trên pool đang xử lý tài liệu.

```bash
source ~/devstack/openrc demo demo
./scripts/deploy-observability.sh --deploy
./scripts/deploy-observability.sh --check
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:9090/api/v1/targets | jq '.data.activeTargets[] | {labels,health,lastError}'
```

Script cần credential OpenStack của project demo trong shell **ngoài Git**, render các placeholder cấu hình vào file root-owned; không copy mẫu Prometheus có password đi commit và không dùng admin nếu quyền project thông thường đủ. Kiểm tra catalog endpoint, project UUID, region trước khi chạy. Nếu thay đổi routing hoặc lab proxy `172.24.4.1`, sửa template kiểm thử cùng cấu hình deployment; không vá target bằng IP VM thủ công. `--check` chỉ xác nhận service/config hoạt động, **không** xác nhận có VM mới tự discover.

### 9.2. OpenStack Service Discovery [Chưa nghiệm thu trên lab]

`infra/prometheus/prometheus.yml` có hai job `elasticocr-node` (`:9100`) và `elasticocr-app` (`:8000/metrics`), refresh 30 giây. Chỉ giữ Nova instance ACTIVE đúng project UUID, metadata `elasticocr_managed=true`, `elasticocr_pool=elasticocr-workers`, có FIP; gán nhãn `instance_id`, `instance_name`. Sau khi thêm một Worker đúng pool, kiểm tra `/api/v1/targets` thấy cả hai job UP cùng UUID, metric `node_cpu_seconds_total` và `elasticocr_ready`, rồi mở Grafana. Nếu target không xuất hiện, kiểm tra nhãn OpenStack thực tế, quyền discovery, FIP, security group và route trước khi kết luận; không khai báo IP tĩnh làm bằng chứng tự động.

### 9.3. PromQL và Grafana

CPU theo Worker, đơn vị %:

```promql
100 * (1 - avg by (instance_id) (
  rate(node_cpu_seconds_total{job="elasticocr-node",mode="idle"}[1m])
))
```

CPU trung bình nhóm (chỉ dùng để vẽ; Controller phải kiểm coverage/freshness/ready riêng):

```promql
avg(100 * (1 - avg by (instance_id) (
  rate(node_cpu_seconds_total{job="elasticocr-node",mode="idle"}[1m])
)))
```

RAM theo instance (sau khi xác minh các metric tồn tại):

```promql
100 * (1 - node_memory_MemAvailable_bytes{job="elasticocr-node"} / node_memory_MemTotal_bytes{job="elasticocr-node"})
```

`up{job="elasticocr-node"}` và `up{job="elasticocr-app"}` kiểm scrape, `elasticocr_inflight_requests{job="elasticocr-app"}` kiểm request đang xử lý. Instrumentation hiện có: `elasticocr_requests_total{outcome="succeeded"}`, `elasticocr_request_duration_seconds_bucket` (p95 qua `histogram_quantile`), `elasticocr_ready`. Đếm target UP không đồng nghĩa đếm toàn bộ Nova VM; đối chiếu inventory Controller.

Grafana được cài/provision bằng `./scripts/deploy-observability.sh --deploy` ở 9.1, không cài thủ công lần hai.

[Windows] Dùng SSH tunnel (giữ terminal mở):

```powershell
ssh -N -L 9090:127.0.0.1:9090 -L 3000:127.0.0.1:3000 -L 8080:127.0.0.1:8080 elasticocr-acer
```

Truy cập `http://localhost:9090/targets`, `http://localhost:3000` (đổi mật khẩu Grafana mặc định ngay lần đầu), thêm Prometheus datasource `http://127.0.0.1:9090` (Grafana server chạy cùng Ubuntu). Tạo dashboard CPU, RAM, network, disk, OCR throughput/p95/errors, Worker count, scaling events. Export JSON dashboard vào Git, không chứa secret.

Giới hạn listen/firewall cho dịch vụ quản trị chỉ ở localhost hoặc mạng host lab. Không dùng tunnel để bypass phân quyền. Kiểm tra bằng `ss -lntp`; tránh public bind không cần thiết.

**PASS 2a–2b:** tạo thêm một Worker bằng template, nó tự xuất hiện trong Prometheus/Grafana mà không sửa target IP hoặc đăng nhập cài đặt. Sau test xóa đúng VM/FIP test, trả về 1 Worker. Prometheus là pull: nếu giảng viên yêu cầu agent phải chủ động gửi (push), cần thống nhất tiêu chí trước nghiệm thu; cân nhắc bổ sung agent remote-write hoặc Zabbix active và cập nhật kiến trúc. Không tự khẳng định đáp ứng push.

## 10. Giai đoạn 9 — HAProxy và kiểm thử cân bằng tải

[Host Ubuntu, clouddev] Cấu hình đang triển khai là `infra/haproxy/haproxy.cfg`, được `./scripts/deploy-observability.sh --deploy` kiểm tra/copy. Frontend bind `127.0.0.1:8080`, backend `ocr_workers` có ba slot disabled ban đầu, balance round-robin và health check `/readyz`; runtime socket `/run/haproxy/admin.sock` thuộc group `elasticocr-controller`. **Không** dùng lại ví dụ cũ `ocr_front`/`leastconn`/`GET /health` hoặc tự restart HAProxy trong khi đang phục vụ request: reload có thể làm mất trạng thái slot runtime.

Vì frontend hiện chỉ giới hạn bằng **loopback**, cấu hình này không có rule chặn riêng `/metrics`: mọi client có quyền vào SSH tunnel 8080 có thể yêu cầu metrics. Chỉ cấp tunnel cho người được phép, không mở HAProxy ra Internet; nếu thay đổi bind để công khai phải bổ sung TLS, access control và policy chặn metrics trước khi triển khai.

Backend do `elasticocr-controller` ở chế độ `observe` tự hội tụ theo inventory
OpenStack thuộc pool và Prometheus readiness; observe không tạo/xóa VM. Không gán
slot thủ công khi controller đang chạy. Sau khi triển khai dịch vụ bằng các script
trong `docs/operations.md`, kiểm tra:

```bash
./scripts/deploy-controller.sh --mode observe
./scripts/smoke-elasticocr.sh discovery
./scripts/smoke-elasticocr.sh load-balancer
curl -fsS http://127.0.0.1:8080/readyz
```

Kiểm tra `show stat` qua `/run/haproxy/admin.sock` và kết quả HTTP thực, không coi
việc có slot là bằng chứng worker đã READY. Runtime changes mất sau reload/restart;
controller phải reconcile slot ↔ UUID/FIP. Socket chỉ mở cho group
`elasticocr-controller`, không mở TCP ra mạng.

[Windows] Qua SSH tunnel ở 9.3:

```powershell
curl.exe http://localhost:8080/demo
curl.exe -F 'file=@C:\Datasets\test-vie.png' -F 'language=vie' http://localhost:8080/api/ocr
```

**PASS:** trả kết quả OCR qua HAProxy; khi thêm Worker thử nghiệm, nhiều yêu cầu nhận hostname khác nhau. Worker chưa healthy không nhận traffic. Trả lại 1 Worker sau kiểm thử. Không dùng `state drain` một mình làm bằng chứng hết request; xem giai đoạn 10.

## 11. Giai đoạn 10 — Auto Scaling Controller (module nhóm tự phát triển)

### 11.1. Policy và cấu hình hiện hành

Đọc `configs/controller.example.yaml` và `specs/001-elasticocr-cloud-mvp/contracts/controller-config.schema.json`; không dùng schema `autoscaling:` minh họa của hướng dẫn cũ. Mặc định `mode: observe`, `pool.id: elasticocr-workers`, min/max **1–3** Worker, CPU high/low **80%/20%**, cửa sổ **60/120 giây**, cooldown **180 giây**, metrics không quá **30 giây tuổi** và coverage **1.0**. Controller chạy chu kỳ 15 giây. Quan sát RAM, quota, disk host trước khi nâng max lên 3; nếu lab không đủ tài nguyên hạ max xuống 2 và ghi rõ trong báo cáo. Chỉ bật `elastic` sau khi gate A–C của quickstart đạt; thiếu metric không được coi là CPU 0.

### 11.2. Triển khai Controller [Host Ubuntu, clouddev có sudo]

Giữ credential scoped project trong `clouds.yaml` **ngoài Git** (quyền file 600). `scripts/deploy-controller.sh` tạo service account/venv, copy `infra/cloud-init/ocr-worker.yaml` vào `/opt/elasticocr-controller/`, cài `services/controller`, kiểm tra config và cài systemd unit. Cấu hình mẫu mặc định là observe; kiểm tra nội dung file trước khi cài để không ghi đè profile lab đã hiệu chỉnh:

```bash
export ELASTICOCR_CLOUDS_FILE='/đường/dẫn/riêng/clouds.yaml'
export ELASTICOCR_CONTROLLER_CONFIG='/đường/dẫn/profile-controller.yaml'
./scripts/deploy-controller.sh --mode observe
./scripts/deploy-controller.sh --check
sudo journalctl -u elasticocr-controller -n 50 --no-pager
```

Đường dẫn `clouds.yaml` và profile cần thay bằng file thật đã kiểm quyền; nếu dùng `configs/controller.example.yaml`, bỏ `ELASTICOCR_CONTROLLER_CONFIG` nhưng **phải** xác minh image/flavor/network/SG/endpoint đúng lab. `--check` chỉ chứng minh service và config hợp lệ, không chứng minh scaling. `OpenStackProvider` chỉ thao tác VM đúng project và metadata `elasticocr_managed=true`, `elasticocr_pool=<pool.id>`; không dùng `autoscale_pool` của bản nháp. `services/controller/elasticocr_controller/cloud_provider.py` dùng SDK `connection.create_server(..., userdata=..., meta=...)`; **không** copy đoạn nháp gọi `conn.compute.create_server` với `user_data` base64.

### 11.3. Quan sát, mở mutation và nghiệm thu [Chưa nghiệm thu trên lab]

Ở mode `observe`, đối chiếu Nova inventory, UUID, Prometheus coverage và slot HAProxy; thử thêm Worker có ownership bằng script mục 8.3, chạy `./scripts/smoke-elasticocr.sh discovery` và `./scripts/smoke-elasticocr.sh load-balancer`. Quan sát log quyết định không chứa OCR text/credential. Chỉ sau khi toàn bộ preflight đạt mới triển khai `./scripts/deploy-controller.sh --mode elastic` và chạy kịch bản `scale-cycle` theo `docs/operations.md`/`specs/001-elasticocr-cloud-mvp/quickstart.md`. Chuyển lại observe trước khi bảo trì hoặc rollback.

Controller có state journal `/var/lib/elasticocr-controller/state.json`, singleton lock, đối soát VM/FIP/HAProxy, guard metrics stale/thiếu coverage, drain trước khi scale-in. Đừng tự tạo/xóa Worker trong lúc controller đang elastic. Khi điều kiện không xác định hoặc drain chưa xong, giữ VM thay vì xóa; không xóa Worker cuối cùng. Không tính UI `/demo` mô phỏng là bằng chứng API scaling.

**PASS 3a–3b chỉ sau thực nghiệm lab:** một Worker mới được tạo qua SDK đúng ownership rồi ACTIVE/READY, FIP và hai job Prometheus UP, HAProxy nhận OCR thật; giảm tải và chứng minh drain/zero inflight, xóa đúng UUID/FIP của pool, còn ít nhất một Worker. Thu log và timestamp Nova/Prometheus/HAProxy, kiểm tra restart không tạo trùng và không đụng VM ngoài pool. Unit test hoặc observe mode không đủ bằng chứng mutation thật.

## 12. Giai đoạn 11 — Cài Apache JMeter trên Windows

### 12.1. Cài Java và JMeter

1. Tải OpenJDK 17 hoặc bản được JMeter release bạn chọn hỗ trợ (ví dụ Eclipse Temurin [14]); chọn Windows x64, cài JDK và cấu hình `JAVA_HOME`/PATH. Không bắt buộc Oracle JDK trả phí.
2. Tải binary ZIP Apache JMeter [13], đối chiếu checksum trên trang tải xuống, giải nén vào `C:\Tools\apache-jmeter` hoặc thư mục tùy chọn. Ghi phiên bản sử dụng vào báo cáo.
3. PowerShell kiểm tra:

```powershell
java -version
$JMeter = 'C:\Tools\apache-jmeter\bin\jmeter.bat' # thay đường dẫn thật
& $JMeter -v
& $JMeter
```

Giữ SSH tunnel port 8080 ở bước 9.3. Kiểm tra `curl.exe http://localhost:8080/instance` trước khi mở tải. Không gửi load test đến website ngoài lab.

### 12.2. Dùng test plan đã có

Không cần tạo JMX từ đầu: `load-testing/elasticocr.jmx` đã POST multipart `/api/ocr`, tham số hóa `host`, `port`, `image`, `mime`, `language` (mặc định `vie`), `threads`, `ramp`, `duration`, `connect_timeout_ms`, `response_timeout_ms`; assertion HTTP 200 và JSON `status=success`. Mẫu ảnh **không quá 5 MiB/12 megapixels** và phải OCR được trước benchmark. `tests/fixtures` chỉ chứng minh chức năng, không đủ nặng để kết luận scale-out. Xem `load-testing/README.md` về fixture/manifest và hai client độc lập; không ghi request/response body nhạy cảm vào JTL.

### 12.3. Chạy non-GUI [Windows]

Từ thư mục gốc repo, SSH tunnel `127.0.0.1:8080` đang mở. Thay đường dẫn JMeter/ảnh bằng đường dẫn thật; pilot một client trước khi tăng tải:

```powershell
$JMeter = 'C:\Tools\apache-jmeter\bin\jmeter.bat'
$Image = (Resolve-Path 'C:\Datasets\test-vie.png').Path
$Run = Join-Path $env:USERPROFILE ('ElasticOCR-results\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $Run -Force | Out-Null
& $JMeter -n -t .\load-testing\elasticocr.jmx -Jhost=127.0.0.1 -Jport=8080 `
  -Jimage="$Image" -Jmime=image/png -Jlanguage=vie -Jthreads=1 -Jramp=5 `
  -Jduration=60 -Jconnect_timeout_ms=5000 -Jresponse_timeout_ms=75000 `
  -l "$Run\results.jtl" -j "$Run\jmeter.log"
```

Sau pilot, giữ nguyên fixture/checksum, profile, version app và mức khởi tạo 1 Worker cho cả hai nhánh fixed/elastic. Tăng dần 2/4/8 threads theo tài nguyên thật; HTTP 429/504 không phải OCR thành công. Ngừng nếu CPU/RAM/disk host không an toàn. Nếu làm báo cáo HTML, dùng thư mục **mới/rỗng** theo hướng dẫn JMeter, không ghi đè dữ liệu của lần chạy trước.

## 13. Giai đoạn 12 — Thực nghiệm và demo bảo vệ

### 13.1. Thí nghiệm đối chứng

| Điều kiện | A: Fixed | B: Elastic |
|---|---|---|
| Số VM khởi tạo | 1 | 1 |
| Auto Scaling | Tắt mutation, giữ 1 VM | Bật, 1–3 VM |
| Dataset / ngôn ngữ | Giống nhau | Giống nhau |
| Load profile | Giống nhau | Giống nhau |
| App version, flavor, timeout | Giống nhau | Giống nhau |
| Đo | throughput, p95, error, CPU/RAM | cùng chỉ số + scaling events |

Giữ cùng warm-up, thời lượng, corpus, seed nếu dùng random, arrival schedule và trạng thái host. JMeter Thread Group thường closed-loop: response chậm khiến tốc độ gửi giảm; nếu không dùng arrival-rate workload, phải ghi cả offered rate thực tế, completed rate và giới hạn này. Không so sánh đơn thuần số thread như số request/giây. Lặp thí nghiệm nếu đủ thời gian, giữ raw JTL, dashboard và log đã loại bỏ dữ liệu nhạy cảm. Không tạo số liệu giả hoặc lấy số liệu mock thay benchmark.

### 13.2. Kịch bản demo theo thứ tự

| Bước | Hành động | Bằng chứng cần lưu |
|---|---|---|
| 1 | Khởi động Ubuntu host và kiểm tra OpenStack | Horizon, `openstack compute service list` |
| 2 | Tạo/khởi tạo 1 OCR Worker bằng template | Nova UUID, cloud-init log, KVM |
| 3 | Kiểm tra Internet trong VM | DNS/HTTPS thành công |
| 4 | Upload ảnh và nhận TXT/JSON | UI thật hoặc API, nội dung hợp lệ |
| 5 | Mở Dashboard | CPU/RAM, target UP, instance_id |
| 6 | JMeter ramp-up và giữ tải | JTL, CPU ≥80% đủ 60s nếu đạt |
| 7 | Controller Scale Out 1→2 (có thể 3) | log quyết định, VM BUILD→ACTIVE→READY, discovery, HAProxy |
| 8 | Kiểm tra VM mới nhận OCR thật | hostname khác, metrics/inflight, throughput |
| 9 | Dừng hoặc giảm tải | CPU giảm, đủ 120s dưới ngưỡng, cooldown hết |
| 10 | Controller Scale In 3→2→1 hoặc 2→1 | drain, zero inflight, API delete, FIP cleanup |
| 11 | Chạy lại OCR | dịch vụ vẫn hoạt động |

VM mới có thể mất nhiều thời gian để tải package ở lần boot đầu, vì vậy không đặt thời lượng demo cứng trước pilot. Nếu không đủ thời gian, dùng golden image đã xác minh và giữ nguyên bài test tải; không giả mạo trigger hoặc manually tạo/xóa VM rồi gọi là Auto Scaling. 80/20 là ngưỡng ví dụ; nếu cần chỉnh theo thực nghiệm, phải giải thích và áp dụng cấu hình nhất quán.

**Đường demo hiện hành:** qua SSH tunnel mục 9.3 mở `http://127.0.0.1:8080/`
để tải ảnh và nhận TXT. `/demo` là giao diện tree/timeline **mô phỏng**,
không chứng minh Scale Out/In. Cả hai gọi cùng `/api/ocr` qua HAProxy loopback,
không phải URL công khai. Ảnh benchmark phải dưới 5 MiB/12 megapixels; upload
vượt giới hạn chỉ kiểm tra lỗi, không tạo tín hiệu CPU scale-out hợp lệ. Chạy plan
tham số hóa trong `load-testing/README.md` từ tối thiểu hai client, lưu JTL từng
client, UUID Nova trước/sau, metrics và log Controller. Lệnh kiểm tra/rollback theo
`docs/operations.md`; trạng thái gate thật nằm trong `docs/deployment-manifest.yaml`.

### 13.3. Bảng thu thập số liệu (điền kết quả thật)

| Chỉ số | Fixed 1 VM | Auto Scaling | Nhận xét |
|---|---|---|---|
| Offered requests/s | | | |
| Successful OCR documents/min | | | |
| P95 latency (ms) | | | |
| Error rate / HTTP 429 / 5xx | | | |
| CPU Worker trung bình và peak (%) | | | |
| RAM host peak (GiB) | | | |
| VM min/max thực tế | | | |
| Thời gian provision đến healthy | | | |
| Scale Out/In success/failure | | | |

Các VM cùng chia sẻ CPU vật lý; throughput có thể tăng ít hoặc thậm chí giảm do contention, boot overhead và giới hạn JMeter. Kết luận theo dữ liệu thực tế, không cam kết tăng hiệu năng tuyến tính.

### 13.4. Checklist nghiệm thu đề bài

- [ ] 1a — Nova tạo máy ảo thật và sử dụng KVM (hoặc phương án ảo hóa đã được chấp thuận).
- [ ] 1b — Worker có mạng ảo và truy cập Internet.
- [ ] 1c — Horizon GUI và OpenStack API điều khiển được hạ tầng.
- [ ] 2a — Agent giám sát tự cài/start khi VM mới được tạo, không cần người dùng thao tác cài đặt.
- [ ] 2b — Metrics tự động về monitoring, không cấu hình target thủ công; xác nhận cơ chế pull với giảng viên.
- [ ] 3a — JMeter gửi workload OCR thật, dashboard ghi nhận tải tăng/giảm.
- [ ] 3b — Tự động Scale Out và Scale In qua API, không thao tác Horizon thủ công để giả lập.
- [ ] Scale In không xóa Worker còn OCR đang chạy hoặc Worker ngoài pool.
- [ ] App vẫn phục vụ sau khi thu hồi VM.
- [ ] Báo cáo 10–15 trang gồm giải pháp, phân công nhóm 5 người, hướng dẫn chạy, nguồn tham khảo; không copy code vào báo cáo; trích dẫn thư viện/mã tham khảo.
- [ ] Không sử dụng dịch vụ thương mại trả phí, cloud trial, dữ liệu thật nhạy cảm hoặc secret trong Git.

## 14. Giai đoạn 13 — Vận hành, dừng và khôi phục

### 14.1. Khởi động mỗi phiên

1. VMware bật Ubuntu guest; xác nhận IP không đổi, SSH và `/dev/kvm` hoạt động, dung lượng disk đủ.
2. Kiểm tra `systemctl --failed`, `systemctl list-units 'devstack@*' --all`, `openstack token issue`, `openstack compute service list`, `openstack server list` trong project đúng. DevStack là lab development, không đảm bảo toàn bộ trạng thái phục hồi tự động sau reboot. Kiểm tra log/network/endpoints trước khi can thiệp. Không tự chạy lại stack.sh/clean.sh mỗi ngày.
3. Xác nhận Prometheus/Grafana/HAProxy đang chạy; mở lại tunnel.
4. Khởi động Controller sau khi reconciliation PASS; không để 2 controller cùng điều khiển pool.
5. Chạy một OCR smoke request qua HAProxy, kiểm tra Prometheus target, sau đó mới chạy JMeter.

```bash
# Host Ubuntu (user có sudo)
free -h
df -h /
systemctl --failed
sudo systemctl status prometheus grafana-server haproxy --no-pager
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:8080/readyz
```

### 14.2. Dừng lab an toàn

Dừng JMeter, disable mutation/stop Controller (tên systemd unit theo triển khai thật), chờ tất cả OCR hoàn tất. Nếu muốn giữ VM cho phiên sau, shutdown guest sạch theo chính sách lab; kiểm tra lại Nova khi mở. Nếu chỉ dừng máy host, dùng `sudo shutdown -h now` trong Ubuntu sau khi công việc và VM đã dừng an toàn. Không force power off VMware trừ sự cố không thể phục hồi khác.

Nếu chủ động muốn tháo DevStack, backup trước. `./unstack.sh` dừng/thu hồi các thành phần theo release; `./clean.sh` có thể xóa state/tài nguyên. Chỉ dùng khi đã quyết định xây lại môi trường và xác nhận phạm vi ảnh hưởng. Không dùng chúng làm bước tắt máy định kỳ.

### 14.3. Xử lý lỗi thường gặp

| Hiện tượng | Kiểm tra | Hướng xử lý |
|---|---|---|
| VMware không expose VT-x/EPT | BIOS, Hyper-V/VBS, VMware version | Quay lại preflight, không tùy tiện tắt bảo mật |
| `/dev/kvm` không có | vmx, kvm-ok, dmesg | Kiểm tra nested settings khi VM tắt |
| Ubuntu hết disk dù VMDK 150 GB | `df -h`, `lsblk`, `vgs`, `lvs` | Kiểm tra root LV, disk Windows; mở rộng có kiểm soát |
| Horizon không vào được | SSH, NAT IP, `ss -lntp`, DevStack log | Sửa đúng endpoint/service; không tắt firewall toàn bộ |
| Nova VM ERROR / No valid host | compute log, hypervisor, quota, placement, RAM/disk | Kiểm tra resource và image AMD64, không ép overcommit |
| VM không có Internet | route, DNS, router gateway, SNAT, neutron | Sửa router/egress/NAT; không đổi NIC SSH thành public bridge |
| VM ACTIVE nhưng app chưa ready | `cloud-init status --long`, `/var/log/cloud-init-output.log`, `journalctl -u elasticocr-worker`, `/health` trong Worker | Xác minh wheel/checksum, dependencies, service và traineddata `vie`/`eng` |
| Prometheus không thấy Worker | `/api/v1/targets`, discovery labels, auth, tag, FIP | Xác nhận tag/project/route/port, không hardcode target |
| Prometheus target DOWN | `curl` từ Host Ubuntu tới FIP:9100/8000 | Kiểm tra security group, source IP và service |
| HAProxy 503 | `show stat`, backend slot, health check | Reconcile địa chỉ/state, kiểm tra app readiness |
| JMeter 429/504 | concurrency cap, timeout, CPU, JTL | Ghi đúng lỗi, chỉnh load/timeout dựa vào pilot |
| Không Scale Out | metric coverage, duration, cooldown, quota, journal | Kiểm tra điều kiện policy; không tăng VM bằng tay để thay bằng chứng |
| Không Scale In | low window, fresh inflight, active sessions, cooldown | Giữ VM nếu drain không an toàn |
| API timeout hoặc VM/FIP trùng | operation ID, Nova/Neutron inventory | Reconcile trước retry; dọn đúng UUID được quản lý |
| IP host thay đổi sau reboot | NAT DHCP, catalog | Khôi phục IP đã cấu hình hoặc lên kế hoạch rebuild lab |

## 15. Đồng bộ từ Mac sang Windows và mở rộng dự án

- Mã nguồn dùng chung Python, YAML, cloud-init, tests, Agent Skills; chọn đúng image `amd64` trên Acer và `arm64` trên Mac bằng `uname -m`. Không đặt `platform: linux/amd64` trong cấu hình dùng chung trừ khi có lý do rõ ràng.
- Profile `dev`: local app/Compose/Mock Provider, không cần Nova thật. `lab-arm64`: UTM và KVM nếu preflight thực tế đạt. `lab-amd64`: VMware/Nested KVM, lab thật để nghiệm thu.
- Docker Engine/Compose/Buildx là tùy chọn hỗ trợ dev, không phải prerequisite của runbook native này. Nếu dùng Docker trên Ubuntu, cài theo [15], kiểm tra iptables/Neutron trước khi chuyển dịch vụ; build native trên mỗi máy hoặc multiarch có kiểm chứng. Không cần Docker Desktop hoặc registry trả phí. Không dùng Docker để giả lập VM nghiệm thu.
- Sau khi có remote và scripts thật, Windows clone/pull bằng Git; Ubuntu clone/pull và deploy cùng commit. Không copy VMDK từ Mac. Không mang file secret từ máy này sang máy khác qua Git. Ghi commit, branch DevStack, package versions, cloud image SHA256 và profile vào manifest triển khai.
- Lưu dữ liệu OCR tạm trong Worker và trả JSON/TXT cho người dùng trong MVP. Swift/PostgreSQL và queue xử lý tài liệu chỉ bổ sung khi yêu cầu cốt lõi đã PASS; dữ liệu lâu dài phải nằm ngoài pool Worker bị thu hồi.
- Cuối mỗi phiên, theo `AGENTS.md` quét bài học trong `memory/` và chỉ thêm phát hiện mới đã kiểm chứng; ghi kết quả và giới hạn nghiệm thu vào `docs/deployment-manifest.yaml` hoặc báo cáo. Không đưa credential, OCR text hay log thô vào Git/memory.

## 16. Nguồn tham khảo chính thức

Nguồn dùng để xây dựng runbook; cấu hình được version hóa nằm trong `infra/` và `scripts/`, các bước lab phải kiểm chứng riêng trên máy thực. Ngày đối chiếu nguồn ban đầu: 02/12/2026.

1. VMware Workstation/Fusion: https://www.vmware.com/products/desktop-hypervisor/workstation-and-fusion ; chính sách miễn phí: https://blogs.vmware.com/cloud-foundation/2024/11/11/vmware-fusion-and-workstation-are-now-free-for-all-users/
2. Broadcom — lỗi Nested VT-x/EPT và Hyper-V/VBS: https://knowledge.broadcom.com/external/article/389469 ; https://knowledge.broadcom.com/external/article?legacyId=2009916
3. Ubuntu Server AMD64: https://ubuntu.com/download/server ; https://releases.ubuntu.com/24.04/ ; https://ubuntu.com/server/docs/basic-installation/
4. DevStack 2025.2 Quick Start: https://docs.openstack.org/devstack/2025.2/ ; KVM: https://docs.openstack.org/devstack/2025.2/guides/devstack-with-nested-kvm.html
5. DevStack networking: https://docs.openstack.org/devstack/2025.2/networking.html
6. Ubuntu Cloud Image: https://cloud-images.ubuntu.com/noble/current/
7. OpenStack CLI: https://docs.openstack.org/python-openstackclient/ ; cloud-init: https://cloudinit.readthedocs.io/
8. Prometheus configuration và OpenStack SD: https://prometheus.io/docs/prometheus/latest/configuration/configuration/#openstack_sd_config ; Node Exporter: https://github.com/prometheus/node_exporter
9. OpenStack SDK Compute: https://docs.openstack.org/openstacksdk/latest/user/proxies/compute.html ; https://docs.openstack.org/openstacksdk/latest/user/guides/compute.html
10. Nova API: https://docs.openstack.org/api-ref/compute/ ; Neutron SDK: https://docs.openstack.org/openstacksdk/latest/user/proxies/network.html
11. Grafana OSS trên Ubuntu: https://grafana.com/docs/grafana/latest/setup-grafana/installation/debian/
12. HAProxy Runtime API: https://www.haproxy.com/documentation/haproxy-runtime-api/reference/set-server/
13. JMeter: https://jmeter.apache.org/download_jmeter.cgi ; https://jmeter.apache.org/usermanual/component_reference.html ; https://jmeter.apache.org/usermanual/get-started.html
14. Eclipse Temurin: https://adoptium.net/ ; Microsoft Windows 10 lifecycle: https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro
15. Docker Engine Ubuntu: https://docs.docker.com/engine/install/ubuntu/
16. Tesseract: https://tesseract-ocr.github.io/ ; PyTesseract: https://github.com/madmaze/pytesseract ; FastAPI uploads: https://fastapi.tiangolo.com/tutorial/request-files/
17. Hợp đồng triển khai hiện hành: `specs/001-elasticocr-cloud-mvp/contracts/openapi.yaml`, `docs/operations.md`, `docs/demo-setup.md`, `docs/deployment-manifest.yaml`; baseline và kỹ năng nhóm ở `AGENTS.md`, `.agents/context/` và `.agents/skills/` (đối chiếu với code trước khi áp dụng).

## 17. Những quyết định và giới hạn cần xác nhận

- VMware NAT + Floating IP nội bộ + SSH tunnel, DevStack 2025.2 và native apt services là lựa chọn lab; ngân sách Ubuntu guest hiện trong manifest là **20 GiB**, không phải 24 GiB. Kiểm tra phiên bản VMware phù hợp Windows 10, branch OpenStack, dung lượng RAM/disk thực tế trước cài.
- Chưa kiểm tra lại BIOS, Hyper-V/VBS, KVM, network VMnet8, IP host hay quyền của account lab trong phiên cập nhật tài liệu này. Không đảm bảo live deployment chỉ từ kiểm thử cục bộ.
- Repository đã có Worker, Controller, cloud-init, scripts, JMX và cấu hình observability; đã kiểm thử OCR tiếng Anh trên Windows với Tesseract nhưng môi trường cục bộ chưa có traineddata `vie`. Chưa chạy các gate VM/HAProxy/JMeter thật trên OpenStack trong phiên này; không coi trạng thái mã nguồn là PASS trên lab.
- Prometheus pull cần giảng viên chấp nhận cho 2b. Việc tự động cài agent cho VM tạo trực tiếp qua Horizon cần golden image/template được kiểm chứng.
- Mức chi phí dự kiến là 0 đồng cho phần mềm và dịch vụ Cloud, không tính điện/Internet/hao mòn. Không mua dịch vụ bổ sung nếu chưa được nhóm thống nhất.

**Điểm dừng ưu tiên:** xác minh VM thật + Internet + Horizon/API (giai đoạn 6) rồi triển khai artifact, monitoring, HAProxy và Controller theo gate trong `specs/001-elasticocr-cloud-mvp/quickstart.md`. Ứng dụng đã có; không viết lại cloud-init smoke nhúng Python, không bật mutation khi chưa có bằng chứng lab.
