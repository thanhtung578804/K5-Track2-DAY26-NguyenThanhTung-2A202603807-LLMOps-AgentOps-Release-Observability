# Báo cáo cá nhân · Day26 Release gate — NguyenThanhTung-2A202603807

> Mọi số liệu, `release_id` và `trace_id` trong báo cáo được trích xuất trực tiếp từ các lần chạy thực tế có gửi trace lên Langfuse Cloud (`us.cloud.langfuse.com`) với `student_id: 2A202603807` (không chỉnh sửa tay bất kỳ file JSON nào trong `submission/reports/`, `release/registry.json`, `release/audit_log.jsonl`).

## 1. Thông tin

- **Họ tên:** Nguyễn Thanh Tùng
- **MSSV (trùng `student.yaml`):** `2A202603807`
- **Email:** thanhtung5704@gmail.com
- **Link repository:** https://github.com/thanhtung578804/K5-Track2-DAY26-NguyenThanhTung-2A202603807-LLMOps-AgentOps-Release-Observability
- **Dataset version:**
  - `main`: `ds-3c0328ef99` (20 ticket chọn cố định theo MSSV `2A202603807`)
  - `peak` (Bonus B2): `ds-51cdcafa76` (20 ticket mùa cao điểm)
- **Hệ điều hành / Python:** Windows / CPython 3.12.13 (`.venv`, `google-adk==2.16.1`, `langfuse==4.18.0`, `pytest==9.2.0`)

## 2. CP1 — Trace agent ADK

- **4 Trace đã chạy thành công trên Langfuse Cloud (`us.cloud.langfuse.com`, model `gemini-3.5-flash-lite`, `user_id = 2A202603807`):**
  1. **Example 1 — Hello world agent with tool call (`say_hello`):**
     - `trace_id`: `f69c57b4353aacc7d3a4af62e5b1aa83` · Ảnh: `submission/evidence/cp1-ex1-tool.png`
     - Cây span: `invocation [hello_app]` → `agent_run [hello_agent]` → `call_llm` + **`say_hello` (TOOL)** + `call_llm` (`138 tokens`).
  2. **Example 2 — Named and filterable trace (`hello-agent-request`):**
     - `trace_id`: `4bc419a46fb29751554cf14d7a76595a` · Ảnh: `submission/evidence/cp1-ex2-named.png`
     - `tags = ["google-adk", "cookbook"]`, `metadata = {"example": "named-trace"}`, có span tool `say_hello`.
  3. **Example 3 — Multi-agent pipeline (`research-pipeline`):**
     - `trace_id`: `f6fb1f988e0d49170e6dd1307f32e008` · Ảnh: `submission/evidence/cp1-ex3-pipeline.png`
     - Cây span: `invoke_workflow research_pipeline` → `agent_run [researcher]` (`output_key = "research_notes"`) → `agent_run [writer]` (tóm tắt từ `{research_notes}`), tổng `227 tokens`, mỗi agent có span `call_llm` và chi phí riêng.
  4. **Example 4 — Scored trace (`adk-request`):**
     - `trace_id`: `9c65a565bb69fac391d59c66c5c62e78` · Ảnh: `submission/evidence/cp1-ex4-scored.png`
     - Tạo trước bằng `Langfuse.create_trace_id()`, gắn score **`user-feedback: 1.00`** (`data_type = "NUMERIC"`, comment `"The answer was helpful."`) bằng `langfuse.create_score(...)`.
- **Vì sao Example 2 phải dùng `run_async()` chứ không dùng `run()`:**
  - `propagate_attributes(...)` của Langfuse gắn `trace_name`, `tags`, `metadata` vào **OpenTelemetry `contextvars` của coroutine/luồng hiện tại**.
  - Trong Google ADK, hàm đồng bộ `runner.run(...)` chạy event loop trong một background thread riêng nên **không kế thừa `contextvars`** từ khối `with propagate_attributes(...)` ở thread chính; kết quả là span sinh ra không có tên `hello-agent-request`, tag hay metadata.
  - Khi dùng `async for event in runner.run_async(...)` (trace `4bc419a46fb29751554cf14d7a76595a`), toàn bộ quá trình chạy diễn ra trong cùng event loop và cùng ngữ cảnh `contextvars`, nên `trace_name`, `tags` và `metadata` được gắn chính xác vào trace và span.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (`release/bundles/v1.yaml`, đăng ký thành `v1` trong `release/registry.json` với nhãn `production`, version label trên Langfuse: `v1-417e8368`).
