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
