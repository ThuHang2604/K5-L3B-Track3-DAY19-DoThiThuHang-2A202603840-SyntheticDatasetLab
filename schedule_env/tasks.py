"""Sinh task xếp lịch thi theo seed (cùng seed + level -> cùng task).

Một task gồm:
- exams: các môn thi (id, tên, số SV dự thi)
- slots: các ca thi có thứ tự thời gian (S1 < S2 < ...)
- rooms: phòng thi và sức chứa
- conflicts: cặp môn có chung sinh viên -> không được thi cùng ca
- unavailable: môn -> các ca giảng viên coi thi bận
- precedence: cặp (A, B) -> A phải thi ở ca SỚM HƠN hẳn B

Mọi task trả ra đều đã được solver tham chiếu chứng minh là có lời giải.
"""
from __future__ import annotations

import random

from .solver import count_solutions, greedy_solve, solve

COURSES = [
    "Giải tích 1", "Đại số tuyến tính", "Lập trình C", "Cơ sở dữ liệu",
    "Mạng máy tính", "Hệ điều hành", "Xác suất thống kê", "Cấu trúc dữ liệu",
    "Kinh tế vi mô", "Triết học Mác-Lênin", "Tiếng Anh 2", "Toán rời rạc",
    "Kiến trúc máy tính", "Công nghệ phần mềm",
]
SLOT_NAMES = [
    "Thứ 2 sáng", "Thứ 2 chiều", "Thứ 3 sáng", "Thứ 3 chiều",
    "Thứ 4 sáng", "Thứ 4 chiều",
]

# level -> (số môn, số ca, sức chứa các phòng, mật độ xung đột, số cặp thứ tự, số môn có ca bận)
LEVELS = {
    1: dict(n_exams=5, n_slots=3, rooms=[40, 80], p_conflict=0.30, n_prec=1, n_unavail=1),
    2: dict(n_exams=7, n_slots=4, rooms=[40, 80], p_conflict=0.35, n_prec=2, n_unavail=2),
    3: dict(n_exams=9, n_slots=4, rooms=[35, 50, 90], p_conflict=0.40, n_prec=3, n_unavail=3),
}
SOLUTION_CAP = 200  # đếm tối đa bấy nhiêu lời giải (để đo độ "chặt" của task)


def _draw(rng: random.Random, level: int) -> dict:
    cfg = LEVELS[level]
    n, m = cfg["n_exams"], cfg["n_slots"]
    caps = cfg["rooms"]
    names = rng.sample(COURSES, n)
    exams = []
    for i, name in enumerate(names):
        # khoảng 1/3 môn đông, chỉ vừa phòng lớn nhất
        size = rng.randint(max(caps) - 25, max(caps)) if rng.random() < 0.35 else rng.randint(15, min(caps))
        exams.append({"id": f"M{i + 1}", "name": name, "students": size})
    slots = [{"id": f"S{j + 1}", "name": SLOT_NAMES[j]} for j in range(m)]
    rooms = [{"id": f"P{k + 1}", "capacity": c} for k, c in enumerate(caps)]
    ids = [e["id"] for e in exams]
    conflicts = [[a, b] for i, a in enumerate(ids) for b in ids[i + 1:] if rng.random() < cfg["p_conflict"]]
    order = ids[:]
    rng.shuffle(order)
    prec = set()
    while len(prec) < cfg["n_prec"]:
        i, j = sorted(rng.sample(range(n), 2))  # luôn theo một thứ tự hoán vị -> không có chu trình
        prec.add((order[i], order[j]))
    precedence = [list(p) for p in sorted(prec)]
    unavailable = {}
    for eid in rng.sample(ids, cfg["n_unavail"]):
        unavailable[eid] = [rng.choice(slots)["id"]]
    return {
        "level": level,
        "exams": exams,
        "slots": slots,
        "rooms": rooms,
        "conflicts": conflicts,
        "unavailable": unavailable,
        "precedence": precedence,
    }


def make_task(seed: int, level: int = 2, max_tries: int = 500) -> dict:
    """Sinh task có lời giải. Ưu tiên task mà thuật toán tham lam ngây thơ KHÔNG giải được
    (để model phải suy nghĩ), nhưng vẫn phải có ít nhất một lời giải."""
    if level not in LEVELS:
        raise ValueError(f"level phải thuộc {sorted(LEVELS)}")
    rng = random.Random(f"lab19-{level}-{seed}")
    fallback = None
    for _ in range(max_tries):
        task = _draw(rng, level)
        sol = solve(task)
        if sol is None:
            continue
        task["task_id"] = f"L{level}-s{seed}"
        task["seed"] = seed
        task["n_solutions"] = count_solutions(task, cap=SOLUTION_CAP)
        task["greedy_solves"] = greedy_solve(task) is not None
        if not task["greedy_solves"]:
            return task
        fallback = fallback or task
    if fallback is None:
        raise RuntimeError(f"không sinh được task có lời giải cho seed={seed} level={level}")
    return fallback


def render_prompt(task: dict) -> str:
    ex = "\n".join(f"- {e['id']}: {e['name']} ({e['students']} SV)" for e in task["exams"])
    sl = ", ".join(f"{s['id']} = {s['name']}" for s in task["slots"])
    rm = ", ".join(f"{r['id']} (sức chứa {r['capacity']})" for r in task["rooms"])
    cf = "\n".join(f"- {a} và {b}" for a, b in task["conflicts"]) or "- (không có)"
    un = "\n".join(f"- {k}: không thi được ở {', '.join(v)}" for k, v in task["unavailable"].items()) or "- (không có)"
    pr = "\n".join(f"- {a} phải thi ở ca sớm hơn {b}" for a, b in task["precedence"]) or "- (không có)"
    return f"""Bạn là phòng đào tạo. Hãy xếp lịch thi cuối kỳ.

Các môn thi:
{ex}

Các ca thi (theo thứ tự thời gian): {sl}
Các phòng: {rm}

Ràng buộc:
1. Mỗi môn thi đúng một ca và một phòng.
2. Số SV của môn không vượt quá sức chứa phòng.
3. Một phòng trong một ca chỉ tổ chức một môn.
4. Các cặp môn có chung sinh viên, KHÔNG được thi cùng ca:
{cf}
5. Ca giảng viên bận:
{un}
6. Thứ tự bắt buộc (ca sớm hơn hẳn, không được cùng ca):
{pr}

Bài toán chắc chắn có lời giải. Bạn có thể suy luận ngắn, nhưng cuối câu trả lời phải có ĐÚNG MỘT khối JSON dạng:
```json
{{"lich": {{"M1": {{"ca": "S1", "phong": "P1"}}, "M2": {{"ca": "S2", "phong": "P2"}}}}}}
```
Dùng đúng mã môn, mã ca, mã phòng như trên (chuỗi), đủ tất cả các môn."""
