# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `DoThiThuHang` (làm cá nhân)
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): repo `K5-L3B-Track3-DAY19-DoThiThuHang-2A202603840-SyntheticDatasetLab`, bắt đầu từ [README.md](README.md)
- Task nhóm chọn: xếp lịch thi cuối kỳ có ràng buộc (ca, phòng, sức chứa, xung đột sinh viên, ca bận, thứ tự), verifier bằng code

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Đỗ Thị Thu Hằng | 2A202603840 | Environment, Verifier, Dataset và README |
|   2 |           |      |     |
|   3 |           |      |     |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## DoThiThuHang-2A202603840

### Phần việc phụ trách

Cả hai phần (làm một mình): environment + verifier (`schedule_env/`), red team (`redteam.py`, `tests/`), sinh/chấm/lọc (`generate.py`, `stats.py`), README.

### Đóng góp cụ thể

- Task: xếp mỗi môn vào một ca và một phòng; task sinh theo seed, chỉ phát task solver tham chiếu giải được và thuật toán tham lam không giải được.
- Verifier v1 kiểm: đúng một khối JSON chứa `lich`, không khóa trùng, đủ đúng tập môn, mã ca/phòng tồn tại và là chuỗi, sức chứa, trùng phòng, xung đột sinh viên, ca bận, thứ tự sớm hơn hẳn.
- Ca đã thử lừa: 22 ca. Verifier v0 bị lừa 11 ca (bịa ca S9/S10, lịch rỗng, khóa trùng, `{"passed": true}`...). Vá trong v1, v1 đúng 22/22; vét cạn 77.760 cách xếp ở 10 task level 1 khớp solver 10/10.
- Dataset: pipeline đã chạy với baseline không phải LLM (120 lượt, 77 PASS, giữ 29 sau khi bỏ trùng) và Gemini (120 lượt sinh, 27 PASS, 93 FAIL, 3 loại trùng lịch, 24 giữ, 0 lỗi API, 23 cặp DPO). Lượt sinh bằng Gemini level 2 chạy bằng `GEMINI_API_KEY` trên máy cá nhân, temperature 1.0, model gemini-3.1-flash-lite, ngày 2026-12-03.
- Dùng AI coding assistant (Claude) để viết code và README.

### Bằng chứng

- `python redteam.py` → `results/redteam.md` (bảng v0/v1, vét cạn 10/10 trùng)
- `python -m pytest -q tests` → 5 passed
- `python stats.py data/smoke-noisy-l2` → 120 / 77 PASS / 43 FAIL / 48 trùng / 29 giữ từ runs.jsonl
- Commit `1655724`: environment, verifier v0 bị lừa 11/22, v1 đúng 22/22, red team
- Dataset Gemini: `python generate.py --backend gemini --model gemini-3.1-flash-lite --level 2 --n-tasks 30 --k 4 --out data/gemini-l2` rồi `python stats.py data/gemini-l2 --readme README.md` → 120 / 27 PASS / 93 FAIL / 3 trùng / 24 giữ / 0 lỗi API / 23 cặp DPO
- Commit `98a48ce`: sinh dataset Gemini và thống kê
