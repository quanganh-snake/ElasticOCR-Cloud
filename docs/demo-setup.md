# Thiết lập môi trường và chạy demo ElasticOCR Cloud

Tài liệu này có hai đường chạy **khác nhau**. Chọn A để trình bày OCR thật và giao diện tree trên một máy Windows; chọn B chỉ khi có Ubuntu/OpenStack lab để kiểm chứng VM thật. Mọi lệnh chạy từ thư mục gốc repository, trừ khi ghi khác.

| Đường chạy | Kết quả quan sát được | Điều **không** chứng minh |
|---|---|---|
| A — local preview | OCR thật bằng Tesseract; `/demo` hiển thị ảnh, text, request ID và tree client → gateway logic → worker. Ảnh ≥1 MiB OCR thành công kích hoạt timeline **mô phỏng** 1→2→1. | Không gọi Nova, không có HAProxy hoặc VM thứ hai thật; các box/đường truyền không phải telemetry. |
| B — OpenStack lab | Worker là Nova VM, Prometheus/HAProxy/controller chạy trên Ubuntu host; có thể thu bằng chứng tạo/thu hồi VM và benchmark. | Chưa được xác nhận trên lab chỉ vì chạy được A. Xem trạng thái các gate trong [`deployment-manifest.yaml`](deployment-manifest.yaml). |

## 1. Yêu cầu tối thiểu

### A — Windows local preview

