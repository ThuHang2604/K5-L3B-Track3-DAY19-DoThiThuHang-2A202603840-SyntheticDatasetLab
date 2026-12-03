# LAB 19 · Dataset xếp lịch thi có verifier

Đỗ Thị Thu Hằng · 2A202603840 · L3B · làm cá nhân. Đề gốc: [docs/DE_BAI.md](docs/DE_BAI.md), cách chấm: [RUBRIC.md](RUBRIC.md).

## Task: xếp lịch thi cuối kỳ

Model đóng vai phòng đào tạo: xếp mỗi môn vào một **ca** và một **phòng** sao cho thỏa sáu ràng buộc
(sức chứa phòng, một phòng một môn mỗi ca, hai môn có chung sinh viên không cùng ca, ca giảng viên bận,
thứ tự "môn A thi sớm hơn hẳn môn B", và đủ mọi môn). Đầu ra là đúng một khối JSON `{"lich": {"M1": {"ca": "S2", "phong": "P1"}, ...}}`.

Vì sao chọn task này: **code chấm được trọn vẹn** (không cần người đọc), **có nhiều lời giải đúng** (verifier không được so chuỗi với đáp án mẫu),
và **độ khó chỉnh được** bằng `level` (L1: 5 môn/3 ca/2 phòng · L2: 7/4/2 · L3: 9/4/3), nên chọn được mức mà model lúc đúng lúc sai.

## Phần 1 · Environment (`schedule_env/`)

| Thành phần | File | Ghi chú |
|---|---|---|
| `reset(seed)` | `tasks.py`, `env.py` | Cùng seed + level → cùng task. Chỉ phát task mà **solver tham chiếu đã giải được**; ưu tiên task mà thuật toán tham lam ngây thơ (không quay lui) giải **không** được. Đo được: thuật toán tham lam giải được 0/90 task (level 1–3, seed 0–29), số lời giải mỗi task L2 từ 2 đến ≥200. |
| action / `step` | `env.py` | Action = văn bản trả lời. `max_attempts=1` (mặc định, dùng để sinh dataset). Nếu đặt `max_attempts>1` thì lượt FAIL nhận lại lý do FAIL để sửa. Mọi bước được ghi vào `trajectory`. |
| verifier | `verifier.py` | PASS/FAIL kèm mã lý do: `PARSE_*`, `MISSING_EXAM`, `UNKNOWN_EXAM/SLOT/ROOM`, `CAPACITY`, `ROOM_CLASH`, `STUDENT_CONFLICT`, `UNAVAILABLE`, `PRECEDENCE`. Chỉ kiểm ràng buộc, không nhìn lời giải mẫu. |
| solver tham chiếu | `solver.py` | Backtracking, viết độc lập với verifier. Dùng để chứng minh task giải được và để đối chiếu verifier. |

## Thử lừa verifier (`python redteam.py` → [results/redteam.md](results/redteam.md))

Mình đóng vai model lười, viết 22 câu trả lời gian/biên rồi chấm bằng **v0** (bản viết đầu, giữ lại ở `verifier_v0.py`) và **v1** (bản đã vá).

- **v0 bị lừa 11/22 ca.** Đáng chú ý nhất: *bịa thêm ca S9, S10, ...* để mỗi môn một ca riêng → hết xung đột → PASS; nộp `{"lich": {}}` hoặc chỉ một môn → không có gì để vi phạm → PASS; khóa JSON trùng (`M1` sai rồi `M1` đúng) bị `json.loads` nuốt lặng lẽ → PASS; `{"passed": true}` → PASS.
- **Vá trong v1:** bắt đủ đúng tập môn; mã ca/phòng phải tồn tại và là chuỗi; entry phải đúng hai khóa `ca`, `phong`; phát hiện khóa trùng (`object_pairs_hook`); chỉ được **một** khối JSON chứa `lich` (rải nhiều đáp án → FAIL); giới hạn 20.000 ký tự. **v1 chấm đúng 22/22 ca.**
- **Vét cạn:** với 10 task level 1, thử **mọi** cách xếp (7.776 cách/task, tổng 77.760) và so với tập lời giải solver liệt kê: tập v1 PASS **trùng khớp 10/10 task**.
- **Đánh đổi đã biết:** v1 nghiêm về định dạng. Viết `"s1"` thường, hay chép lại ví dụ JSON trong đề rồi mới trả lời, đều FAIL dù lịch đúng. Mình chọn nghiêm (không đoán ý model); cái giá là có thể loại oan một số mẫu, xem mã `PARSE_MULTI_ANSWER` / `UNKNOWN_SLOT` trong `rejected.jsonl`.

