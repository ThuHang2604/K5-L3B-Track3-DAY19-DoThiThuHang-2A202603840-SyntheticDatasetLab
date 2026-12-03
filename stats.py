"""Đếm lại từ runs.jsonl và xuất dataset. Không tin verdict đã lưu: sinh lại task từ seed
và CHẤM LẠI từng câu trả lời, rồi báo số lượt mà verdict lưu và verdict chấm lại lệch nhau.

  python stats.py data/gemini-l2                  # ghi kept/rejected/dpo_pairs/stats.json/STATS.md
  python stats.py data/gemini-l2 --readme README.md   # chép bảng số vào README (giữa 2 marker)
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re

from schedule_env.tasks import make_task, render_prompt
from schedule_env.verifier import extract_answer, verify


def _canon(text):
    obj, _ = extract_answer(text)
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


def build(out_dir: str) -> dict:
    cfg = json.load(open(os.path.join(out_dir, "config.json"), encoding="utf-8"))
    latest = {}
    n_lines = 0
    for line in open(os.path.join(out_dir, "runs.jsonl"), encoding="utf-8"):
        n_lines += 1
        r = json.loads(line)
        latest[(r["task_id"], r["attempt"])] = r  # lượt sau (resume) ghi đè lượt lỗi trước
    tasks = {}
    kept, rejected, api_err = [], [], []
    seen = set()
    dup = mismatch = 0
    per_task = collections.defaultdict(lambda: {"pass": [], "fail": []})
    reason_hist = collections.Counter()
    for key in sorted(latest, key=lambda k: (int(k[0].split("-s")[1]), k[1])):
        r = latest[key]
        if r["api_error"]:
            api_err.append(r)
            continue
        if r["task_id"] not in tasks:
            tasks[r["task_id"]] = make_task(r["seed"], r["level"])
        task = tasks[r["task_id"]]
        v = verify(task, r["response"])
        if r["verdict"] is not None and v["passed"] != r["verdict"]["passed"]:
            mismatch += 1
        prompt = render_prompt(task)
        sample = {"task_id": r["task_id"], "seed": r["seed"], "level": r["level"], "attempt": r["attempt"],
                  "model": r["model"], "messages": [{"role": "user", "content": prompt},
                                                    {"role": "assistant", "content": r["response"]}]}
        if v["passed"]:
            per_task[r["task_id"]]["pass"].append(sample)
            c = (r["task_id"], _canon(r["response"]))
            if c in seen:
                dup += 1
                rejected.append({**sample, "reject_stage": "dedup", "reasons": [{"code": "DUPLICATE", "detail": "trùng lịch đã giữ của cùng task"}]})
                continue
            seen.add(c)
            kept.append(sample)
        else:
            per_task[r["task_id"]]["fail"].append(sample)
            codes = sorted({x["code"] for x in v["reasons"]})
            reason_hist.update(codes)
            rejected.append({**sample, "reject_stage": "verifier", "reasons": v["reasons"]})

    graded = sum(len(p["pass"]) + len(p["fail"]) for p in per_task.values())
    n_pass = sum(len(p["pass"]) for p in per_task.values())
    all_pass = sum(1 for p in per_task.values() if p["pass"] and not p["fail"])
    all_fail = sum(1 for p in per_task.values() if p["fail"] and not p["pass"])
    mixed = sum(1 for p in per_task.values() if p["pass"] and p["fail"])
    pairs = []
    for tid, p in per_task.items():
        for ch, rj in zip(p["pass"], p["fail"]):
            pairs.append({"task_id": tid, "prompt": ch["messages"][0]["content"],
                          "chosen": ch["messages"][1]["content"], "rejected": rj["messages"][1]["content"]})

    funnel = {
        "planned_calls": cfg["n_tasks"] * cfg["k"],
        "lines_in_runs_jsonl": n_lines,
        "unique_task_attempts": len(latest),
        "api_error_final": len(api_err),
        "graded_by_verifier": graded,
        "verifier_pass": n_pass,
        "verifier_fail": graded - n_pass,
        "removed_duplicate": dup,
        "kept": len(kept),
        "stored_vs_regraded_mismatch": mismatch,
    }
    s = {
        "config": cfg,
        "funnel": funnel,
        "pass_rate": round(n_pass / graded, 4) if graded else None,
        "tasks": {"graded": len(per_task), "all_pass": all_pass, "all_fail": all_fail, "mixed": mixed},
        "reject_reason_counts": dict(reason_hist.most_common()),
        "dpo_pairs": len(pairs),
        "per_task_pass": {t: f"{len(p['pass'])}/{len(p['pass']) + len(p['fail'])}" for t, p in per_task.items()},
    }

    def dump(name, rows):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            for x in rows:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")

    dump("kept.jsonl", kept)
    dump("rejected.jsonl", rejected)
    dump("dpo_pairs.jsonl", pairs)
    if api_err:
        dump("api_errors.jsonl", api_err)
    with open(os.path.join(out_dir, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "STATS.md"), "w", encoding="utf-8") as f:
        f.write(to_markdown(out_dir, s))
    return s


def to_markdown(out_dir, s):
    f, t, c = s["funnel"], s["tasks"], s["config"]
    rr = ", ".join(f"`{k}` {v}" for k, v in s["reject_reason_counts"].items()) or "(không có)"
    return f"""**`{out_dir}`** · model `{c['model_name']}` · level {c['level']} · seed {c['start_seed']}–{c['start_seed'] + c['n_tasks'] - 1} · k={c['k']} · temperature {c['temperature'] if c['backend'] in ('gemini', 'openai') else '—'}

| Bước | Số lượt |
|---|--:|
| Dự kiến gọi model ({c['n_tasks']} task × {c['k']}) | {f['planned_calls']} |
| Lỗi API (không có câu trả lời, không tính vào pass rate) | {f['api_error_final']} |
| Được verifier chấm | {f['graded_by_verifier']} |
| Verifier FAIL → `rejected.jsonl` | {f['verifier_fail']} |
| Verifier PASS | {f['verifier_pass']} |
| PASS nhưng trùng lịch đã giữ của cùng task → loại | {f['removed_duplicate']} |
| **Giữ → `kept.jsonl`** | **{f['kept']}** |

Pass rate = {f['verifier_pass']}/{f['graded_by_verifier']} = {s['pass_rate']}. Task: {t['graded']} được chấm, {t['all_pass']} toàn PASS, {t['all_fail']} toàn FAIL, {t['mixed']} có cả PASS lẫn FAIL → {s['dpo_pairs']} cặp trong `dpo_pairs.jsonl`.
Lý do FAIL (một mẫu có thể nhiều mã): {rr}.
Chấm lại từ đầu lệch với verdict lúc sinh: {f['stored_vs_regraded_mismatch']} lượt.
"""


def inject_readme(readme, out_dir, md):
    text = open(readme, encoding="utf-8").read()
    tag = re.escape(out_dir)
    pat = re.compile(rf"(<!-- STATS:{tag} -->\n)(.*?)(<!-- /STATS:{tag} -->)", re.S)
    if not pat.search(text):
        raise SystemExit(f"README thiếu marker <!-- STATS:{out_dir} --> ... <!-- /STATS:{out_dir} -->")
    text = pat.sub(lambda m: m.group(1) + md + m.group(3), text)
    open(readme, "w", encoding="utf-8").write(text)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--readme")
    a = ap.parse_args()
    out_dir = a.out_dir.rstrip("/")
    s = build(out_dir)
    md = to_markdown(out_dir, s)
    print(md)
    if a.readme:
        inject_readme(a.readme, out_dir, md)
