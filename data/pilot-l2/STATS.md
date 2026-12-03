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
