# Báo cáo thực hành — AI Gateway, MCP, A2A & Agent Runtime

- **Học viên:** Mai Đăng Khương (`2A202603627`)
- **Khóa học:** K5-CS-Track02-Day08 — AI Gateway, MCP, A2A & Agent Infras
- **Repository:** `https://github.com/dangkhuong14/K5-CS-Track02-Day08-2A202603627-MaiDangKhuong-AI-Gateway-MCP-A2A-Infras`

---

## 1. Phần Lab 05 — Weather Agent (Google ADK + Remote MCP Server)

- **MCP Server (`05-lab/mcp-server/weather.py`)**: Chạy thành công bằng `uv run python weather.py` qua giao thức Streamable HTTP tại `http://localhost:8085/mcp`, kết nối WeatherAPI.com (`HTTP 200 OK`, truy vấn thành công thời tiết thực tế như `Hanoi: 23.2°C, Light drizzle`) và cung cấp 3 tools: `get_current_weather`, `get_forecast`, `health_check`.
- **ADK Client (`05-lab/mcp-client/weather_agent/agent.py`)**: Cấu hình kết nối `McpToolset` qua `StreamableHTTPConnectionParams` tới `http://localhost:8085/mcp`, sử dụng model `gemini-3.5-flash-lite` và chạy giao diện ADK Web UI thành công tại `http://localhost:8000`.
- **Mở rộng Lab 01 & 02**:
  - `01-function-calling/weather_function_calling.py`: Tích hợp Open-Meteo API thật (`get_weather`, `get_weather_forecast`) qua chuẩn OpenAI-compatible SDK.
  - `02-mcp-basics/weather_server.py` & `weather_client.py`: Thiết kế Mock DB 8 thành phố Việt Nam, seed sẵn 30 ngày dự báo và bổ sung tool `@mcp.tool() get_forecast(city, days)`.

---

## 2. Phần Bài tập tự chấm (`assignments/`)

Chạy bộ chấm điểm tự động bằng lệnh:

```powershell
cd assignments
..\.venv\Scripts\python.exe grade.py
```

### Kết quả chấm điểm (`python grade.py`)

```text
  A1  Agent Card & task một lượt                    8/8  test    15.0 / 15
  A2  Task nhiều lượt & huỷ task                    7/7  test    20.0 / 20
  A3  Router khám phá & giao việc                   9/9  test    15.0 / 15
  R1  Durable execution bằng journal                8/8  test    15.0 / 15
  R2  Idempotency ledger & đối soát                 8/8  test    15.0 / 15
  R3  LangGraph duyệt qua restart                   8/8  test    20.0 / 20
  C   Tổng hợp: agent A2A sống qua restart (+)      6/6  test    20.0 / 20
  ------------------------------------------------------------------------
  Điểm chính: 100.0 / 100        Điểm cộng (bài tổng hợp): 20.0 / 20
```

### Tóm tắt triển khai theo từng Checkpoint

| Checkpoint | File triển khai | Nội dung chính | Kết quả |
|---|---|---|---|
| **A1** | `assignments/a2a/a1-agent-card/shipping_agent.py` | Khai báo `AgentCard` (JSONRPC v1.0, `shipping.track`) và xử lý task 1 lượt (`COMPLETED` kèm JSON + text artifact, `FAILED`, `REJECTED`). | 8/8 test (15/15) |
| **A2** | `assignments/a2a/a2-multi-turn/reschedule_agent.py` | Validate ngày `YYYY-MM-DD`, quản lý session theo `task.id`, luồng `INPUT_REQUIRED` nhiều lượt (tối đa 3 lần nhập sai), và hỗ trợ `cancel()` sang `CANCELED`. | 7/7 test (20/20) |
| **A3** | `assignments/a2a/a3-router/router.py` | `AgentRouter` khám phá Agent Card qua HTTP, bỏ qua URL chết (`unreachable`), chặn trùng skill (`DuplicateSkillError`), tìm theo skill/tag, tái sử dụng client và giữ task affinity qua `task_owner`. | 9/9 test (15/15) |
| **R1** | `assignments/agent-runtime/r1-durable-journal/durable.py` | Bảng `journal(run_id, seq, name, result)` trên SQLite, replay kết quả đã lưu sau crash, `now()` đi qua journal và phát hiện sai thứ tự bước (`NonDeterminismError`). | 8/8 test (15/15) |
| **R2** | `assignments/agent-runtime/r2-idempotency-ledger/ledger.py` | Key tất định `workflow_id:step`, ghi trạng thái `pending` trước side effect, phát hiện `IdempotencyConflict` khi khác payload, đối soát `find_by_reference(key)` sau crash kể cả khi quá TTL 24h. | 8/8 test (15/15) |
| **R3** | `assignments/agent-runtime/r3-langgraph-approval/approval_graph.py` | Graph 5 node (`validate`, `notify`, `approval`, `refund`, `reject`), tách `notify` khỏi `approval` để tránh gửi lặp khi resume `interrupt()`, `thread_id = user_id:handle`, checkpoint `SqliteSaver`, và `idempotency_key = thread_id:refund`. | 8/8 test (20/20) |
| **C (Capstone)** | `assignments/capstone/durable_refund_agent.py` | Thay `InMemoryTaskStore` bằng `DatabaseTaskStore` (`sqlite+aiosqlite`), lưu trạng thái chờ duyệt trong bảng `pending_approvals` và dùng `idempotency_key = f"{task_id}:issue_refund"` để agent A2A sống qua nhiều lần restart. | 6/6 test (+20/20) |