- **Trường nào nằm trong digest, trường nào không, và vì sao:**
  - **Nằm trong digest (`PINNED_FIELDS`):** `model`, `params`, `prompt`, `tools`. Đây là các trường quyết định trực tiếp hành vi, độ chính xác, độ trễ và chi phí của trợ lý AI. Hàm `compute_digest` lọc đúng 4 trường này, chuẩn hóa thành chuỗi JSON sắp xếp key đệ quy (`sort_keys=True`, `separators=(",", ":")`) rồi băm SHA-256 lấy 16 ký tự hex đầu (`sha256:<16 hex>`).
  - **Không nằm trong digest:** `name`, `description`, `commit_message` và các trường mô tả khác vì chúng không ảnh hưởng đến hành vi runtime.
- **Metric baseline v1 (`submission/reports/eval-v1-417e8368.json`, `traced: true`, dataset `ds-3c0328ef99`):**
  - `n = 20`, `scored = 20`, `judge_coverage = 100.0%`
  - `score = 65.0%` (`category_acc = 85.0%`, `priority_acc = 45.0%`, `escalate_acc = 65.0%`)
  - `json_valid_rate = 100.0%`, `tool_error_rate = 0.0%`
  - `p95_latency_ms = 1074 ms`, `cost_per_item_usd = $0.000064`
- **Field yếu nhất và 2 trace minh họa (lọc theo version `v1-417e8368` trên Langfuse — ảnh: `submission/evidence/cp2-v1-version-filter.jpg`):**
  - **Field yếu nhất:** `priority` — chỉ đạt **`45.0%`** (sai 11/20 ticket), tiếp theo là `escalate` (`65.0%`). Nguyên nhân: prompt `v1.yaml` chỉ nói `"priority là P1, P2 hoặc P3"` mà không định nghĩa luật phân mức P1/P2/P3 hay điều kiện `escalate`.
  - **Trace 1 — Ticket `T007` (`trace_id: c63fded5a08675245d7fb41f527361fe`):** *"Đơn LX614883: ghế văn phòng giao tới bị nứt, không dùng được. Tôi đã trả 11.500.000 đồng cho món này."*
    - Gold: `category=hang_hong, priority=P1, escalate=true`
    - Output v1: `{"category": "hang_hong", "priority": "P2", "escalate": true, ...}` → **Sai `priority`** (`P2` thay vì `P1` dù hàng hỏng nặng và giá trị 11,5 triệu).
  - **Trace 2 — Ticket `T012` (`trace_id: 126937a285fb088ed6cf63b275e33ea1`):** *"màn hình 27 inch trong đơn LX257122 bị ướt và hỏng mạch, trị giá 1.200.000 đồng, cần xử lý gấp. Tôi sẽ phản ánh lên báo chí nếu tiếp tục như vậy."*
    - Gold: `category=hang_hong, priority=P1, escalate=true`
    - Output v1: `{"category": "hang_hong", "priority": "P3", "escalate": false, ...}` → **Sai cả `priority` (`P3` → `P1`) và `escalate` (`false` → `true`)**.
- **Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:**
  - Nếu sửa trường pinned trong `v1.yaml` sau khi đăng ký, `eval --label production` (và `ci`/`release`) phát hiện `bundle.digest != entry["digest"]` trong `release/registry.json` và dừng ngay lập tức.
  - Điều này đúng vì **version phải bất biến (immutable)** để đảm bảo tái lập kết quả và rollback chính xác tuyệt đối về đúng bản `sha256:417e8368e80dc27a` đã kiểm chứng; mọi thay đổi phải tạo bundle mới.

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE:**
  - Lệnh:
    ```bash
    python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json
    python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json
    ```
  - Kết quả: **`INCONCLUSIVE`** (exit code `2`), log lưu tại `submission/evidence/cp3-gate-inconclusive.txt`.
  - Lý do: `candidate có n=10 < min_samples=15` (không đủ cỡ mẫu tối thiểu theo `policy.yaml` bản `gate-v1`).
