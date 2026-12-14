# Environment — thiết bị và điều kiện triển khai

Thông tin người dùng cung cấp: Acer laptop, Windows 10 Pro, Intel i5-10500H, GTX 1650, RAM 32 GB, SSD 1 TB. Chưa kiểm tra trực tiếp BIOS, dung lượng SSD còn trống, Hyper-V/VBS, phiên bản Windows, VMware hoặc `/dev/kvm`.

Baseline dự kiến: VMware Workstation Pro + Ubuntu Server 24.04 LTS, VM `cloud-host` 8 vCPU, 24 GB RAM, đĩa động 150 GB (kiểm tra free space thực tế), NAT + host-only (chỉ là sơ đồ dự kiến, cần thử route thực tế). Giữ 8 GB RAM cho Windows; bên trong cloud-host ngân sách tham khảo 12 GB OS/OpenStack, 3 GB dịch vụ phụ trợ, tối đa 6 GB worker và 3 GB dự phòng. Không coi đây là số đo. Nếu host swap/CPU quá tải, giảm số worker, dịch vụ không thiết yếu hoặc điều chỉnh ngân sách sau khi đo.

Worker baseline: Ubuntu 24.04 cloud image, `worker.small`, 1 vCPU, 2 GB RAM, 10 GB disk; 1–3 worker. GPU không nằm trong phạm vi.

Trước cài đặt: kiểm tra virtualization trong BIOS/Windows, khả năng expose VT-x/EPT qua VMware, `/dev/kvm` và quyền truy cập trong Ubuntu. Không chỉnh Hyper-V/VBS/BIOS tự động; báo tác động và xin phép. Nếu nested KVM không hoạt động: ưu tiên khảo sát Ubuntu dual boot/native KVM (chỉ khi người dùng đồng ý, sao lưu); QEMU emulation là fallback chậm, phải ghi rõ và giảm tải demo. Chọn release/branch DevStack tương thích Ubuntu từ docs chính thức, pin commit hoặc branch và ghi nhận phiên bản đã thử. Không chạy `stack.sh` hay teardown khi chưa xác định host và phạm vi.

Mọi địa chỉ, project UUID, image ID, network ID, port mapping, credentials và release chưa được xác định. Dùng biến cấu hình và kết quả discovery; không bịa giá trị runtime.

OCR CPU-only; worker 1 vCPU/2 GB chỉ là điểm bắt đầu. Giới hạn luồng Tesseract (ví dụ OMP_THREAD_LIMIT=1, kiểm chứng), số tác vụ đồng thời và kích thước ảnh; pilot đo RSS, CPU, độ trễ. Không dùng GTX 1650 để tránh mở rộng phạm vi. Cài dependencies từ kho miễn phí và pin bản thực tế; giữ image với dữ liệu ngôn ngữ vie/eng để demo offline (Internet VM vẫn phải chứng minh theo 1b).
