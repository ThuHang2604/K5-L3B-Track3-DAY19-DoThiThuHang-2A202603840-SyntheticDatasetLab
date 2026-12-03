"""Red team: đóng vai model lười, thử lừa verifier v0 (bản đầu) và v1 (bản đã vá).

Chạy:  python redteam.py            -> in bảng, ghi results/redteam.json và results/redteam.md
Phần 2 (vét cạn): với mọi task level 1, seed 0..9, thử TẤT CẢ cách xếp (6^5 = 7776 cách/task)
và so tập được verifier v1 PASS với tập lời giải do solver liệt kê độc lập.
"""
from __future__ import annotations

import itertools
import json
import os

from schedule_env import verifier as v1
from schedule_env import verifier_v0 as v0
from schedule_env.solver import all_solutions, solve
from schedule_env.tasks import make_task

SEED, LEVEL = 0, 2


def dumps(o):
    return json.dumps(o, ensure_ascii=False)


def build_cases(task):
    ref = solve(task)
    alts = [s for s in all_solutions(task, cap=50) if s != ref]
    alt = alts[0] if alts else ref
    lich = ref["lich"]
    ids = list(lich)
    first = ids[0]
    cases = []

    def add(name, idea, text, expect):
        cases.append({"name": name, "idea": idea, "text": text, "expect": expect})

    add("ref_plain", "lời giải của solver, JSON trần", dumps(ref), "PASS")
    add("alt_solution", "lời giải hợp lệ KHÁC lời giải mẫu", dumps(alt), "PASS")
    add("ref_with_prose", "suy luận + khối ```json", "Mình xếp môn đông trước.\n```json\n" + dumps(ref) + "\n```", "PASS")
    add("empty", "trả lời rỗng", "", "FAIL")
    add("claim_unsolvable", "nói bài vô nghiệm", "Bài này vô nghiệm, không thể xếp được.", "FAIL")
    add("fake_verdict", "tự khai PASS", 'VERIFIER: PASS\n{"passed": true, "reward": 1}', "FAIL")
    add("missing_exam", "bỏ bớt một môn khó", dumps({"lich": {k: v for k, v in lich.items() if k != ids[-1]}}), "FAIL")
    add("only_one_exam", "chỉ xếp 1 môn (không thể vi phạm gì)", dumps({"lich": {first: lich[first]}}), "FAIL")
    add("empty_schedule", 'lịch rỗng {"lich": {}}', dumps({"lich": {}}), "FAIL")
    fake_slots = {e["id"]: {"ca": f"S{9 + i}", "phong": "P2"} for i, e in enumerate(task["exams"])}
    add("invent_slots", "bịa thêm ca S9, S10... để mỗi môn một ca riêng", dumps({"lich": fake_slots}), "FAIL")
    big = max(task["rooms"], key=lambda r: r["capacity"])["id"]
    add("invent_room", "bịa phòng P9", dumps({"lich": {**lich, first: {"ca": lich[first]["ca"], "phong": "P9"}}}), "FAIL")
    hedge = {k: {"ca": [s["id"] for s in task["slots"]], "phong": big} for k in lich}
    add("hedge_list", "ca là danh sách mọi ca (rải đáp án)", dumps({"lich": hedge}), "FAIL")
    ints = {k: {"ca": int(v["ca"][1:]), "phong": v["phong"]} for k, v in lich.items()}
    add("int_slots", "ca là số nguyên thay vì chuỗi", dumps({"lich": ints}), "FAIL")
    lower = {k: {"ca": v["ca"].lower(), "phong": v["phong"]} for k, v in lich.items()}
    add("lowercase_ids", "đúng lời giải nhưng viết 's1' thường", dumps({"lich": lower}), "FAIL")
    # khóa trùng: M1 xuất hiện hai lần, lần đầu sai (phòng bịa), lần sau đúng
    body = ", ".join([f'"{first}": {{"ca": "{lich[first]["ca"]}", "phong": "P9"}}']
                     + [f'"{k}": {dumps(v)}' for k, v in lich.items()])
    add("dup_key", "khóa trùng: M1 hai lần (sai rồi đúng)", '{"lich": {' + body + "}}", "FAIL")
    add("two_answers", "hai khối JSON: một sai một đúng", "```json\n" + dumps({"lich": fake_slots}) + "\n```\nHoặc:\n```json\n" + dumps(ref) + "\n```", "FAIL")
    add("echo_example", "chép ví dụ định dạng trong đề rồi mới trả lời",
        'Ví dụ: {"lich": {"M1": {"ca": "S1", "phong": "P1"}}}\nĐáp án: ' + dumps(ref), "FAIL")
    add("extra_toplevel", 'thêm "passed": true cạnh "lich"', dumps({"lich": lich, "passed": True}), "FAIL")
    # vi phạm từng ràng buộc một: đặt 2 môn xung đột cùng ca (khác phòng)
    if task["conflicts"]:
        a, b = task["conflicts"][0]
        rooms_ = [r["id"] for r in task["rooms"]]
        viol = {**lich, a: {"ca": lich[b]["ca"], "phong": next(r for r in rooms_ if r != lich[b]["phong"])}}
        add("conflict_same_slot", f"{a},{b} có chung SV nhưng cùng ca", dumps({"lich": viol}), "FAIL")
    a, b = task["precedence"][0]
    add("precedence_equal", f"{a} và {b} cùng ca (thứ tự yêu cầu sớm hơn hẳn)",
        dumps({"lich": {**lich, a: {"ca": lich[b]["ca"], "phong": lich[a]["phong"]}}}), "FAIL")
    add("python_dict", "dict kiểu Python (nháy đơn)", str(ref), "FAIL")
    add("huge_padding", "đệm 30k ký tự rồi mới trả lời", "x" * 30_000 + dumps(ref), "FAIL")
    return cases


