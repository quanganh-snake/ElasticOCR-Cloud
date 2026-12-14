# 02 — Kết nối Ubuntu Server từ Terminal macOS và VS Code

> Đồ án Điện toán đám mây HUST — phát triển từ Mac Mini M4, thực thi trên Ubuntu Server ARM64 trong UTM.

## 1. Điều kiện trước khi kết nối

- UTM và Ubuntu Server đã cài đặt; VM đang chạy.
- OpenSSH server hoạt động; public key đã được cấu hình.
- File `~/.ssh/config` trên Mac có host alias `hust-cloud`.
- Nếu chưa hoàn tất, xem `01-huong-dan-cau-hinh-ssh-ubuntu-server.md`.

Luồng làm việc:

```text
Mac Mini M4 (Terminal / VS Code)
        | SSH :22 — Shared Network
        v
Ubuntu Server 24.04 ARM64 (UTM)
        | Source code, Git, Docker và dịch vụ project
```

## 2. Kết nối từ Terminal macOS

Mở Terminal trên Mac:

```bash
ssh hust-cloud
```

Hoặc kết nối trực tiếp (IP chỉ là ví dụ):

```bash
ssh -i ~/.ssh/hust-cloud-dev hust@192.168.64.2
```

Sau khi đăng nhập, kiểm tra môi trường:

```bash
whoami
hostname
uname -m
pwd
free -h
df -h /
```

Dự kiến username `hust`, hostname `hust-cloud`, kiến trúc `aarch64`. Từ lúc đăng nhập, lệnh thực thi trên Ubuntu chứ không phải macOS.

Tạo thư mục làm việc:

```bash
mkdir -p ~/projects/hust-cloud
cd ~/projects/hust-cloud
```

Nếu đã có Git repository, clone vào thư mục `~/projects` (thay URL mẫu bằng URL thực tế):

```bash
cd ~/projects
git clone <REPOSITORY_URL> hust-cloud-project
cd hust-cloud-project
```

Lưu ý: xác thực SSH từ Mac vào Ubuntu không tự động cấp quyền truy cập GitHub cho Ubuntu. Với repository riêng tư, thiết lập xác thực Git trên Ubuntu riêng, không sao chép private key của Mac lên VM.

Thoát phiên SSH:

```bash
exit
```

## 3. Kết nối từ VS Code

### Bước 1 — Cài extension

Mở VS Code trên macOS, vào Extensions (`Cmd + Shift + X`), tìm **Remote - SSH** của Microsoft và chọn Install.

Trang extension: https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-ssh

### Bước 2 — Kết nối host

1. Nhấn `Cmd + Shift + P`.
2. Chọn `Remote-SSH: Connect to Host...`.
3. Chọn `hust-cloud` trong danh sách.
4. Chọn `Linux` nếu được hỏi nền tảng.
5. Chờ VS Code cài VS Code Server trên Ubuntu ở lần kết nối đầu tiên.

Nếu được hỏi passphrase, nhập passphrase của SSH key (hoặc cấu hình Keychain theo tài liệu 01).

### Bước 3 — Mở thư mục project

Trong cửa sổ VS Code Remote:

1. Chọn File → Open Folder.
2. Nhập `/home/hust/projects/hust-cloud` (hoặc đường dẫn repository đã clone).
3. Chọn OK; xác nhận Workspace Trust nếu tin tưởng mã nguồn.

Góc dưới bên trái VS Code sẽ hiển thị `SSH: hust-cloud` hoặc trạng thái kết nối tương đương.

### Bước 4 — Kiểm tra terminal remote

Chọn Terminal → New Terminal và chạy:

```bash
hostname
uname -m
pwd
```

Kết quả phải là hostname Ubuntu, `aarch64` và đường dẫn project trên Linux. Các lệnh build, test, Docker sau này chạy trong Ubuntu.

Một số extension lập trình cần cài thêm ở phía remote (chọn `Install in SSH: hust-cloud` khi VS Code đề nghị).

