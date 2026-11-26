# Benchmark & Observability Report — Day 14

**Họ tên:** Nguyễn Minh Quân  
**Ngày chạy:** 27/11/2026  
**Môi trường:** Windows + WSL2 Ubuntu, Docker Desktop; cấu hình CPU/RAM không ghi nhận riêng trong lúc chạy.

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | < 500 ms | Đủ nhanh cho tương tác hỏi đáp; đồng thời phát hiện rõ tail latency khi mock LLM trả lời chậm. |
| Error rate `/ask` | < 2% | Giới hạn lỗi ở mức thấp nhưng vẫn chấp nhận một lượng nhỏ lỗi mô phỏng 503. |
| Accuracy trên golden dataset | ≥ 80% | Đây là ngưỡng quality gate của bộ eval; bản sửa cuối đạt 100%. |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---:|---:|---:|---:|---:|---|
| 1 | 4.34 | 193.5 | 222.1 | 1702.2 | 1.00% | PASS |
| 10 | 36.08 | 188.5 | 224.6 | 1699.9 | 1.00% | PASS |
| 50 | 103.99 | 196.6 | 260.6 | 1719.5 | 1.00% | PASS |
| 100 | 63.26 | 318.3 | 2750.8 | 2912.6 | 2.33% | FAIL |

**Nhận xét:** RPS không tăng tuyến tính theo concurrency. RPS tăng tốt từ concurrency 1 lên 50, nhưng giảm từ 103.99 xuống 63.26 req/s tại concurrency 100. Ở mức 100, hệ thống bị quá tải hoặc tranh chấp tài nguyên, làm p95 tăng lên 2750.8 ms và error rate tăng lên 2.33%. Điểm vận hành phù hợp trong phép đo này nằm ở khoảng concurrency 50.

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---:|---:|---:|
| 0 | 191.8 | 218.9 | 225.1 |
| 0.03 (mặc định) | 245.0 | 228.7 | 1695.5 |
| 0.1 | 305.9 | 1684.1 | 1708.0 |

**Nhận xét:** p99 là chỉ số nhạy nhất khi chỉ có một tỷ lệ nhỏ request chậm: với `MOCK_SLOW_RATE=0.03`, p95 vẫn chỉ là 228.7 ms nhưng p99 đã tăng lên 1695.5 ms. Khi slow rate tăng lên 0.1, p95 cũng tăng mạnh lên 1684.1 ms. Không nên chỉ đặt SLO theo average vì một số request rất chậm có thể bị che khuất bởi phần lớn request nhanh.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---:|---:|---:|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100.0% (23/23) |
| Avg tokens / câu | 57.8 | 109.0 | 113.9 |
| Tổng cost (USD) | 0.000414 | 0.000760 | 0.000792 |
| Cost / câu đúng (USD) | 0.00041355 | 0.00003619 | 0.00003445 |
| Quality gate | FAIL | PASS | PASS |

**Những câu v2 trả lời sai ban đầu và cách sửa:**

| ID | Keyword bị thiếu | Đã sửa gì |
|---|---|---|
| `security-02` | JWT, API key, xác thực | Bổ sung mục kiến thức phân biệt JWT có chữ ký, claim và hạn sử dụng với API key là chuỗi bí mật tĩnh. |
| `scaling-03` | Kubernetes HPA, Horizontal Pod Autoscaler | Bổ sung mục kiến thức về HPA và cách scale pod theo CPU, memory hoặc custom metrics. |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:** Agent v2 sau sửa KB tăng accuracy từ 4.3% lên 100%, nhưng p95 latency tăng từ 186.5 ms lên 223.2 ms, số token trung bình tăng từ 57.8 lên 113.9 và tổng cost tăng từ 0.000414 USD lên 0.000792 USD. Tuy nhiên cost trên mỗi câu đúng giảm mạnh từ 0.00041355 xuống 0.00003445 USD vì số câu đúng tăng từ 1 lên 23. Đây là trade-off có lợi: tổng chi phí và latency tăng nhẹ nhưng chất lượng và hiệu quả chi phí trên câu đúng tăng rõ rệt.

---

## 4. Observability stack (production)

### 4.1 Screenshot

- [x] Dashboard Grafana khi đang có tải: `screenshots/grafana-dashboard.png`
- [x] Một trace chậm trong Jaeger: `screenshots/jaeger-slow-trace.png`
- [x] Một trace lỗi trong Jaeger: `screenshots/jaeger-error-trace.png`
- [x] Trang Alerts của Prometheus có alert firing: `screenshots/prometheus-alert-firing.png`

