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