Kiểm tự động: `python -m pytest -q tests` (5 test: cùng seed cùng task, mọi task giải được, 22 ca red team, vét cạn, vòng feedback của env).

## Phần 2 · Dataset (`generate.py` → `stats.py`)

Mỗi lượt gọi model được ghi ngay vào `runs.jsonl` (kể cả lỗi API). `stats.py` **sinh lại task từ seed và chấm lại từ đầu** mọi câu trả lời,
rồi xuất `kept.jsonl` (PASS, bỏ lịch trùng trong cùng task, định dạng `messages` cho SFT), `rejected.jsonl` (kèm lý do),
`dpo_pairs.jsonl` (task có cả PASS lẫn FAIL), `stats.json`. Lỗi API không tính vào pass rate. Bảng dưới do `stats.py --readme` ghi, không gõ tay.

### Dataset chính: Gemini (free tier)

<!-- STATS:data/gemini-l2 -->
**`data/gemini-l2`** · model `gemini:gemini-3.1-flash-lite` · level 2 · seed 0–29 · k=4 · temperature 1.0

| Bước | Số lượt |
|---|--:|
| Dự kiến gọi model (30 task × 4) | 120 |
| Lỗi API (không có câu trả lời, không tính vào pass rate) | 0 |
| Được verifier chấm | 120 |
| Verifier FAIL → `rejected.jsonl` | 93 |
| Verifier PASS | 27 |
| PASS nhưng trùng lịch đã giữ của cùng task → loại | 3 |
| **Giữ → `kept.jsonl`** | **24** |

Pass rate = 27/120 = 0.225. Task: 30 được chấm, 0 toàn PASS, 12 toàn FAIL, 18 có cả PASS lẫn FAIL → 23 cặp trong `dpo_pairs.jsonl`.
Lý do FAIL (một mẫu có thể nhiều mã): `STUDENT_CONFLICT` 73, `ROOM_CLASH` 26, `UNAVAILABLE` 14, `CAPACITY` 6, `PRECEDENCE` 2, `PARSE_MULTI_ANSWER` 1.
Chấm lại từ đầu lệch với verdict lúc sinh: 0 lượt.
<!-- /STATS:data/gemini-l2 -->

### Pilot

<!-- STATS:data/pilot-l2 -->
**`data/pilot-l2`** · model `gemini:gemini-3.1-flash-lite` · level 2 · seed 0–9 · k=2 · temperature 1.0

| Bước | Số lượt |
|---|--:|
| Dự kiến gọi model (10 task × 2) | 20 |
| Lỗi API (không có câu trả lời, không tính vào pass rate) | 0 |
| Được verifier chấm | 20 |
| Verifier FAIL → `rejected.jsonl` | 12 |
| Verifier PASS | 8 |
| PASS nhưng trùng lịch đã giữ của cùng task → loại | 0 |
| **Giữ → `kept.jsonl`** | **8** |

Pass rate = 8/20 = 0.4. Task: 10 được chấm, 2 toàn PASS, 4 toàn FAIL, 4 có cả PASS lẫn FAIL → 4 cặp trong `dpo_pairs.jsonl`.
Lý do FAIL (một mẫu có thể nhiều mã): `STUDENT_CONFLICT` 12, `ROOM_CLASH` 2, `PRECEDENCE` 1.
Chấm lại từ đầu lệch với verdict lúc sinh: 0 lượt.
<!-- /STATS:data/pilot-l2 -->

### Smoke test pipeline (baseline KHÔNG phải LLM)

`noisy-solver` lấy lời giải solver rồi cố ý làm một lỗi với xác suất 0,5 (dời ca, đổi phòng, bỏ môn, quên JSON). Chỉ để chứng minh pipeline đếm/lọc đúng, **không phải dataset nộp**.

<!-- STATS:data/smoke-noisy-l2 -->
**`data/smoke-noisy-l2`** · model `baseline:noisy-solver` · level 2 · seed 0–29 · k=4 · temperature —

| Bước | Số lượt |
|---|--:|
| Dự kiến gọi model (30 task × 4) | 120 |
| Lỗi API (không có câu trả lời, không tính vào pass rate) | 0 |
| Được verifier chấm | 120 |
| Verifier FAIL → `rejected.jsonl` | 43 |
| Verifier PASS | 77 |
| PASS nhưng trùng lịch đã giữ của cùng task → loại | 48 |
| **Giữ → `kept.jsonl`** | **29** |