### 4.2 Thí nghiệm “phá hệ thống”

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | Không quan sát thấy `AgentHighErrorRate` duy trì trạng thái firing trong cửa sổ quan sát | Không ghi nhận chính xác | Locust Failures và error-rate |
| B | `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` | Không bấm giờ riêng; alert xuất hiện sau cửa sổ đánh giá của rule | Latency p95 và Locust response time |
| C | `LLM_MODEL=mock-llm-large` | Không chạy thí nghiệm này | N/A | N/A |
| D | `docker pause` 1 instance | `AgentInstanceDown` | Không bấm giờ riêng; alert xuất hiện sau cửa sổ đánh giá của rule | Prometheus Alerts và target availability |
| E | `AGENT_VERSION=v1` | Không có alert hạ tầng; quality gate FAIL | Eval phát hiện ngay sau khi hoàn tất 23 test case | Accuracy và regression report |

**Thí nghiệm E không làm alert hạ tầng firing. Cách phát hiện trong production:** chạy golden-dataset evaluation định kỳ và canary evaluation cho mỗi phiên bản; theo dõi accuracy, task-success rate, tỷ lệ escalation, phản hồi người dùng và regression theo từng test case. Pipeline phát hành phải chặn phiên bản nếu accuracy dưới 80% hoặc xuất hiện regression. Trong thử nghiệm, khi so v1 với baseline v2, quality gate trả exit code 1 và phát hiện 20 câu regression.

### 4.3 Debug bằng trace

Trace chậm được lưu tại `screenshots/jaeger-slow-trace.png`.

- `trace_id`: không chép riêng khi chạy; bằng chứng được lưu trực tiếp trong screenshot Jaeger.
- Tổng thời gian: khoảng 1.7 giây theo trace và tail-latency report.
- Span chiếm nhiều thời gian nhất: span gọi mock LLM.
- Nguyên nhân: nhánh mô phỏng slow request làm thời gian xử lý LLM tăng mạnh, trong khi các span HTTP và middleware nhỏ hơn nhiều.

Không lưu riêng dòng structured log chứa đúng `trace_id`; vì vậy không điền một dòng log giả. Có thể truy ngược bằng `x-trace-id` trong response header và tìm cùng ID trong Jaeger hoặc container logs.

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---:|---:|---:|---:|---:|
| 1 | 65.68 | 190 | 270 | 1700 | 76/7858 (0.97%) |
| 3 | 66.05 | 190 | 230 | 1700 | 70/7871 (0.89%) |

**Giải thích kết quả:** Scale từ 1 lên 3 instance cải thiện p95 từ 270 ms xuống 230 ms và giảm failure rate từ 0.97% xuống 0.89%, nhưng RPS chỉ tăng từ 65.68 lên 66.05. Vì vậy scale ngang không làm throughput tăng đáng kể. Nút thắt chính nằm ở độ trễ mock LLM và các request chậm khoảng 1.7 giây, không nằm ở số lượng tiến trình agent. Muốn tăng throughput cần tối ưu hoặc song song hóa lớp LLM, dùng timeout/circuit breaker và giới hạn concurrency phù hợp.

---

## 6. Kết luận

Ba điều học được về benchmark và observability:

1. Average latency không đủ để đánh giá trải nghiệm người dùng; p95 và p99 phát hiện rõ tail latency và tình trạng quá tải.
2. Scale nhiều instance chỉ hữu ích khi bottleneck nằm ở compute của agent. Nếu bottleneck nằm ở LLM hoặc dịch vụ ngoài, RPS có thể gần như không tăng.
3. Monitoring hạ tầng không phát hiện được mọi regression chất lượng. Cần kết hợp metrics, logs, traces, alerts và golden-dataset evaluation.

Nếu đưa agent lên production thật, tôi sẽ bổ sung:

- Accuracy và task-success rate theo phiên bản, nhóm câu hỏi và model.
- Token/cost theo user, endpoint và model.
- Timeout rate, retry rate và circuit-breaker state của LLM.
- Queue depth, số request đang xử lý và saturation theo instance.
- Alert khi cost tăng bất thường nhưng accuracy hoặc task-success không tăng.
- Alert regression khi canary version có accuracy thấp hơn baseline.
- Dashboard so sánh p50, p95, p99, error rate và cost giữa các phiên bản.