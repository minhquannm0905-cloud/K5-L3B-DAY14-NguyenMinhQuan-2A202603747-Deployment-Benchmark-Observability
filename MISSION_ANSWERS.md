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

## Part 4 — API Security

### Exercise 4.1 — API key authentication

API key được đọc từ biến môi trường `AGENT_API_KEY` và kiểm tra qua header `X-API-Key` trong dependency `verify_api_key`.

Kết quả kiểm tra:

```text
Không có X-API-Key  → HTTP 401 Unauthorized
X-API-Key sai       → HTTP 403 Forbidden
X-API-Key đúng      → HTTP 200 OK
```

Response khi thiếu key:

```json
{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
```

Response khi key sai:

```json
{"detail":"Invalid API key."}
```

Response khi key đúng:

```json
{"question":"Hello","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```

Để rotate key, tạo key mới trong secret manager hoặc biến môi trường của nền tảng, cập nhật client, sau đó thu hồi key cũ. Không sửa hoặc commit key trong source code.

### Exercise 4.2 — JWT authentication

JWT flow:

1. Client gửi username và password tới `POST /auth/token`.
2. Server xác thực tài khoản và tạo JWT có `sub`, `role`, thời điểm phát hành và thời điểm hết hạn.
3. Client gửi token trong header `Authorization: Bearer <token>`.
4. Server kiểm tra chữ ký và hạn sử dụng trước khi cho phép gọi `/ask`.

Tài khoản demo đã dùng: `student`. Token được che và không ghi vào báo cáo.

Kết quả:

```text
POST /ask không có token → HTTP 401 Unauthorized
POST /ask có JWT hợp lệ  → HTTP 200 OK
```

### Exercise 4.3 — Rate limiting

Ứng dụng sử dụng thuật toán sliding window. Mỗi user có một deque chứa timestamp của các request trong 60 giây gần nhất; timestamp cũ được loại bỏ trước khi kiểm tra giới hạn.

Giới hạn:

- User `student`: 10 request/60 giây.
- Admin: 100 request/60 giây.

Kết quả vòng lặp:

```text
Các request đầu → HTTP 200
Khi vượt giới hạn → HTTP 429 Too Many Requests
```

Admin không bỏ qua hoàn toàn rate limit mà có hạn mức cao hơn user. Response 429 có `Retry-After` và các header `X-RateLimit-*`.

### Exercise 4.4 — Cost guard

Rate limit bảo vệ số request trong một khoảng thời gian, còn cost guard bảo vệ tổng chi phí token. Cần cả hai vì nhiều request nhỏ có thể vượt rate limit, trong khi một số request lớn vẫn có thể tiêu nhiều ngân sách dù tốc độ gọi thấp.

Cost guard hiện tại:

- Ngân sách mỗi user: 1 USD/ngày.
- Ngân sách toàn hệ thống: 10 USD/ngày.
- Cảnh báo khi user dùng từ 80% ngân sách.
- Kiểm tra ngân sách trước khi gọi LLM.
- Ghi nhận input token, output token và chi phí sau mỗi request.
- Vượt ngân sách user trả HTTP 402.
- Vượt ngân sách toàn hệ thống trả HTTP 503.
- Usage được tách theo ngày và tự tạo record mới khi sang ngày khác.

Trong hệ thống nhiều instance, rate limit và cost usage phải được lưu trong Redis hoặc database thay vì RAM để mọi instance nhìn thấy cùng một trạng thái.
docker compose -p k5-day14-scaling down

## Part 6 — Production-ready AI Agent

### Kết quả production readiness

- Kết quả: **PASS 12/12**
- Tổng kiểm tra: **41/41 checks passed**
- Docker image: **66 MB**, nhỏ hơn giới hạn 500 MB.
- Dockerfile sử dụng multi-stage build, base image `python:3.11-slim` và user non-root.
- Container có `HEALTHCHECK` và dừng êm bằng SIGTERM.
- Thời gian `docker stop`: khoảng **0,8 giây**, exit code `0`.
- Docker Compose gồm agent và Redis.
- `/health` luôn phản ánh liveness.
- `/ready` trả `503` khi Redis không sẵn sàng.
- `/ask` được bảo vệ bằng `X-API-Key`.
- Rate-limit lưu state trong Redis và vẫn giữ sau khi agent restart.
- Cost guard trả HTTP `402` khi hết ngân sách.
- Cấu hình được đọc từ environment variables.
- Log ứng dụng được xuất dưới dạng JSON.
- Có cấu hình Railway và ứng dụng đọc cổng từ biến `PORT`.

### Kết luận

Agent đã đáp ứng đầy đủ các yêu cầu production readiness của Part 6. Kết quả cuối:

`Result: 12/12 tiêu chí đạt · 41/41 checks passed`

`PASS 12/12 — PRODUCTION READY`