# 01 — Hướng dẫn cấu hình kết nối Ubuntu Server

> Đồ án Điện toán đám mây HUST — Mac Mini M4, UTM, Ubuntu Server 24.04 LTS ARM64.

## 1. Thông tin môi trường

| Thành phần           | Giá trị                                |
| -------------------- | -------------------------------------- |
| Máy chủ              | Ubuntu Server 24.04 LTS ARM64 trên UTM |
| Network UTM          | Shared Network (NAT)                   |
| Hostname Ubuntu      | `hust-cloud`                           |
| Username Ubuntu      | `tbqa`                                 |
| SSH port             | `22`                                   |
| IP Ubuntu (ví dụ)    | `192.168.64.2`                         |
| Private key trên Mac | `~/.ssh/hust-cloud-dev`                |
| Public key trên Mac  | `~/.ssh/hust-cloud-dev.pub`            |
| SSH alias            | `hust-cloud`                           |

IP và username cần khớp với máy ảo thực tế. Các lệnh được phân biệt theo nơi thực thi.

## 2. Cấu hình SSH Server trên Ubuntu

Mở console UTM, đăng nhập Ubuntu và chạy:

```bash
sudo apt update
sudo apt install -y openssh-server
sudo systemctl enable --now ssh
systemctl is-active ssh
hostname -I
```

Dịch vụ phải trả về `active`. Ghi lại địa chỉ IPv4 của Ubuntu (ví dụ `192.168.64.2`). Nếu có nhiều địa chỉ, dùng địa chỉ của interface kết nối mạng UTM, kiểm tra bằng `ip -br addr`.

Nếu UFW đang bật, cho phép SSH:

```bash
sudo ufw status
sudo ufw allow OpenSSH
```

Không cần mở cổng trên router Internet để kết nối từ Mac qua Shared Network.

## 3. Kiểm tra SSH key trên macOS

Mở Terminal **macOS**, không phải console Ubuntu:

```bash
ls -l ~/.ssh/hust-cloud-dev ~/.ssh/hust-cloud-dev.pub
```

Nếu cả hai file đã tồn tại, bỏ qua bước tạo key. Nếu chưa có cặp key, tạo mới (không ghi đè key đang sử dụng):

```bash
mkdir -p ~/.ssh
chmod 700 ~/.ssh
ssh-keygen -t ed25519 -C "hust-cloud-dev" -f ~/.ssh/hust-cloud-dev
```

Nên đặt passphrase để bảo vệ private key.

| File | Vai trò |
|---|---|
| `/Users/tbquanganh/.ssh/hust-cloud-dev` | Private key: chỉ giữ trên Mac |
| `/Users/tbquanganh/.ssh/hust-cloud-dev.pub` | Public key: được phép sao chép lên Ubuntu |

Không đưa private key lên GitHub, không gửi cho người khác.

## 4. Sao chép public key vào Ubuntu

Trên Terminal **macOS**:

```bash
ssh-copy-id -i ~/.ssh/hust-cloud-dev.pub hust@192.168.64.2
```

Thay IP ví dụ bằng IP thực tế. Lần đầu kết nối, kiểm tra fingerprint máy chủ trước khi chấp nhận. Có thể xem fingerprint từ console Ubuntu:

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Nhập mật khẩu tài khoản Ubuntu để `ssh-copy-id` thêm public key vào `/home/hust/.ssh/authorized_keys`.

Kiểm tra trên Ubuntu:

```bash
ls -ld ~/.ssh
ls -l ~/.ssh/authorized_keys
chmod 700 ~/.ssh
chmod 600 ~/.ssh/authorized_keys
```

Nếu macOS không có `ssh-copy-id`, dùng phương án thay thế trên Mac:

```bash
cat ~/.ssh/hust-cloud-dev.pub | ssh hust@192.168.64.2 'umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys; chmod 700 ~/.ssh; chmod 600 ~/.ssh/authorized_keys'
```