### Bước 5 — Ngắt kết nối

Mở Command Palette, chọn `Remote: Close Remote Connection` nếu có, hoặc đóng cửa sổ VS Code Remote. VM vẫn tiếp tục chạy; ngắt SSH không đồng nghĩa với tắt Ubuntu.

## 4. Truy cập ứng dụng web đang chạy trong Ubuntu

Ví dụ ứng dụng sau này chạy ở cổng 8080 trên Ubuntu. Từ Mac, mở một phiên port forwarding:

```bash
ssh -N -L 127.0.0.1:8080:127.0.0.1:8080 hust-cloud
```

Sau đó mở `http://localhost:8080` trên trình duyệt Mac. Giữ phiên SSH này hoạt động; nhấn `Ctrl + C` để đóng tunnel. Ứng dụng phải thực sự lắng nghe cổng 8080 trên Ubuntu.

Trong VS Code Remote cũng có thể dùng tab Ports → Forward a Port → nhập `8080`.

## 5. Chuyển file khi cần

Các lệnh sau chạy trên Terminal macOS:

```bash
# Mac -> Ubuntu
scp ./example.txt hust-cloud:~/projects/hust-cloud/

# Ubuntu -> Mac
scp hust-cloud:~/projects/hust-cloud/example.txt ./
```

Với source code, ưu tiên Git để đồng bộ giữa Mac và Windows; không dùng SCP thay cho quản lý phiên bản.

## 6. Quy trình làm việc hằng ngày

1. Mở UTM và khởi động VM.
2. Kết nối `ssh hust-cloud` hoặc VS Code Remote - SSH.
3. Mở thư mục project, cập nhật Git, lập trình và kiểm thử.
4. Commit/push thay đổi cần thiết.
5. Khi không dùng VM nữa, lưu công việc, dừng tác vụ cần thiết và chạy `sudo shutdown -h now` bên trong Ubuntu.

## 7. Xử lý lỗi kết nối

| Vấn đề | Giải pháp |
|---|---|
| Terminal không kết nối được | Kiểm tra VM, IP, SSH server; chạy `ssh -v hust-cloud` |
| VS Code không thấy host | Kiểm tra `~/.ssh/config` và chạy `ssh -G hust-cloud` trên Mac |
| VS Code Server không cài được | Kiểm tra Internet, dung lượng `df -h /`, xem Output → Remote - SSH |
| Terminal VS Code đang chạy trên Mac | Kiểm tra trạng thái SSH và mở lại cửa sổ remote |
| IP Ubuntu thay đổi | Sửa `HostName` trong `~/.ssh/config` |
| Cổng local 8080 bị chiếm | Dùng cổng khác, ví dụ `-L 127.0.0.1:8081:127.0.0.1:8080` |

## 8. Khả năng chuyển sang Windows sau này

Nếu laptop Acer dùng Intel/AMD, tạo môi trường Ubuntu AMD64 riêng (WSL2 hoặc VM thích hợp), clone cùng Git repository và build/pull container image đúng kiến trúc. Không cần chuyển nguyên VM ARM64 hoặc private key từ Mac. Nếu Windows cần SSH đến Ubuntu trên Mac, tạo cặp SSH key riêng trên Windows, thêm public key vào Ubuntu và bảo đảm có đường mạng phù hợp; Shared Network của UTM không mặc nhiên cho phép máy khác trong LAN truy cập trực tiếp vào VM.

## 9. Checklist

- [ ] `ssh hust-cloud` từ Terminal macOS hoạt động.
- [ ] VS Code Remote - SSH kết nối thành công.
- [ ] Terminal remote trả về `aarch64`.
- [ ] Mở đúng thư mục project trên Ubuntu.
- [ ] Biết cách ngắt kết nối và tắt VM an toàn.

**Ghi chú:** IP, username, đường dẫn project và cổng ứng dụng trong tài liệu là cấu hình mẫu theo kế hoạch hiện tại; chưa được kiểm tra trực tiếp trên máy của bạn.