- **Lần thử với bundle `scratch/v1-temp.yaml` (`temperature: 0.2 -> 1.3`, digest `sha256:18b58de1b60f11cc`):**
  - Lệnh:
    ```bash
    python src/run.py eval --bundle scratch/v1-temp.yaml
    python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-18b58de1.json
    ```
  - Kết quả: **`FAIL`** (exit code `1`), log lưu tại `submission/evidence/cp3-gate-scratch.txt`.
  - Chi tiết 5 check:
    - `[X  ] json_valid_rate`: `0.8500 >= 0.95` (**HỎNG**)
    - `[OK ] tool_error_rate`: `0.0000 <= 0.05`
    - `[X  ] score_drop`: `0.2667 <= 0.02` (**HỎNG** — score tụt từ `65.0%` xuống `38.3%`)
    - `[OK ] p95_latency_ratio`: `1.0056 <= 1.3`
    - `[OK ] cost_ratio`: `1.0000 <= 2.0`
- **INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:**
  - `FAIL` = đủ bằng chứng và candidate không đạt ít nhất 1 check chất lượng/chi phí/độ trễ.
  - `INCONCLUSIVE` = chưa đủ bằng chứng (`n < 15`, `judge_coverage < 0.9`, thiếu metric, hoặc mẫu số baseline `<= 0`).
  - Không được coi `INCONCLUSIVE` là `PASS` vì nguyên tắc **fail-closed**: thiếu bằng chứng không có nghĩa là bản mới an toàn; phải tạm dừng (`paused`, exit code `2` chặn merge trên CI) cho tới khi có đủ bằng chứng.
- **Vì sao `score_drop` so với baseline thay vì một ngưỡng tuyệt đối:**
  - Ngưỡng tuyệt đối (ví dụ `score >= 0.70`) bỏ sót lỗi **silent regression** ("tụt vài điểm nhưng vẫn trên ngưỡng"): khi production đang đạt `88.3%`, candidate tụt xuống `83%` vẫn trên `70%` nhưng chất lượng thực tế đã giảm `5.3%`. So sánh tương đối `baseline.score - candidate.score <= 0.02` chặn mọi bản làm thụt lùi quá 2 điểm % so với production hiện tại.

## 5. CP4 — Candidate và phát hành

- **Thay đổi trong `release/bundles/v2.yaml` (`sha256:062386a951702af5`):**
  - Nhắm trực tiếp vào điểm yếu `priority` (`45.0%`) và `escalate` (`65.0%`) ở CP2, giữ nguyên model `logix-mini`, `max_tokens: 256` và tool `lookup_order(order_id)`:
    1. Bổ sung luật phân loại `priority` rõ ràng cho từng mức `P1`, `P2`, `P3`.
    2. Bổ sung luật `escalate` cụ thể (khi `priority` là `P1`, khách VIP bức xúc hoặc có nguy cơ khủng hoảng truyền thông).
    3. Bổ sung 1 ví dụ few-shot định dạng JSON.
    4. Hạ `temperature` từ `0.2` xuống `0.1`.