- Windows 10/11 x64; PowerShell, trình duyệt hiện đại và cổng loopback `8765` còn trống. Không cần VMware, OpenStack, JMeter hay quyền truy cập Internet sau khi đã cài đủ gói.
- Python **3.12+** (có thể để `uv` tải phiên bản phù hợp), [`uv`](https://docs.astral.sh/uv/), Tesseract OCR có dữ liệu `eng` và `vie`. Kiểm tra: `uv --version`, `uv python find`, `tesseract --version`, `tesseract --list-langs`.
- Mã nguồn repository và kết nối mạng để tải dependencies theo `uv.lock`; ảnh PNG/JPEG không nhạy cảm, tối đa **5 MiB và 12 megapixels** trên cả local và cloud-init.

### B — Ubuntu/OpenStack lab (ngoài yêu cầu local)

- Windows 10 Pro x64 host, VMware Workstation (manifest tham chiếu **17.6.4**), CPU hỗ trợ nested VT-x/EPT, khoảng **32 GiB RAM vật lý** và **150–200 GiB SSD trống** trước khi tạo lab; kiểm tra thực tế thay vì ép overcommit. Ubuntu Server **24.04 AMD64** guest cần `/dev/kvm` khả dụng. Manifest mẫu ghi guest **6 vCPU, 20 GiB RAM, 145 GiB disk**; đó là cấu hình mục tiêu, không phải cam kết đủ tải. Kiểm tra nested KVM trước khi cài DevStack.
- DevStack/OpenStack **2025.2** theo [`deployment-manifest.example.yaml`](deployment-manifest.example.yaml); project `demo` với image `ubuntu-noble-amd64` (xác minh SHA256), flavor `ocr.small` (1 vCPU/2 GiB/10 GB), network `private`, external network `public`, key `ocr-key`, security group `ocr-workers` và Floating IP hoạt động.
- Trên Ubuntu: Python **3.12**, `python3-venv`, `python3-yaml`, `python3-pip`, OpenStack CLI, SSH, `curl`, Tesseract qua cloud-init; Prometheus, HAProxy, Grafana được script cài khi triển khai. JMeter 5.6+ và Java tương thích cần thiết cho **gate scaling thật**, không cần cho A.
- Worker truy cập được proxy egress `http://172.24.4.1:8888`, artifact HTTP `http://172.24.4.1:8090`, metadata `169.254.169.254`; host truy cập được private network/Floating IP. Các địa chỉ này là **cấu hình lab mẫu**, phải đối chiếu với môi trường thật trước khi dùng.
- Cần hai bộ quyền **ngoài Git**: credential controller có quyền Nova tạo/xóa VM thuộc pool; identity đọc riêng cho Prometheus service discovery. Không dùng admin hoặc tái dùng credential ghi của controller cho monitoring. Xem [`security.md`](security.md).

## 2. Đường A — chạy OCR và tree preview local (PowerShell)

### 2.1. Cài và kiểm tra công cụ

Trong PowerShell, ở thư mục đã clone repository (thay đường dẫn nếu khác):

```powershell
Set-Location 'D:\hust-cloud-prj'
winget install --id astral-sh.uv --exact --accept-package-agreements --accept-source-agreements
winget install --id UB-Mannheim.TesseractOCR --exact --accept-package-agreements --accept-source-agreements
uv sync --locked
```

Nếu công cụ đã có, bỏ qua lệnh `winget` tương ứng. Installer Tesseract có thể yêu cầu quyền cài đặt; xác định đường dẫn cài thật thay vì giả định bản đã ở `Program Files`. Ví dụ dưới đây dùng đường dẫn mặc định:

```powershell
$TessRoot = 'C:\Program Files\Tesseract-OCR'
$env:Path = "$TessRoot;$env:Path"
$DataDir = Join-Path $env:LOCALAPPDATA 'ElasticOCR\tessdata'
New-Item -ItemType Directory -Force $DataDir | Out-Null
Copy-Item (Join-Path $TessRoot 'tessdata\eng.traineddata') $DataDir
Invoke-WebRequest 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/vie.traineddata' -OutFile (Join-Path $DataDir 'vie.traineddata')
$env:TESSDATA_PREFIX = $DataDir
& (Join-Path $TessRoot 'tesseract.exe') --list-langs
Get-FileHash (Join-Path $DataDir 'vie.traineddata') -Algorithm SHA256
```

Chỉ tiếp tục khi `--list-langs` liệt kê **eng và vie**. Nguồn model là kho `tesseract-ocr/tessdata_fast`; ghi SHA256 đã tải vào nhật ký triển khai nếu cần tái lập. Không tải tài liệu cá nhân để thử demo.

### 2.2. Khởi động worker

Giữ **cửa sổ PowerShell thứ nhất** mở; các biến môi trường trên phải còn hiệu lực trong cửa sổ này:

```powershell
$env:ELASTICOCR_HOST = '127.0.0.1'
$env:ELASTICOCR_PORT = '8765'
$env:ELASTICOCR_MAX_FILE_BYTES = '5242880'
$env:ELASTICOCR_MAX_CONCURRENCY = '1'
$env:ELASTICOCR_TEMP_DIR = Join-Path $env:TEMP 'elasticocr-demo'
uv run --locked elasticocr-worker
```

Nếu dùng cửa sổ mới, đặt lại `$env:Path` và `$env:TESSDATA_PREFIX` như bước 2.1 trước khi chạy. Worker chỉ bind loopback; dừng bằng **Ctrl+C** trong cửa sổ chạy worker.

### 2.3. Kiểm tra và trình bày giao diện

Trong **cửa sổ PowerShell thứ hai**:

```powershell
curl.exe -fsS http://127.0.0.1:8765/health
curl.exe -fsS http://127.0.0.1:8765/instance
curl.exe -fsS -F 'file=@tests/fixtures/elasticocr-vie-eng.png;type=image/png' `
  -F 'language=vie' http://127.0.0.1:8765/api/ocr
```

Kết quả gồm `status: success`, `worker`, `language`, `processing_time_ms`, `text`. Mở **http://127.0.0.1:8765/** để upload và tải TXT; `/demo` là bản mô phỏng tree riêng. Ảnh mẫu **nhỏ hơn 1 MiB** nên không hiện VM 02 trên `/demo`.

Để tạo một ảnh tổng hợp lớn hơn 1 MiB nhưng dưới 5 MiB ngay trên Windows, chạy trong cửa sổ thứ hai:

```powershell
$env:ELASTICOCR_HEAVY_IMAGE = Join-Path $env:TEMP 'elasticocr-heavy-demo.png'
@'
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import os

image = Image.new("RGB", (1600, 1200), "white")
noise = Image.frombytes("RGB", (1600, 420), os.urandom(1600 * 420 * 3))
image.paste(noise, (0, 780))
draw = ImageDraw.Draw(image)
font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 70)
draw.text((120, 150), "ElasticOCR Scale Demo", fill="black", font=font)
draw.text((120, 285), "Large image upload", fill="black", font=font)
output = Path(os.environ["ELASTICOCR_HEAVY_IMAGE"])
image.save(output, optimize=True)
print(f"{output}: {output.stat().st_size} bytes")
'@ | uv run --locked python -
```

Nếu font Arial không có, thay bằng một font TTF đã cài. Chỉ dùng ảnh khi kích thước được in ra nằm trong **[1,048,576; 5,242,880] byte**. Trong `/demo`, chọn ảnh này và nhấn **Extract text**. Quan sát đường nét đứt chạy khi request đang xử lý, rồi tree thay **Scale-out slot → VM 02 BUILD → READY → DELETING → slot trống** trong khoảng bảy giây. Nhánh VM 02 chỉ sáng khi giả lập `READY`; text OCR thực vẫn được xử lý bởi **worker 01**. Browser bật *reduced motion* giữ đường tĩnh nhưng vẫn đổi nhãn trạng thái.

> **Quan trọng:** box Gateway, Nova, VM 02 và lời gọi `POST/GET/DELETE` trên trang local đều được gắn `SIMULATED TOPOLOGY`/`SIMULATED NOVA`. Không có OpenStack API, VM thứ hai hoặc dữ liệu HAProxy thật trong đường A. Không trình bày vòng 1→2→1 này là kết quả autoscaling.

## 3. Đường B — triển khai OpenStack và chạy gate thật (Ubuntu host)

Đây là **quy trình cần thực hiện trên lab đã được chuẩn bị**, không phải bằng chứng lab hiện đang hoạt động. Phần cài VMware, Ubuntu, nested KVM, DevStack và tài nguyên OpenStack xem giai đoạn 1–6 trong [runbook Windows/Ubuntu](../Huong-dan-trien-khai-ElasticOCR-Cloud-Windows.md). Các đoạn mẫu OCR/controller cũ trong runbook có nhãn “cần phát triển”; dùng **script và cấu hình hiện tại** dưới đây thay vì chép source mẫu cũ. Tham chiếu gate đầy đủ: [`quickstart.md`](../specs/001-elasticocr-cloud-mvp/quickstart.md).

### 3.1. Preflight và tài nguyên

Trên Ubuntu, dùng tài khoản có quyền thích hợp; không in token/password vào log công khai:

```bash
uname -m                         # x86_64
ls -l /dev/kvm                    # phải tồn tại và dùng được
python3 --version                 # >= 3.12
sudo apt-get update
sudo apt-get install -y python3-venv python3-yaml python3-pip
source ~/devstack/openrc demo demo # chỉ trên lab DevStack đã cài, không dùng admin để chạy worker
openstack token issue -f value -c project_id
openstack image show ubuntu-noble-amd64
openstack flavor show ocr.small
openstack network show private
```

`./run-openstack-smoke-test.sh` là **wrapper** cho `/opt/stack/openstack-smoke-test.sh`; chỉ chạy sau khi script lab đó thực sự tồn tại. Nếu preflight mạng/KVM/token thất bại, dừng tại đây, không bật controller mutation.

### 3.2. Artifact và worker đầu tiên

Trên Ubuntu, từ repository root, xác nhận network/proxy đúng với [`infra/cloud-init/ocr-worker.yaml`](../infra/cloud-init/ocr-worker.yaml), rồi:

```bash
./scripts/bootstrap-worker-image.sh --validate-only
./scripts/bootstrap-worker-image.sh --prepare-host
export ELASTICOCR_KEY_FILE="$HOME/.ssh/ocr-worker"     # key khớp ocr-key trên lab
export ELASTICOCR_SSH_KEY="$ELASTICOCR_KEY_FILE"
./scripts/smoke-worker-provision.sh
openstack server show elasticocr-worker-smoke -f value -c addresses
```

Từ địa chỉ vừa in ra, xác định **Floating IP thật**, không dùng IP mẫu trong script. Kiểm tra worker OCR, readiness và temp cleanup:

```bash
export ELASTICOCR_WORKER_ENDPOINT='http://<FIP-THẬT>:8000'
./scripts/smoke-elasticocr.sh worker
```

`--prepare-host` phát wheel, lockfile hash-pinned và systemd unit qua artifact server cổng 8090; cloud-init tự cài Tesseract `eng`/`vie`, kiểm SHA256, cài wheel và gắn worker ID từ metadata Nova. Không SSH vào worker để cài tay. Không tạo golden image từ một VM cloud-init đang chạy; chỉ snapshot build VM sạch đã kiểm chứng.

### 3.3. Monitoring, HAProxy và controller observe

Chuẩn bị file OpenStack `clouds.yaml` riêng cho controller có cloud tên `elasticocr-controller`, chỉ đọc được bởi service account; đặt **ngoài repository**. Chuẩn bị identity monitoring **chỉ đọc** và file môi trường `OS_*` riêng (script yêu cầu `OS_AUTH_URL`, `OS_USERNAME`, `OS_PASSWORD`, `OS_PROJECT_NAME`; giá trị được lưu ở `/etc/prometheus/prometheus.yml` mode 0640). Thay các đường dẫn placeholder bằng file đã cấp quyền thực; **không** đưa nội dung credential vào tài liệu hoặc Git:

```bash
export ELASTICOCR_CLOUDS_FILE='/secure/path/controller-clouds.yaml'
export ELASTICOCR_CONTROLLER_CONFIG="$HOME/elasticocr-controller.yaml"
cp configs/controller.example.yaml "$ELASTICOCR_CONTROLLER_CONFIG"
# Sửa bản copy ngoài repo theo image/network/pool/policy đã kiểm chứng.
test -f "$ELASTICOCR_CLOUDS_FILE"
source /secure/path/monitoring-openrc
./scripts/deploy-observability.sh --deploy
./scripts/deploy-observability.sh --check
./scripts/deploy-controller.sh --mode observe
./scripts/deploy-controller.sh --check
./scripts/smoke-elasticocr.sh discovery
```

Cấu hình controller mặc định: pool **min 1/max 3**, high CPU **80%/60 s**, low CPU **20%/120 s**, cooldown **180 s**; xem [`configs/controller.example.yaml`](../configs/controller.example.yaml). Observe chỉ đồng bộ backend READY thuộc pool; **không tạo/xóa VM**. Tạo worker thứ hai thuộc đúng project/pool để kiểm thử `./scripts/smoke-elasticocr.sh load-balancer` và `failure-removal` theo [`quickstart.md`](../specs/001-elasticocr-cloud-mvp/quickstart.md); sau khi drain/kiểm tra inflight, quay về đúng **một** worker trước gate scale-cycle. Không xóa VM ngoài pool để “dọn” lab.

Trên Ubuntu, HAProxy mặc định chỉ bind loopback `127.0.0.1:8080`. Mở trang từ Windows qua SSH tunnel, **không** mở cổng 8080 trực tiếp ra Internet:

```powershell
ssh -N -L 8080:127.0.0.1:8080 <user>@<LAB_HOST_THẬT>
# Trong cửa sổ/trình duyệt Windows khác: http://127.0.0.1:8080/demo
```

Sơ đồ tree trên `/demo` **vẫn chỉ là mô phỏng** dù mở qua HAProxy thật. Dùng Nova inventory, Prometheus targets, HAProxy runtime và controller log để xác nhận trạng thái cloud; không suy ra từ box VM 02 trên giao diện.

### 3.4. Gate autoscaling và thực nghiệm

Chỉ sau khi Gate A–C trong [`quickstart.md`](../specs/001-elasticocr-cloud-mvp/quickstart.md) đạt, credential/ownership và metrics coverage đã kiểm chứng, đưa controller sang elastic. Trên Ubuntu, cần `jmeter` trong `PATH`, file PNG lớn hợp lệ **trên Ubuntu host**, bên ngoài Git, không quá 5 MiB và 12 megapixels. Script từ chối chạy nếu pool không bắt đầu với **một** worker ACTIVE thuộc quản lý:

Nếu fixture tổng hợp ở Windows cần chạy trên Ubuntu, chép nó qua SSH **sau khi đã thay host/user thật**:

```powershell
scp $env:ELASTICOCR_HEAVY_IMAGE '<user>@<LAB_HOST_THẬT>:~/elasticocr-heavy-demo.png'
```

```bash
export ELASTICOCR_HEAVY_IMAGE="$HOME/elasticocr-heavy-demo.png"
export ELASTICOCR_RESULTS_DIR="$HOME/elasticocr-results/$(date -u +%Y%m%dT%H%M%SZ)"
./scripts/deploy-controller.sh --mode elastic
./scripts/smoke-elasticocr.sh scale-cycle
```

Script giữ `inventory-before.json`, `inventory-scaled.json`, `inventory-after.json`, `results.jtl` và `jmeter.log` trong thư mục kết quả. Bản mặc định JMeter giữ tải **900 giây**; thời gian khởi tạo VM không phải 2/5/7 giây của simulation. Gate thật chỉ PASS khi Nova chứng minh VM thuộc project/pool **1→2→1**, worker mới READY trong Prometheus/HAProxy, OCR qua endpoint chung vẫn thành công và không tác động VM ngoài pool. Nếu không đủ CPU/RAM hoặc metrics thiếu, ghi **UNVERIFIED/FAIL**, không điều chỉnh kết quả mô phỏng thành bằng chứng.

Để so sánh fixed/elastic từ **hai client độc lập**, dùng cùng file SHA256/profile theo [`load-testing/README.md`](../load-testing/README.md), lưu raw JTL, metrics và event log; kiểm manifest bằng `scripts/validate-experiment-artifacts.py` trước khi tổng hợp. Xem [`experiment-report.md`](experiment-report.md) để trình bày kết quả **có dữ liệu thật**.

## 4. Dừng và xử lý sự cố

- **Dừng A:** Ctrl+C ở terminal worker; file OCR tạm được xóa sau request. Không cần dọn VM.
- **Dừng B:** dừng JMeter, chuyển `./scripts/deploy-controller.sh --mode observe`, chờ inflight về 0, kiểm tra inventory và xử lý VM theo runbook. Không dùng `clean.sh` để dừng mỗi phiên. Chi tiết: [`operations.md`](operations.md).

| Triệu chứng | Kiểm tra / hành động |
|---|---|
| `/demo` không mở | Terminal `uv run --locked elasticocr-worker` còn chạy? `curl.exe http://127.0.0.1:8765/readyz`; cổng 8765 có bị chiếm? |
| OCR lỗi `internal_error` | `tesseract --version`, `tesseract --list-langs`, `$env:Path`, `$env:TESSDATA_PREFIX`; thử lại với fixture PNG trong repo. |
| Không xuất hiện VM 02 trên tree | OCR phải **thành công**, ảnh PNG/JPEG ≥1 MiB và dưới giới hạn upload. Ảnh mẫu nhỏ và file quá giới hạn không kích hoạt. |
| Đường nét đứt không nhấp nháy | Kiểm tra browser *prefers-reduced-motion*; trạng thái chữ vẫn cập nhật. |
| Lab không scale dù upload ảnh lớn | Đó là hành vi đúng nếu CPU không vượt policy/window hoặc controller đang `observe`. Scaling thật **không** dựa trực tiếp vào kích thước file. Kiểm Prometheus coverage, controller journal và Nova inventory. |
| Worker cloud-init không READY | Kiểm artifact server 8090, proxy 8888, checksum/wheel/lockfile, `cloud-init status --wait` và `journalctl -u elasticocr-worker`; không SSH cài sửa thủ công rồi coi là provisioning PASS. |

**Giới hạn bảo mật:** không tải ảnh cá nhân lên tunnel công khai/endpoint chưa có TLS và xác thực; giữ 8000/9100/8090 trong lab, HAProxy bind loopback. Không commit credential, private key, OCR text, JTL chứa dữ liệu nhạy cảm. URL tunnel miễn phí có hạn dùng và không phải địa chỉ triển khai lâu dài.
