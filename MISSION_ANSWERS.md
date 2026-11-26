# Day 14 Lab — Mission Answers

- Student: Nguyen Minh Quan
- Student ID: 2A202603747
- Class: L3B

## Part 1 — Localhost vs Production

### Exercise 1.1 — Anti-patterns found

1. API key được hardcode trực tiếp trong source code, nên có thể bị lộ khi push lên GitHub.
2. Database URL chứa tài khoản và mật khẩu được hardcode.
3. Cấu hình `DEBUG` và `MAX_TOKENS` nằm cứng trong code thay vì đọc từ biến môi trường.
4. Ứng dụng dùng `print()` thay vì structured logging.
5. Log debug in cả API key, làm lộ secret trong hệ thống log.
6. Không có endpoint health check để nền tảng phát hiện tiến trình lỗi.
7. Host `localhost` và port `8000` bị cố định nên khó triển khai trên cloud hoặc container.
8. `reload=True` được bật cứng, không phù hợp với môi trường triển khai.
9. Không có quy trình graceful shutdown để hoàn thành request đang xử lý trước khi dừng.

### Exercise 1.2 — Develop version

Lệnh kiểm tra:

```bash
curl -X POST "http://localhost:8000/ask?question=Hello"
```

Kết quả:

```json
{"answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```
## Part 2 — Docker

### Exercise 2.1 — Dockerfile cơ bản

1. Base image là `python:3.11`, bản Python đầy đủ.
2. Working directory bên trong container là `/app`.
3. `requirements.txt` được copy trước source code để tận dụng Docker layer cache. Khi chỉ sửa source code mà dependencies không đổi, Docker không cần cài lại toàn bộ package.
4. `CMD` cung cấp command mặc định và có thể bị thay thế khi chạy `docker run`. `ENTRYPOINT` xác định executable chính cố định; tham số truyền sau tên image thường được nối vào entrypoint.

### Exercise 2.2 — Build và chạy image develop

Lệnh build:

```bash
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
```

Kích thước đo bằng `docker images my-agent:develop`:

- Disk usage: **1,67 GB**
- Content size: **426 MB**

Kiểm tra API:

```bash
curl -X POST "http://localhost:8000/ask?question=What%20is%20Docker%3F"
```

Kết quả:

```json
{"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
```

Endpoint `/health` trả `HTTP/1.1 200 OK`.

### Exercise 2.3 — Multi-stage build

Stage builder dùng `python:3.11-slim`, cài `gcc`, `libpq-dev` và các Python dependencies vào `/root/.local`. Stage này chỉ phục vụ quá trình build và không được dùng để triển khai.

Stage runtime dùng một image `python:3.11-slim` mới, chỉ copy các package đã cài và source code cần thiết. Image chạy bằng user không có quyền root là `appuser`.

Kích thước image:

| Image | Disk usage | Content size |
| --- | ---: | ---: |
| Develop | 1,67 GB | 426 MB |
| Production multi-stage | 240 MB | 57,4 MB |
| Mức giảm | 85,6% | 86,5% |

Image production nhỏ hơn vì compiler, package manager cache và build tools chỉ nằm trong builder stage, không được copy vào runtime stage.

Kết quả kiểm tra image production:

- `GET /health`: HTTP 200.
- `GET /ready`: HTTP 200, `{"ready":true}`.
- `POST /ask`: HTTP 200.

### Exercise 2.4 — Docker Compose stack

Các service thực tế đã chạy:

- `nginx`: reverse proxy và cổng vào tại port 80/443.
- `agent`: FastAPI agent tại port 8000 trong internal network.
- `redis`: cache và nơi lưu state dùng chung.
- `qdrant`: vector database phục vụ RAG.

Sơ đồ:

```text
Client
  |
  v
Nginx :80/:443
  |
  v
Agent :8000
  |          |
  v          v
Redis      Qdrant
```

Các service giao tiếp qua Docker network `internal`. Redis và Qdrant không mở cổng trực tiếp ra host. Dữ liệu của chúng được lưu trong named volumes `redis_data` và `qdrant_data`.

Kết quả gọi qua Nginx:

```text
GET /health → HTTP 200
POST /ask   → HTTP 200
```

Kết quả `/ask`:

```json
{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

Nginx bổ sung các security header như `X-Frame-Options: DENY` và `X-Content-Type-Options: nosniff`.