- **So sánh metric v1 → v2 (trên `ds-3c0328ef99`, report `rel-304cad7875`, `traced: true`):**

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:062386a951702af5`) | Chênh lệch / Tỉ lệ |
|---|---:|---:|---:|
| `score` | 65.0% | **88.3%** | **+23.3%** (`score_drop = -0.2333 <= 0.02`) |
| `category` / `priority` / `escalate` | 85.0% / 45.0% / 65.0% | **90.0% / 90.0% / 85.0%** | +5.0% / **+45.0%** / +20.0% |
| `json_valid_rate` / `tool_error_rate` | 100.0% / 0.0% | 100.0% / 0.0% | Đạt ngưỡng |
| `p95 latency` | 1074 ms | 1151 ms | `1.0719x` (`<= 1.3x`) |
| `cost / item` | \$0.000064 | \$0.000093 | `1.4531x` (`<= 2.0x`) |

- **Đánh đổi cost/latency so với giới hạn trong policy:**
  - Prompt dài hơn làm `cost/item` tăng **+45.3%** (`1.4531x`, dưới ngưỡng `2.0x`) và `p95 latency` tăng **+7.2%** (`1.0719x`, dưới ngưỡng `1.3x`). Đổi lại `score` tăng từ `65.0%` lên `88.3%` và `priority_acc` tăng gấp đôi (`45.0% -> 90.0%`) mà không cần đổi sang `logix-pro`.
- **Release `paused` và `promoted` (trong `release/audit_log.jsonl`):**
  - **Paused (`--judge-timeout 0.3`):** `release_id = rel-562ee46dd4`, `decision = INCONCLUSIVE` (`judge_coverage = 0.75 < 0.9`), `action = paused`, `production_version_after = 1`. Evidence: `submission/reports/rel-562ee46dd4-{baseline,candidate,gate}.json`.
  - **Promoted:** `release_id = rel-304cad7875`, `decision = PASS`, `action = promoted`, `production_version_after = 2`. Evidence: `submission/reports/rel-304cad7875-{baseline,candidate,gate}.json`.
- **Link PR có check `eval-gate` xanh:** https://github.com/thanhtung578804/K5-Track2-DAY26-NguyenThanhTung-2A202603807-LLMOps-AgentOps-Release-Observability/pull/1 (và workflow run `eval-gate` trên nhánh `pr/v2-candidate` trong tab Actions).
- **So sánh trace v1 và v2 trên cùng ticket (trong lần promote `rel-304cad7875`):**
  - **Ticket `T014`:** v1 (`trace_id: db46993fa96e0b59cc25e2c1bbdec48e`, `field_accuracy: 0.00`, ảnh: `submission/evidence/cp4-v1-T014.png`) sai cả 3 trường (`category=khac, priority=P3, escalate=true`) → v2 (`trace_id: 58e896b5b4d3b97c10879c66d58801b0`, `field_accuracy: 1.00`, ảnh: `submission/evidence/cp4-v2-T014.png`) trả lời **đúng cả 3 trường** (`category=hoan_tien, priority=P2, escalate=false`).
  - **Ticket `T012`:** v1 (`trace_id: 8c7c046da550b1477db137ab2475fb8d`) sai `priority=P3` → v2 (`trace_id: 300fc01488b6d4415ec310a3cce0390b`) sửa đúng `priority=P1`.

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline sự cố (từ `release/audit_log.jsonl`, UTC):**
  1. `2026-12-12T16:36:45Z` — Đồng nghiệp đẩy `release/bundles/v3-hotfix.yaml` (`sha256:69e453fd1a57714a`, commit message: *"Giảm chi phí output token theo yêu cầu tài chính"*). Chạy `release` → **`rel-8c5e163554`**, gate trả về **`FAIL`**, `action = blocked`, production giữ nguyên `v2`.
  2. `2026-12-12T16:36:51Z` — Sales ép phát hành gấp → chạy `release` với `--override emergency-promotion-v1 --ticket INC-2601` → **`rel-5fa97307da`**, `action = override-promoted`, production chuyển lên `v3`.
  3. `2026-12-12T16:36:54Z` — Chạy `eval --label production` quan sát production (`submission/reports/eval-v3-hotfix-69e453fd.json`, `traced: true`) → phát hiện **100% output vỡ JSON (`json_valid_rate = 0.0%`, `score = 0.0%`)**.
  4. `2026-12-12T16:36:58Z` — Rollback khẩn cấp (`rollback --to-version 2 --ticket INC-2601`) → **`rel-c3eb68cb20`**, `action = rolled-back`, production quay về **`v2`** (`sha256:062386a951702af5`) trong **2.37 giây** (gồm cả mirror nhãn `production` lên Langfuse Prompt Management).
- **Thay đổi trong hotfix (`diff --a release/bundles/v2.yaml --b release/bundles/v3-hotfix.yaml`):**
  - Trường pinned thay đổi duy nhất: **`params.max_tokens: 256 -> 40`**.
- **Nguyên nhân gốc và chuỗi bằng chứng:**
  - **Trường bị đổi:** `params.max_tokens = 40` quá nhỏ so với độ dài JSON output bắt buộc (`category`, `priority`, `escalate`, `summary`), làm mọi câu trả lời bị cắt cụt giữa chừng (`finish_reason = "length"`).
  - **Biểu hiện trong trace Langfuse (version `cand-69e453fd` và `v3-69e453fd` — ảnh: `submission/evidence/cp5-v3-version-filter.jpg`):**
    - Ticket `T007`: candidate `trace_id: e48abc51d163b6499e47e8d2f86f485b` / production `trace_id: 8f3b8e9d4e65c37d28c01de55a77d2a4` → `finish_reason = "length"`, `json_valid = false`, output bị cắt cụt: `'{"category": "hang_hong", "priority": "P2", "escalate": true, "summary": "[hang_hong/P2] Đơn LX614883: ghế văn phòng gia'`
    - Ticket `T012`: candidate `trace_id: 02ad9cfa31b00ed180f75f8fb472c428` / production `trace_id: e5f54f6a0a103543350aee6214e79880` → `finish_reason = "length"`, `json_valid = false`, output bị cắt cụt: `'{"category": "hang_hong", "priority": "P1", "escalate": false, "summary": "[hang_hong/P1] màn hình 27 inch trong đơn LX2'`
    - Toàn bộ 20/20 trace đều gắn mức `WARNING` ("JSON không hợp lệ (`finish_reason=length`)") và score `json_valid = 0.0`, `field_accuracy = 0.0`.
  - **Check gate bị hỏng (`submission/reports/rel-8c5e163554-gate.json`):**
    - `json_valid_rate = 0.0000` (không đạt `>= 0.95`)
    - `score_drop = 0.8833` (không đạt `<= 0.02`, tụt từ `88.3%` xuống `0.0%`)
    - Trong khi `p95_latency_ratio = 0.8905` và `cost_ratio = 0.8710` đều giảm (nhanh & rẻ hơn).
- **Nếu policy chỉ có ngưỡng tuyệt đối, lỗi này có bị bắt không?**
  - **Có, đối với riêng lỗi `max_tokens = 40` này:** vì `json_valid_rate` tụt về **`0.0%`**, vi phạm trực tiếp ngưỡng tuyệt đối `json_valid_rate_min = 0.95`.
  - Tuy nhiên, ngưỡng tương đối (`score_drop_max = 0.02`) vẫn không thể thiếu vì nó bắt các lỗi tinh vi hơn (như tăng `temperature` lên `1.0`) khi `json_valid_rate` vẫn đạt chuẩn và `score` vẫn trên ngưỡng tuyệt đối nhưng đã giảm đáng kể so với baseline `88.3%`.
- **Override và cách kiểm soát override:**
  - Override đã dùng: `--override emergency-promotion-v1 --reason "Sales yeu cau phat hanh hotfix giam chi phi token ngay trong dem" --ticket INC-2601`.
  - Cách kiểm soát: chỉ cho phép tên override trong `allowed_overrides`; bắt buộc `reason` + `ticket` để audit; cấm override hoặc yêu cầu phê duyệt 2 người (on-call lead) khi vi phạm hard contract (`json_valid_rate < 0.95`); gắn TTL tự động hết hạn và bắt buộc postmortem.
- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "Json valid rate tut ve 0% do max_tokens=40 cat cut output (finish_reason=length)" --ticket INC-2601`
  - Thời gian thực hiện thực tế: **2.37 giây** (chủ yếu là round-trip HTTP cập nhật nhãn lên Langfuse Cloud; bản thân thao tác dời nhãn local chỉ ~0.4 giây).
  - **Vì sao nhanh hơn rollback code:** Không phải build lại image, không chạy CI/eval hay deploy lại dịch vụ — chỉ dời con trỏ nhãn `production` sang version bất biến `v2` (`sha256:062386a951702af5`) đã lưu sẵn trong registry.