## 5. Kiểm tra xác thực bằng key

Trên Mac:

```bash
ssh -i ~/.ssh/hust-cloud-dev -o IdentitiesOnly=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no hust@192.168.64.2
```

Nếu vào được Ubuntu, xác thực bằng key đã hoạt động. Nếu key có passphrase, SSH vẫn có thể hỏi passphrase của key; đây không phải mật khẩu Ubuntu.

## 6. Tạo SSH alias trên macOS

```bash
nano ~/.ssh/config
```

Thêm block sau (không xóa các cấu hình host khác; đặt trước block `Host *` nếu có thiết lập chung xung đột):

```sshconfig
Host hust-cloud
    HostName 192.168.64.2
    User tbqa
    Port 22
    IdentityFile ~/.ssh/hust-cloud-dev
    IdentitiesOnly yes
    AddKeysToAgent yes
    UseKeychain yes
    ServerAliveInterval 60
    ServerAliveCountMax 3
```

Lưu bằng `Ctrl + O`, Enter, `Ctrl + X`.

```bash
chmod 700 ~/.ssh
chmod 600 ~/.ssh/config ~/.ssh/hust-cloud-dev
chmod 644 ~/.ssh/hust-cloud-dev.pub
```

Nếu có passphrase, lưu vào macOS Keychain:

```bash
ssh-add --apple-use-keychain ~/.ssh/hust-cloud-dev
```

Kiểm tra:

```bash
ssh hust-cloud
```

## 7. Tăng cường bảo mật (tùy chọn)

Chỉ thực hiện sau khi đã kiểm tra đăng nhập bằng key thành công trong một phiên SSH mới, đồng thời giữ console UTM hoặc phiên SSH hiện tại để khôi phục khi cần.

Nếu muốn tắt xác thực mật khẩu, trên Ubuntu tạo file `/etc/ssh/sshd_config.d/00-hust-hardening.conf` bằng `sudo nano` với nội dung:

```sshconfig
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
```

Kiểm tra cấu hình trước khi reload:

```bash
sudo sshd -t
sudo sshd -T | grep -E '^(pubkeyauthentication|passwordauthentication|kbdinteractiveauthentication|permitrootlogin) '
sudo systemctl reload ssh
```

Nếu cấu hình hiệu lực không đúng như mong muốn, kiểm tra các file cấu hình khác trước khi tiếp tục. Mở Terminal mới trên Mac và kiểm tra `ssh hust-cloud`. Nếu lỗi, dùng console UTM để sửa hoặc xóa file hardening, kiểm tra `sshd -t` rồi reload SSH.

## 8. Xử lý lỗi

| Lỗi | Cách kiểm tra |
|---|---|
| Connection refused | `systemctl status ssh` trên Ubuntu |
| Connection timed out | VM đang chạy, IP đúng, Shared Network và firewall |
| Permission denied (publickey) | Username, key, quyền `~/.ssh` và `authorized_keys` |
| SSH vẫn hỏi mật khẩu Ubuntu | Dùng lệnh kiểm tra ở mục 5; xem `ssh -v hust-cloud` |
| IP đổi sau khi reboot/chuyển SSD | Chạy `hostname -I` rồi sửa `HostName` trên Mac |
| Host key changed | Xác minh fingerprint qua console UTM trước khi cập nhật known_hosts; không bỏ qua cảnh báo tùy tiện |

## 9. Checklist

- [ ] Ubuntu chạy trong UTM, Shared Network hoạt động.
- [ ] SSH server trả về `active`.
- [ ] Public key được thêm vào `authorized_keys`.
- [ ] Private key chỉ lưu trên Mac.
- [ ] Kết nối bằng key thành công.
- [ ] Alias `ssh hust-cloud` hoạt động.

Tiếp theo: xem `02-ket-noi-terminal-macos-va-vscode.md`.