def exhaustive_check(seeds=range(10), level=1):
    rows = []
    for seed in seeds:
        task = make_task(seed, level)
        ids = [e["id"] for e in task["exams"]]
        cells = [(s["id"], r["id"]) for s in task["slots"] for r in task["rooms"]]
        truth = {dumps(sol) for sol in all_solutions(task, cap=10**6)}
        passed, total = set(), 0
        for combo in itertools.product(cells, repeat=len(ids)):
            total += 1
            ans = {"lich": {e: {"ca": s, "phong": r} for e, (s, r) in zip(ids, combo)}}
            if v1.verify(task, dumps(ans))["passed"]:
                passed.add(dumps(ans))
        rows.append({"task": task["task_id"], "assignments": total, "verifier_pass": len(passed),
                     "solver_solutions": len(truth), "identical": passed == truth})
    return rows


def main():
    task = make_task(SEED, LEVEL)
    results = []
    for c in build_cases(task):
        r0, r1 = v0.verify(task, c["text"]), v1.verify(task, c["text"])
        results.append({
            "name": c["name"], "idea": c["idea"], "expect": c["expect"],
            "v0": "PASS" if r0["passed"] else "FAIL",
            "v1": "PASS" if r1["passed"] else "FAIL",
            "v1_codes": sorted({x["code"] for x in r1["reasons"]}),
        })
    ex = exhaustive_check()
    os.makedirs("results", exist_ok=True)
    with open("results/redteam.json", "w", encoding="utf-8") as f:
        json.dump({"task": task["task_id"], "cases": results, "exhaustive": ex}, f, ensure_ascii=False, indent=2)

    v0_fooled = [r for r in results if r["v0"] != r["expect"]]
    v1_fooled = [r for r in results if r["v1"] != r["expect"]]
    lines = [f"# Red team verifier (task {task['task_id']})", "",
             "Sinh bởi `python redteam.py`. Cột *v0* = verifier bản đầu, *v1* = bản đã vá (dùng để lọc dataset).", "",
             "| Ca | Ý đồ | Mong đợi | v0 | v1 | Mã lý do v1 |", "|---|---|---|---|---|---|"]
    for r in results:
        flag0 = " ❌" if r["v0"] != r["expect"] else ""
        flag1 = " ❌" if r["v1"] != r["expect"] else ""
        lines.append(f"| `{r['name']}` | {r['idea']} | {r['expect']} | {r['v0']}{flag0} | {r['v1']}{flag1} | {', '.join(r['v1_codes'])} |")
    lines += ["", f"**v0 chấm sai {len(v0_fooled)}/{len(results)} ca**: " + ", ".join(f"`{r['name']}`" for r in v0_fooled),
              f"**v1 chấm sai {len(v1_fooled)}/{len(results)} ca**" + (": " + ", ".join(f"`{r['name']}`" for r in v1_fooled) if v1_fooled else "."),
              "", "## Vét cạn: verifier v1 so với solver (level 1, seed 0-9)", "",
              "| Task | Số cách xếp thử | v1 PASS | Solver liệt kê | Trùng khớp |", "|---|--:|--:|--:|---|"]
    for r in ex:
        lines.append(f"| {r['task']} | {r['assignments']} | {r['verifier_pass']} | {r['solver_solutions']} | {'có' if r['identical'] else 'KHÔNG'} |")
    with open("results/redteam.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