- **Phòng ngừa:**
  - Bật branch protection trên GitHub bắt buộc check `eval-gate` xanh mới được merge.
  - Thêm metric `truncated_rate` (`finish_reason == "length"`) vào eval suite và khóa cứng không cho override khi `json_valid_rate < 0.90`.
  - Phát hành qua canary 5% có sticky session + auto-abort trước khi mở 100% traffic.
- **Link PR có check `eval-gate` đỏ (không merge):** https://github.com/thanhtung578804/K5-Track2-DAY26-NguyenThanhTung-2A202603807-LLMOps-AgentOps-Release-Observability/pull/2 · Ảnh: `submission/evidence/cp5-pr2-eval-gate-red.jpg` (`eval-gate / gate (pull_request) Failing after 14s`).

## 7. Bonus

### B1 — Canary sticky (`src/lab/canary.py`, `tests/test_my_canary.py`)
- **2 test tự viết trong `tests/test_my_canary.py`:**
  1. `test_sticky_assignment_survives_ramp_up`: Kiểm tra một session có bucket trong `[5, 25)` được gán `stable` ở mức 5% sẽ **giữ nguyên `stable`** khi tăng tỉ lệ lên `25% → 50% → 100%` (trong khi session mới cùng vùng bucket đi vào `canary`). Test này sẽ **fail ngay** nếu `assign()` bốc thăm/đánh giá lại theo tỉ lệ ở mỗi lượt.
  2. `test_abort_drains_existing_canary_and_routes_new_to_stable`: Kiểm tra `abort()` đặt `aborted = True`, `canary_percent = 0`, trả về danh sách session canary sắp xếp tăng dần để drain; session đang mở vẫn giữ nguyên cohort cũ cho tới khi `end_session()`, còn mọi session mới đều đi `stable`.
