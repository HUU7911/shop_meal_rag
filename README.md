# Shop Meal RAG Chatbot

Chatbot tiếng Việt hỗ trợ khách hàng Shop Meal bằng cách tìm thông tin trong kho tri thức và sử dụng nội dung tìm được để trả lời. Dự án triển khai quy trình **Retrieval-Augmented Generation (RAG)**, kết hợp tìm kiếm ngữ nghĩa với khả năng sử dụng mô hình ngôn ngữ lớn (LLM).

Chatbot có thể hỗ trợ tra cứu câu hỏi thường gặp, chính sách, thực đơn và thông tin đơn hàng khi dịch vụ tương ứng được cấu hình. Người dùng tương tác qua giao diện web và có thể xem lại lịch sử trò chuyện.

> **Chế độ mặc định:** hệ thống truy xuất dữ liệu nhưng tạo câu trả lời bằng trích đoạn và mẫu câu, không cần khóa API LLM. Để sử dụng đầy đủ bước sinh câu trả lời bằng LLM dựa trên ngữ cảnh truy xuất, bật `LLM_ENABLED=true` và cấu hình nhà cung cấp mô hình.

## Nội dung

- [Chức năng](#chức-năng)
- [Nguyên lý RAG](#nguyên-lý-rag)
- [Kiến trúc hệ thống](#kiến-trúc-hệ-thống)
- [Cấu trúc mã nguồn](#cấu-trúc-mã-nguồn)
- [Cài đặt và chạy](#cài-đặt-và-chạy)
- [Cấu hình chatbot](#cấu-hình-chatbot)
- [Quản lý kho tri thức](#quản-lý-kho-tri-thức)
- [Kiểm thử và phát triển](#kiểm-thử-và-phát-triển)
- [Xử lý sự cố](#xử-lý-sự-cố)
- [Tài liệu bổ sung](#tài-liệu-bổ-sung)

## Chức năng

- Trả lời câu hỏi về dịch vụ, đặt món, thanh toán và các chính sách từ dữ liệu của Shop Meal.
- Tìm kiếm món ăn theo yêu cầu của người dùng; cấu hình mặc định sử dụng thực đơn mẫu.
- Hỗ trợ tra cứu đơn hàng cá nhân khi kết nối Order Service có xác thực phù hợp.
- Đăng ký, đăng nhập, trò chuyện và xem lại lịch sử hội thoại trên giao diện web.
- Cập nhật và lập chỉ mục lại kho tri thức khi dữ liệu thay đổi.
- Tùy chọn kết nối LLM để tạo câu trả lời từ ngữ cảnh được truy xuất.

## Nguyên lý RAG

RAG kết hợp **truy xuất thông tin** (retrieval) và **sinh câu trả lời** (generation). Thay vì chỉ dựa vào kiến thức có sẵn trong mô hình, hệ thống tìm những nội dung liên quan trong kho dữ liệu rồi sử dụng chúng làm ngữ cảnh trả lời.

### 1. Xây dựng kho tri thức

Dữ liệu FAQ, chính sách, tài liệu và mô tả sản phẩm được nạp và xử lý. Tài liệu được chia thành các đoạn phù hợp; mô hình embedding chuyển nội dung thành vector và lưu chỉ mục trong Qdrant.

### 2. Xử lý câu hỏi và truy xuất

Hệ thống phân loại yêu cầu của người dùng. Với câu hỏi cần tra cứu tri thức, câu hỏi được biểu diễn thành vector và dùng để tìm các nội dung liên quan trong Qdrant. Các yêu cầu về sản phẩm hoặc đơn hàng có thể được chuyển đến thành phần xử lý tương ứng.

### 3. Tạo câu trả lời

- **Chế độ dùng LLM:** ngữ cảnh truy xuất được đưa vào lời nhắc cho mô hình ngôn ngữ để sinh câu trả lời.
- **Chế độ mặc định không dùng LLM:** hệ thống trả nội dung từ kho tri thức hoặc điền thông tin vào mẫu câu. Chế độ này hữu ích để chạy thử trên CPU mà không cần khóa API LLM.

```text
Dữ liệu Shop Meal ──► Xử lý / chia đoạn ──► Embedding ──► Qdrant
                                                             │
Câu hỏi ──► Phân loại ──► Truy xuất dữ liệu liên quan ◄──────┘
                                  │
                                  ▼
                      LLM hoặc trích đoạn / mẫu câu
                                  │
                                  ▼
                         Câu trả lời cho người dùng
```

Cấu hình mẫu sử dụng `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` với vector 384 chiều. Có thể cấu hình mô hình embedding khác nếu cập nhật lại chỉ mục tương ứng.

## Kiến trúc hệ thống

```text
Trình duyệt
    │
    ▼
React / Nginx ──► Spring Boot ──► FastAPI / RAG
                      │                  │
                      ▼                  ├──► Qdrant: chỉ mục vector
                 MySQL riêng             ├──► Redis: bộ nhớ đệm
                                         ├──► MySQL: dữ liệu chatbot
                                         ├──► LLM: tùy chọn
                                         └──► Product / Order Service: tùy chọn
```

Spring Boot xác thực người dùng, quản lý hội thoại và gọi API nội bộ của FastAPI. Dịch vụ Python xử lý yêu cầu, truy xuất tri thức và tạo câu trả lời. Các thành phần Docker Compose và cổng mặc định trên máy:

| Thành phần | Vai trò | Cổng |
| --- | --- | --- |
| React / Nginx | Giao diện chatbot | 5173 |
| Spring Boot | Xác thực và máy chủ chat | 8888 |
| FastAPI | API chatbot và xử lý RAG | 8000 |
| Qdrant | Lưu và tìm kiếm vector | 6333 |
| Redis | Bộ nhớ đệm | 6379 |
| MySQL | Dữ liệu cho FastAPI | 3307 |
| MySQL của Spring | Dữ liệu cho máy chủ chat | 3308 |

Xem thêm [kiến trúc chi tiết](docs/ARCHITECTURE.md) và [hợp đồng API](docs/CONTRACTS.md).

## Cấu trúc mã nguồn

```text
├── chat-ui/                 Giao diện React
├── data/                    FAQ, chính sách và dữ liệu sản phẩm mẫu
├── docs/                    Tài liệu kiến trúc, API và bảo mật
├── mb_01_api/
│   ├── app/                 API FastAPI và các dịch vụ Python
│   └── chat-server/         Máy chủ chat Spring Boot
├── mb_02_embedding/        Embedding, truy xuất và xử lý RAG
├── mb_03_ingestion/         Nạp dữ liệu và lập chỉ mục
├── migrations/              Migration cơ sở dữ liệu Python
├── scripts/                 Công cụ khởi tạo và quản lý dữ liệu
├── tests/                   Kiểm thử Python
├── training/                Huấn luyện và đánh giá
├── docker-compose.yaml      Cấu hình chạy các dịch vụ
└── .env.example             Mẫu cấu hình môi trường
```

## Cài đặt và chạy

Hướng dẫn dưới đây dùng PowerShell trên Windows và Docker Compose. Compose chạy giao diện, Spring Boot, FastAPI và các cơ sở dữ liệu; không cần cài riêng Node.js, Java hoặc MySQL để sử dụng theo cách này.

### 1. Chuẩn bị

- Cài và mở [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/); chờ Docker Engine chạy ở chế độ Linux containers.
- Cài [Python 3.12 trở lên](https://www.python.org/downloads/windows/) để khởi tạo cấu hình.
- Cài [Git](https://git-scm.com/download/win) nếu cần tải mã nguồn.

Kiểm tra môi trường:

```powershell
python --version
docker compose version
docker info --format '{{.ServerVersion}}'
```

### 2. Mở dự án và tạo cấu hình

Mở PowerShell tại thư mục chứa `docker-compose.yaml`. Nếu chưa có mã nguồn:

```powershell
git clone https://github.com/HUU7911/shop_meal_rag.git
Set-Location shop_meal_rag
```

Tạo và kiểm tra cấu hình:

```powershell
python scripts/init_env.py
docker compose config --quiet
```

Script tạo `.env` từ `.env.example` và sinh các khóa, mật khẩu cần thiết. Nếu thông báo `Existing .env preserved.`, tệp `.env` hiện có được giữ nguyên; đối chiếu với `.env.example` để bổ sung biến còn thiếu. Giữ kín tệp `.env` và lưu lại mật khẩu tương ứng với các volume dữ liệu hiện có.

> Nếu nâng cấp từ bản cũ, hãy sao lưu MySQL của FastAPI trước khi chạy. Compose thực thi [migration 0003](migrations/versions/0003_drop_auth.py), xóa hai bảng xác thực `users` và `refresh_tokens` của Python vì Spring Boot đã tiếp quản xác thực.

### 3. Khởi động

```powershell
docker compose up -d --build
docker compose ps -a
```

Lần chạy đầu cần Internet để tải image, thư viện và mô hình embedding. Khi bật RAG và chưa có chỉ mục, chatbot tự nạp dữ liệu từ `data/` vào Qdrant trước khi mở cổng. Quá trình này có thể mất vài phút:

```powershell
docker compose logs -f chatbot
```

Nhấn `Ctrl+C` để dừng xem log. Trong `docker compose ps -a`, `migrate` kết thúc với `Exited (0)` là bình thường. Chờ `chatbot` và `chat-server` báo `healthy`, đồng thời kiểm tra `chat-ui` đang chạy.

### 4. Kiểm tra và trò chuyện

```powershell
Invoke-RestMethod 'http://localhost:8000/api/v1/chatbot/health/ready'
(Invoke-WebRequest -UseBasicParsing 'http://localhost:8888/api/v1/chat/health/ready').StatusCode
```

FastAPI thường trả `status = ok` và `llm = disabled` với cấu hình mẫu; Spring Boot trả mã HTTP `200`.

1. Mở [trang đăng ký](http://localhost:5173/register), tạo tài khoản với mật khẩu ít nhất 6 ký tự và đăng nhập.
2. Mở [cửa sổ chat](http://localhost:5173/chat), hỏi: **“Làm thế nào để đặt món ăn trực tuyến trên Shop Meal?”** Đối chiếu với mục `faq-order-001` trong [dữ liệu FAQ](data/faq/faq_order.json).
3. Thử hỏi: **“Có đồ uống nào dưới 50.000 đồng?”** Dữ liệu thực đơn mặc định nằm tại [food.json](data/products/food.json).

### 5. Dừng và chạy lại

```powershell
docker compose down
docker compose up -d
```

Lệnh `down` giữ dữ liệu trong các volume. Sau khi sửa mã nguồn hoặc cấu hình build, dùng `docker compose up -d --build`. Tránh thêm `-v` vào lệnh `down` nếu cần giữ tài khoản, hội thoại, chỉ mục và bộ nhớ đệm mô hình.

## Cấu hình chatbot

Sửa `.env` ở thư mục gốc, sau đó chạy `docker compose up -d --build`. Xem đầy đủ các biến và giá trị mẫu trong [.env.example](.env.example).

| Nhu cầu | Cấu hình |
| --- | --- |
| Truy xuất dữ liệu, trả lời bằng mẫu | `RAG_ENABLED=true`, `LLM_ENABLED=false`. Đây là cấu hình mẫu; embedding chạy trên CPU. |
| Sử dụng LLM | `RAG_ENABLED=true`, `LLM_ENABLED=true`; đặt `LLM_MODEL`, `LLM_BASE_URL` và `LLM_API_KEY` theo nhà cung cấp. URL gốc phải tương thích API chat completions; dịch vụ tự nối `/chat/completions`. |
| Thử giao diện với câu trả lời mô phỏng | `RAG_ENABLED=false` trước khi build. Chế độ này bỏ qua tải mô hình và không thực hiện RAG thật. |
| Đổi nguồn thực đơn | Đặt `PRODUCT_SOURCE=service`, cấu hình `PRODUCT_SERVICE_URL` và cập nhật chỉ mục. Mặc định dùng `file`. |
| Tra cứu đơn hàng | Cấu hình `ORDER_SERVICE_URL` trỏ đến Order Service có thể xác thực JWT của người dùng. |
| Đăng nhập Google | Đặt `CLIENT_ID`, `CLIENT_SECRET` và `REDIRECT_URL=http://localhost:5173/authenticate`; xem [hướng dẫn giao diện](chat-ui/README.md). |
| Tạo quản trị viên | Đặt `ADMIN_PASSWORD` để Spring tạo tài khoản `admin` khi tài khoản chưa tồn tại. Thay đổi biến này không đặt lại mật khẩu tài khoản cũ. |

Product Service và Order Service không được Compose khởi chạy. Nếu chúng chạy trực tiếp trên Windows, dùng `host.docker.internal` từ bên trong container; trình duyệt vẫn dùng `localhost` để truy cập giao diện.

## Quản lý kho tri thức

Dữ liệu mẫu nằm trong [FAQ](data/faq/), [chính sách](data/policies/) và [thực đơn](data/products/food.json). Có thể bổ sung tài liệu theo hướng dẫn trong [ingestion](mb_03_ingestion/app/ingestion/README.md).

Sau khi thay đổi dữ liệu, cập nhật phần thay đổi và kiểm tra chỉ mục khi chatbot đang chạy với RAG:

```powershell
docker compose exec chatbot python -m mb_03_ingestion.app.ingestion.cli incremental
docker compose exec chatbot python -m mb_03_ingestion.app.ingestion.cli verify
```

Lệnh `verify` trả `status` là `ok` nếu kiểm tra thành công. Khi đổi mô hình embedding hoặc số chiều vector, cập nhật đồng thời `EMBEDDING_MODEL` và `EMBEDDING_DIM` trong `.env`, sau đó tạo lại toàn bộ chỉ mục:

```powershell
docker compose --profile ingest run --rm --build ingestion
docker compose up -d --build
```

## Kiểm thử và phát triển

Với Python 3.12, tạo môi trường ảo tại thư mục gốc và chạy kiểm tra:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -m "not integration"
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy mb_01_api/app mb_02_embedding/app mb_03_ingestion/app
```

- **Giao diện:** cần Node.js 22.13 trở lên. Trong `chat-ui/`, chạy `npm ci`, sau đó dùng `npm test`, `npm run lint` và `npm run build`.
- **Spring Boot:** cần JDK 25. Trong `mb_01_api/chat-server/`, chạy `.\mvnw.cmd test`; kiểm thử sử dụng H2 trong bộ nhớ.
- **Đánh giá và dữ liệu:** xem [tests](tests/README.md), [công cụ](scripts/README.md) và thư mục `training/`.

## Xử lý sự cố

| Hiện tượng | Cách kiểm tra |
| --- | --- |
| Không nhận diện `python` | Nếu đã cài Python Launcher, thử `py -3.12 scripts/init_env.py`. |
| Thiếu biến cấu hình hoặc MySQL báo `Access denied` | Kiểm tra `.env`; với volume cũ, dùng lại mật khẩu đã tạo cơ sở dữ liệu. |
| Cổng đã được sử dụng | Kiểm tra bằng `Get-NetTCPConnection -State Listen -LocalPort 5173`, thay `5173` bằng cổng được báo lỗi. |
| `migrate` thoát với mã khác 0 | Xem `docker compose logs --tail 100 mysql migrate`. |
| Chatbot chưa sẵn sàng hoặc trả `503` | Xem `docker compose logs --tail 100 chatbot qdrant`; kiểm tra MySQL, việc tải mô hình và chỉ mục Qdrant. |
| Không mở được giao diện | Xem `docker compose ps -a` và `docker compose logs --tail 100 chat-server chat-db chat-ui`. Giao diện chờ các dịch vụ phụ thuộc sẵn sàng. |

## Tài liệu bổ sung

- [Kiến trúc hệ thống](docs/ARCHITECTURE.md)
- [Hợp đồng API](docs/CONTRACTS.md)
- [Quyết định thiết kế](docs/DECISIONS.md) và [bảo mật](docs/SECURITY.md)
- [Giao diện React](chat-ui/README.md) và [máy chủ Spring Boot](mb_01_api/chat-server/README.md)
- [Nạp dữ liệu và lập chỉ mục](mb_03_ingestion/app/ingestion/README.md)
- [Phân công](docs/manager.md) và [hướng dẫn chuyển từ phiên bản cũ](docs/MIGRATION_FROM_V1.md)