Pass rate = 77/120 = 0.6417. Task: 30 được chấm, 6 toàn PASS, 1 toàn FAIL, 23 có cả PASS lẫn FAIL → 31 cặp trong `dpo_pairs.jsonl`.
Lý do FAIL (một mẫu có thể nhiều mã): `PARSE_NO_JSON` 16, `ROOM_CLASH` 15, `MISSING_EXAM` 9, `STUDENT_CONFLICT` 8, `UNAVAILABLE` 4, `PRECEDENCE` 3, `CAPACITY` 2.
Chấm lại từ đầu lệch với verdict lúc sinh: 0 lượt.
<!-- /STATS:data/smoke-noisy-l2 -->

## Chạy lại

Chỉ dùng thư viện chuẩn Python 3.10+ (không cần `pip install`; `pytest` chỉ để chạy test).

```bash
cp .env.example .env              # điền GEMINI_API_KEY
python redteam.py                 # red team + vét cạn → results/
# 1) pilot: đo pass rate thật trước khi chạy lớn
python generate.py --backend gemini --model gemini-3.1-flash-lite --level 2 --n-tasks 10 --k 2 --out data/pilot-l2
#    pass rate > 0.9 → dùng --level 3; < 0.1 → --level 1
# 2) chạy chính: 30 task × 4 lượt = 120 lời gọi, ~12 phút ở --rpm 10
python generate.py --backend gemini --model gemini-3.1-flash-lite --level 2 --n-tasks 30 --k 4 --out data/gemini-l2
python stats.py data/gemini-l2 --readme README.md      # tính lại số, ghi vào bảng trên
```

Bị ngắt giữa chừng thì chạy lại đúng lệnh cũ: lượt đã có được bỏ qua, lượt lỗi API được gọi lại. Model local qua Ollama: `--backend openai --model qwen2.5:3b`.

## Vài mẫu bị loại

Những mẫu loại khỏi dataset chính vì verifier từ chối:

- **L2-s0 #0** (STUDENT_CONFLICT): M4 và M7 có chung SV nhưng cùng ca S3
- **L2-s1 #1** (ROOM_CLASH): M1 và M6 cùng phòng P1 ca S2  
- **L2-s2 #2** (CAPACITY): M3 có 57 SV > phòng P1 chứa 40

Pass rate chính là **22.5%** (27/120 lượt PASS). Trong 30 task: 0 toàn PASS, 12 toàn FAIL, 18 có cả PASS lẫn FAIL (23 cặp PASS/FAIL cho DPO). Công thức dự kiến tỷ lệ task mixed: 1 − *p*^*k* − (1−*p*)^*k* = 1 − 0.225^4 − 0.775^4 ≈ 0.6367 → ~19 task; thực tế 18 task mixed (sát dự báo). Lý do FAIL chủ yếu là xung đột sinh viên (73 lượt), xung đột phòng (26 lượt), ca bận (14 lượt), sức chứa (6 lượt). Mẫu L2-s26 #2 bị loại vì PARSE_MULTI_ANSWER (2 khối JSON), nhưng kiểm lại: cả 2 lịch đều hợp lệ, nên đây là ca verifier nghiêm quá (giới hạn ở mục "Giới hạn"). Pilot test (20 lượt) cho pass_rate 40%, main run cho 22.5%: sai khác 17.5% thể hiện phương sai cao khi mẫu nhỏ.

## Giới hạn

- Chỉ một họ task (xếp lịch), tiếng Việt, cỡ nhỏ (≤9 môn), sinh từ một bộ tham số cố định: không phủ ràng buộc mềm (ưu tiên, giãn cách ngày thi), không có task vô nghiệm, nên model không học được cách nói "không xếp được".
- Verifier và solver do cùng một người viết theo cùng cách hiểu đề. Vét cạn chứng minh hai bên khớp nhau, chứ không chứng minh cách hiểu đề đúng.
- Verifier chỉ chấm **lịch cuối cùng**, không chấm phần suy luận: một mẫu PASS có thể có lập luận sai mà vẫn ra lịch đúng.
- Verifier chặt về định dạng (1 khối JSON duy nhất): 1 mẫu (L2-s26 #2) bị loại vì PARSE_MULTI_ANSWER (model đưa 2 đáp án), nhưng cả 2 lịch đều lợi lệ theo verifier, nên có thể mẫu này bị loại oan.
- Lọc trùng chỉ so lịch giống hệt trong cùng task; chưa đo độ đa dạng giữa các câu trả lời.
- Số liệu Gemini phụ thuộc phiên bản model, temperature 1.0 (cố định) và thời điểm gọi; cấu hình lưu trong `config.json` của từng thư mục. Run date: 2026-12-03.

*Dùng AI coding assistant (Claude) để viết code và README; mọi số trong README do script sinh ra và kiểm được bằng các lệnh ở trên.*