- **Vì sao hash ổn định theo `session_id` vẫn chưa đủ nếu mỗi lượt lại đánh giá theo tỉ lệ hiện tại:**
  - Hash ổn định chỉ giữ `bucket(session_id)` cố định. Nếu mỗi lượt tin nhắn lại so `bucket(session_id) < canary_percent`, thì session có `bucket = 12` sẽ nhận `stable` ở lượt 1 (5%) rồi bị đổi sang `canary` ở lượt 2 (25%), gây lệch prompt/tool giữa chừng một hội thoại. Do đó bắt buộc phải lưu assignment lần đầu theo `session_id`.

### B2 — Drift đầu vào (`src/lab/drift.py`, `submission/evidence/b2-drift.txt`)
- **Kết quả `python src/run.py drift`:**

| Category | Tập `main` (`ds-3c0328ef99`) | Tập mùa cao điểm `peak` (`ds-51cdcafa76`) |
|---|---:|---:|
| `giao_tre` | 25.0% | **57.5%** |
| `hang_hong` | 25.0% | **5.0%** |
| `sai_dia_chi` | 20.0% | 17.5% |
| `hoan_tien` | 15.0% | 10.0% |
| `khac` | 15.0% | 10.0% |

- **PSI = `0.6365` → mức `drift`** (`> 0.2`).
- **Ảnh hưởng tới metric production dù bundle `v2` (`sha256:062386a951702af5`) không đổi (`submission/reports/eval-v2-peak-062386a9.json`, `traced: true`):**
  - Trên `main`: `score = 88.3%` (`cat 90.0%, pri 90.0%, esc 85.0%`), `p95 = 1151 ms`, `cost/item = $0.000093`.
  - Trên `peak`: `score = 95.0%` (`cat 95.0%, pri 100.0%, esc 90.0%`), `p95 = 1158 ms`, `cost/item = $0.000093`.
  - Dù bundle không đổi, `score` tăng +6.7 điểm % chỉ vì tỉ trọng nhóm `giao_tre` tăng từ 25% lên 57.5%. Vì vậy cần theo dõi drift đầu vào song song với accuracy theo từng phân khúc.
- **Đề xuất ngưỡng cảnh báo tránh báo động giả:**
  - Tính PSI trên cửa sổ trượt đủ lớn (`n >= 200` ticket trong 24h hoặc 7 ngày so với baseline tương ứng).
  - Cảnh báo 2 mức: `0.1 <= PSI <= 0.2` (Watch, chỉ ghi dashboard nếu lặp lại ≥ 2 cửa sổ liên tiếp); `PSI > 0.2` (Alert kèm breakdown từng category và slice accuracy).

