"""Sinh -> chấm -> lọc. Mỗi lượt gọi model được ghi NGAY vào runs.jsonl (kể cả lỗi API),
nên dừng giữa chừng rồi chạy lại cùng lệnh sẽ tiếp tục, không gọi lại lượt đã có.

Ví dụ:
  # pilot đo pass rate trước (10 task x 2 lượt)
  python generate.py --backend gemini --model gemini-3.1-flash-lite --level 2 --n-tasks 10 --k 2 --out data/pilot-l2
  # chạy chính
  python generate.py --backend gemini --model gemini-3.1-flash-lite --level 2 --n-tasks 30 --k 4 --out data/gemini-l2
  # smoke test không cần API key
  python generate.py --backend noisy --level 2 --n-tasks 30 --k 4 --out data/smoke-noisy-l2
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time

from schedule_env.models import ApiError, build_model, load_dotenv
from schedule_env.tasks import make_task, render_prompt
from schedule_env.verifier import verify

import stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["gemini", "openai", "reference", "noisy"], required=True)
    ap.add_argument("--model", default=os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite"))
    ap.add_argument("--base-url", default="http://localhost:11434/v1", help="cho backend openai (mặc định Ollama)")
    ap.add_argument("--level", type=int, default=2)
    ap.add_argument("--start-seed", type=int, default=0)
    ap.add_argument("--n-tasks", type=int, default=30)
    ap.add_argument("--k", type=int, default=4, help="số lượt mỗi task")
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--rpm", type=float, default=10, help="giới hạn số request/phút (free tier)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    load_dotenv()
    model = build_model(args)
    os.makedirs(args.out, exist_ok=True)
    runs_path = os.path.join(args.out, "runs.jsonl")
    done = set()
    if os.path.exists(runs_path):
        for line in open(runs_path, encoding="utf-8"):
            r = json.loads(line)
            if r.get("api_error") is None:  # lượt lỗi API sẽ được gọi lại
                done.add((r["task_id"], r["attempt"]))
    with open(os.path.join(args.out, "config.json"), "w", encoding="utf-8") as f:
        json.dump({**vars(args), "model_name": model.name}, f, ensure_ascii=False, indent=2)

    total = args.n_tasks * args.k
    i = 0
    with open(runs_path, "a", encoding="utf-8") as out:
        for seed in range(args.start_seed, args.start_seed + args.n_tasks):
            task = make_task(seed, args.level)
            prompt = render_prompt(task)
            for attempt in range(args.k):
                i += 1
                if (task["task_id"], attempt) in done:
                    continue
                t0 = time.time()
                rec = {"task_id": task["task_id"], "seed": seed, "level": args.level, "attempt": attempt,
                       "model": model.name, "temperature": getattr(model, "temperature", None),
                       "prompt_sha1": hashlib.sha1(prompt.encode()).hexdigest()[:12],
                       "task_n_solutions": task["n_solutions"], "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
                try:
                    res = model(prompt, task=task, attempt=attempt)
                    rec.update(response=res["text"], finish_reason=res["finish_reason"], usage=res["usage"], api_error=None)
                    rec["verdict"] = verify(task, res["text"])
                except ApiError as e:
                    rec.update(response=None, finish_reason=None, usage=None, api_error=str(e), verdict=None)
                rec["latency_s"] = round(time.time() - t0, 2)
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
                v = "API_ERR" if rec["api_error"] else ("PASS" if rec["verdict"]["passed"] else
                                                       "FAIL " + ",".join(sorted({x["code"] for x in rec["verdict"]["reasons"]})))
                print(f"[{i}/{total}] {task['task_id']} #{attempt}: {v}", flush=True)
    s = stats.build(args.out)
    print(json.dumps(s["funnel"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
