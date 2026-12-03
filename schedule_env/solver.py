"""Solver tham chiếu (backtracking) và thuật toán tham lam ngây thơ.

Dùng để: (1) chứng minh task có lời giải trước khi đưa cho model,
(2) đo độ chặt (số lời giải), (3) làm lời giải mẫu cho red team / test.
Solver KHÔNG được verifier dùng: verifier chỉ kiểm ràng buộc, không so với đáp án mẫu.
"""
from __future__ import annotations


def _prep(task):
    slot_idx = {s["id"]: i for i, s in enumerate(task["slots"])}
    size = {e["id"]: e["students"] for e in task["exams"]}
    conflict = {e["id"]: set() for e in task["exams"]}
    for a, b in task["conflicts"]:
        conflict[a].add(b)
        conflict[b].add(a)
    unavail = {k: set(v) for k, v in task["unavailable"].items()}
    return slot_idx, size, conflict, unavail


def _ok(task, prep, assign, eid, slot, room):
    slot_idx, size, conflict, unavail = prep
    if size[eid] > room["capacity"] or slot in unavail.get(eid, ()):
        return False
    for other, (s2, r2) in assign.items():
        if s2 == slot and (r2 == room["id"] or other in conflict[eid]):
            return False
    for a, b in task["precedence"]:
        if a == eid and b in assign and not slot_idx[slot] < slot_idx[assign[b][0]]:
            return False
        if b == eid and a in assign and not slot_idx[assign[a][0]] < slot_idx[slot]:
            return False
    return True


def _search(task, prep, order, assign, out, cap):
    if len(assign) == len(order):
        out.append(dict(assign))
        return len(out) >= cap
    eid = order[len(assign)]
    for s in task["slots"]:
        for r in task["rooms"]:
            if _ok(task, prep, assign, eid, s["id"], r):
                assign[eid] = (s["id"], r["id"])
                if _search(task, prep, order, assign, out, cap):
                    return True
                del assign[eid]
    return False


def _order(task, prep):
    _, size, conflict, unavail = prep
    # môn khó xếp trước: đông SV, nhiều xung đột, có ca bận
    return sorted((e["id"] for e in task["exams"]),
                  key=lambda i: (-len(conflict[i]), -size[i], -len(unavail.get(i, ()))))


def solve(task):
    """Trả về {"lich": {mã môn: {"ca", "phong"}}} hoặc None nếu vô nghiệm."""
    prep = _prep(task)
    out = []
    _search(task, prep, _order(task, prep), {}, out, 1)
    if not out:
        return None
    return {"lich": {e: {"ca": s, "phong": r} for e, (s, r) in sorted(out[0].items(), key=lambda kv: int(kv[0][1:]))}}


def all_solutions(task, cap=200):
    prep = _prep(task)
    out = []
    _search(task, prep, _order(task, prep), {}, out, cap)
    return [{"lich": {e: {"ca": s, "phong": r} for e, (s, r) in sorted(a.items(), key=lambda kv: int(kv[0][1:]))}} for a in out]


def count_solutions(task, cap=200):
    prep = _prep(task)
    out = []
    _search(task, prep, _order(task, prep), {}, out, cap)
    return len(out)


def greedy_solve(task):
    """Tham lam theo thứ tự M1, M2, ...: chọn (ca, phòng) hợp lệ đầu tiên, không quay lui."""
    prep = _prep(task)
    assign = {}
    for e in task["exams"]:
        for s in task["slots"]:
            placed = False
            for r in task["rooms"]:
                if _ok(task, prep, assign, e["id"], s["id"], r):
                    assign[e["id"]] = (s["id"], r["id"])
                    placed = True
                    break
            if placed:
                break
        else:
            return None
    return {"lich": {e: {"ca": s, "phong": r} for e, (s, r) in assign.items()}}