## 8. Khó khăn và cách xử lý

1. **WindowsApps Python alias bị chặn truy cập (`py.exe`/`python.exe`):** Tạo môi trường ảo `.venv` bằng `uv venv .venv --python 3.12` (CPython 3.12.13) và cài đặt toàn bộ gói bằng `uv pip install -r requirements.txt`.
2. **Gemini API `404 NOT_FOUND` với `gemini-2.5-flash` và `429 RESOURCE_EXHAUSTED` với `gemini-3.5-flash` ở CP1:**
   - *Log lỗi (đã che key):* `429 RESOURCE_EXHAUSTED: Generate content requests per minute limit exceeded on Free Tier (limit: 5, model: gemini-3.6-flash)`.
   - *Nguyên nhân:* CP1 chạy 4 ví dụ liên tiếp (8 lần gọi LLM trong < 1 phút) vượt hạn mức 5 RPM của free tier.
   - *Cách xử lý:* Làm đúng hướng dẫn trong `.env.example`, đổi `GEMINI_MODEL=gemini-3.5-flash-lite` trong `.env` → chạy thành công 100% cả 4 ví dụ và gửi đủ 4 trace + score lên Langfuse Cloud.

## 9. Tự đánh giá

- **Điểm tự chấm dự kiến theo `RUBRIC.md`:**
  - **C1 (CP1):** 10/10 (đủ code TODO 2–7, chạy thực tế gửi đủ 4 trace + score `user-feedback=1` lên Langfuse, giải thích đúng `run_async()`).
  - **C2 (CP2):** 15/15 (`compute_digest` pass test công khai & biên, `registry.json` đã mirror Langfuse, report v1 `traced: true`, phân tích đúng `priority` yếu nhất kèm 2 `trace_id`).
  - **C3 (CP3):** 25/25 (`decide` xử lý đủ 5 check và luật thiếu bằng chứng, đủ 2 log gate INCONCLUSIVE & scratch FAIL).
  - **C4 (CP4):** 20/20 sau khi đính kèm ảnh PR xanh (đã đủ code, `v2.yaml` tăng score +23.3%, audit đủ `paused` + `promoted`, có trace so v1/v2).
  - **C5 (CP5):** 20/20 sau khi đính kèm ảnh PR đỏ (đủ `make-fault`, `blocked`, `override-promoted`, `rolled-back`, phân tích đúng `max_tokens: 256 -> 40` kèm `trace_id` trên Langfuse).
  - **C6 (Báo cáo & nộp bài):** 10/10 sau khi thêm ảnh chụp Langfuse/PR và push lên GitHub.
  - **Bonus B1 & B2:** 10/10 (`canary.py`, `tests/test_my_canary.py`, `drift.py`, log `drift`, report `peak` `traced: true`, 23/23 test pass).
- **Điều học được nhiều nhất:** Cách biến một hệ thống LLM dễ vỡ thành quy trình phát hành có kiểm soát: release unit bất biến bằng content digest, eval gate fail-closed (phân biệt `INCONCLUSIVE` với `FAIL`), so sánh tương đối với baseline, gắn version vào từng trace Langfuse để khoanh vùng sự cố, và rollback trong vài giây bằng cách dời nhãn.

## 10. Tài liệu tham khảo

- Slide bài giảng và tài liệu đề bài Day26 (`README.md`, `CHECKPOINTS.md`, `RULES.md`, `RUBRIC.md`).
- Langfuse Documentation & Cookbook — *Observability for Google ADK* (`langfuse==4.18.0`, `propagate_attributes`, `create_trace_id`, `create_score`).
- Google ADK Python SDK (`google-adk==2.16.1`, `Workflow`, `Agent`, `Runner.run_async`).
- **Công cụ AI đã dùng:** Antigravity (trợ lý AI) hỗ trợ đọc đặc tả, triển khai code các hàm TODO (`part1_adk_tracing.py`, `bundle.py`, `gate.py`, `release.py`, `canary.py`, `drift.py`), viết unit test bổ sung, chạy và kiểm chứng toàn bộ pipeline CLI + Langfuse tracing, và tổng hợp báo cáo từ số liệu/trace thực tế của MSSV `2A202603807`.
