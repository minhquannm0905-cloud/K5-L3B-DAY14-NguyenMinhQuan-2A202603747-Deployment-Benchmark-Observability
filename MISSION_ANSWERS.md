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