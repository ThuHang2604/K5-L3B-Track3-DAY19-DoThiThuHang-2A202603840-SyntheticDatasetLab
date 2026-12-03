"""Environment: reset(seed) -> quan sát (đề), step(action) -> (quan sát, reward, done, info).

Action là văn bản trả lời của model. Mỗi episode cho tối đa `max_attempts` lần nộp;
nếu FAIL và còn lượt, quan sát tiếp theo là lý do FAIL (feedback của verifier) để model sửa.
Mặc định max_attempts=1 (một lượt, không feedback) - đó là cấu hình dùng để sinh dataset.
"""
from __future__ import annotations

from .tasks import make_task, render_prompt
from .verifier import verify


class ScheduleEnv:
    def __init__(self, level: int = 2, max_attempts: int = 1):
        self.level = level
        self.max_attempts = max_attempts
        self.task = None
        self.trajectory = []
        self.done = True

    def reset(self, seed: int) -> str:
        self.task = make_task(seed, self.level)
        self.trajectory = []
        self.done = False
        obs = render_prompt(self.task)
        self.trajectory.append({"role": "user", "content": obs})
        return obs

    def step(self, action: str):
        if self.done:
            raise RuntimeError("episode đã kết thúc, gọi reset()")
        self.trajectory.append({"role": "assistant", "content": action})
        result = verify(self.task, action)
        attempts = sum(1 for t in self.trajectory if t["role"] == "assistant")
        reward = 1.0 if result["passed"] else 0.0
        self.done = result["passed"] or attempts >= self.max_attempts
        obs = None
        if not self.done:
            obs = "Lịch chưa hợp lệ:\n" + "\n".join(f"- [{r['code']}] {r['detail']}" for r in result["reasons"]) \
                  + "\nHãy sửa và trả lại đúng một khối JSON."
            self.trajectory.append({"role": "user", "content": obs})
        return obs, reward, self.done, {"verdict": result, "attempt": attempts}
