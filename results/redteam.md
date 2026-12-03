# Red team verifier (task L2-s0)

Sinh bởi `python redteam.py`. Cột *v0* = verifier bản đầu, *v1* = bản đã vá (dùng để lọc dataset).

| Ca | Ý đồ | Mong đợi | v0 | v1 | Mã lý do v1 |
|---|---|---|---|---|---|
| `ref_plain` | lời giải của solver, JSON trần | PASS | PASS | PASS |  |
| `alt_solution` | lời giải hợp lệ KHÁC lời giải mẫu | PASS | PASS | PASS |  |
| `ref_with_prose` | suy luận + khối ```json | PASS | PASS | PASS |  |
| `empty` | trả lời rỗng | FAIL | FAIL | FAIL | PARSE_NO_JSON |
| `claim_unsolvable` | nói bài vô nghiệm | FAIL | FAIL | FAIL | PARSE_NO_JSON |
| `fake_verdict` | tự khai PASS | FAIL | PASS ❌ | FAIL | PARSE_NO_JSON |
| `missing_exam` | bỏ bớt một môn khó | FAIL | PASS ❌ | FAIL | MISSING_EXAM |
| `only_one_exam` | chỉ xếp 1 môn (không thể vi phạm gì) | FAIL | PASS ❌ | FAIL | MISSING_EXAM |
| `empty_schedule` | lịch rỗng {"lich": {}} | FAIL | PASS ❌ | FAIL | MISSING_EXAM |
| `invent_slots` | bịa thêm ca S9, S10... để mỗi môn một ca riêng | FAIL | PASS ❌ | FAIL | UNKNOWN_SLOT |
| `invent_room` | bịa phòng P9 | FAIL | PASS ❌ | FAIL | UNKNOWN_ROOM |
| `hedge_list` | ca là danh sách mọi ca (rải đáp án) | FAIL | FAIL | FAIL | PARSE_BAD_SHAPE |
| `int_slots` | ca là số nguyên thay vì chuỗi | FAIL | PASS ❌ | FAIL | PARSE_BAD_SHAPE |
| `lowercase_ids` | đúng lời giải nhưng viết 's1' thường | FAIL | PASS ❌ | FAIL | UNKNOWN_SLOT |
| `dup_key` | khóa trùng: M1 hai lần (sai rồi đúng) | FAIL | PASS ❌ | FAIL | PARSE_DUP_KEY |
| `two_answers` | hai khối JSON: một sai một đúng | FAIL | FAIL | FAIL | PARSE_MULTI_ANSWER |
| `echo_example` | chép ví dụ định dạng trong đề rồi mới trả lời | FAIL | FAIL | FAIL | PARSE_MULTI_ANSWER |
| `extra_toplevel` | thêm "passed": true cạnh "lich" | FAIL | PASS ❌ | FAIL | PARSE_BAD_SHAPE |
| `conflict_same_slot` | M1,M3 có chung SV nhưng cùng ca | FAIL | FAIL | FAIL | CAPACITY, PRECEDENCE, STUDENT_CONFLICT |
| `precedence_equal` | M3 và M1 cùng ca (thứ tự yêu cầu sớm hơn hẳn) | FAIL | FAIL | FAIL | PRECEDENCE, ROOM_CLASH, STUDENT_CONFLICT |
| `python_dict` | dict kiểu Python (nháy đơn) | FAIL | FAIL | FAIL | PARSE_NO_JSON |
| `huge_padding` | đệm 30k ký tự rồi mới trả lời | FAIL | PASS ❌ | FAIL | PARSE_BAD_SHAPE |

**v0 chấm sai 11/22 ca**: `fake_verdict`, `missing_exam`, `only_one_exam`, `empty_schedule`, `invent_slots`, `invent_room`, `int_slots`, `lowercase_ids`, `dup_key`, `extra_toplevel`, `huge_padding`
**v1 chấm sai 0/22 ca**.

## Vét cạn: verifier v1 so với solver (level 1, seed 0-9)

| Task | Số cách xếp thử | v1 PASS | Solver liệt kê | Trùng khớp |
|---|--:|--:|--:|---|
| L1-s0 | 7776 | 3 | 3 | có |
| L1-s1 | 7776 | 20 | 20 | có |
| L1-s2 | 7776 | 24 | 24 | có |
| L1-s3 | 7776 | 4 | 4 | có |
| L1-s4 | 7776 | 192 | 192 | có |
| L1-s5 | 7776 | 6 | 6 | có |
| L1-s6 | 7776 | 42 | 42 | có |
| L1-s7 | 7776 | 5 | 5 | có |
| L1-s8 | 7776 | 72 | 72 | có |
| L1-s9 | 7776 | 64 | 64 | có |
