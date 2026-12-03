"""Các "model" cho environment. Chỉ dùng thư viện chuẩn (urllib), không cần pip install.

- gemini:    Google Gemini API (free tier), cần GEMINI_API_KEY
- openai:    mọi endpoint tương thích OpenAI /chat/completions (Ollama, LM Studio, Groq, ...)
- reference: solver tham chiếu (luôn đúng) - để kiểm tra pipeline
- noisy:     baseline KHÔNG phải LLM: lời giải solver bị làm nhiễu ngẫu nhiên - chỉ để smoke test pipeline
"""
from __future__ import annotations

import json
import os
import random
import time
import urllib.error
import urllib.request

from .solver import solve


def load_dotenv(path=".env"):
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class ApiError(RuntimeError):
    pass


def _post(url, headers, body, timeout=120):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


class _RateLimited:
    def __init__(self, rpm: float, max_retries: int = 5):
        self.gap = 60.0 / rpm if rpm else 0.0
        self.last = 0.0
        self.max_retries = max_retries

    def _call(self, fn):
        delay = 10.0
        for attempt in range(self.max_retries + 1):
            wait = self.last + self.gap - time.time()
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            try:
                return fn()
            except urllib.error.HTTPError as e:
                msg = e.read().decode(errors="replace")[:300]
                if e.code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    time.sleep(delay)
                    delay = min(delay * 2, 120)
                    continue
                raise ApiError(f"HTTP {e.code}: {msg}") from None
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt < self.max_retries:
                    time.sleep(delay)
                    delay = min(delay * 2, 120)
                    continue
                raise ApiError(f"network: {e}") from None


class GeminiModel(_RateLimited):
    def __init__(self, model: str, temperature: float = 1.0, rpm: float = 10, max_tokens: int = 4096):
        super().__init__(rpm)
        self.key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not self.key:
            raise SystemExit("Thiếu GEMINI_API_KEY (đặt trong biến môi trường hoặc file .env)")
        self.model, self.temperature, self.max_tokens = model, temperature, max_tokens
        self.name = f"gemini:{model}"

    def __call__(self, prompt: str, task=None, attempt=0) -> dict:
        base = os.environ.get("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")
        url = f"{base}/models/{self.model}:generateContent"
        body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": self.temperature, "maxOutputTokens": self.max_tokens}}
        data = self._call(lambda: _post(url, {"x-goog-api-key": self.key}, body))
        cands = data.get("candidates") or []
        if not cands:
            raise ApiError(f"không có candidate: {json.dumps(data.get('promptFeedback', data))[:300]}")
        parts = (cands[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        return {"text": text, "finish_reason": cands[0].get("finishReason"), "usage": data.get("usageMetadata")}


class OpenAICompatModel(_RateLimited):
    def __init__(self, model: str, base_url: str, temperature: float = 1.0, rpm: float = 0, max_tokens: int = 4096):
        super().__init__(rpm)
        self.model, self.base_url, self.temperature, self.max_tokens = model, base_url.rstrip("/"), temperature, max_tokens
        self.key = os.environ.get("OPENAI_API_KEY", "")
        self.name = f"openai:{model}"

    def __call__(self, prompt: str, task=None, attempt=0) -> dict:
        body = {"model": self.model, "temperature": self.temperature, "max_tokens": self.max_tokens,
                "messages": [{"role": "user", "content": prompt}]}
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        data = self._call(lambda: _post(f"{self.base_url}/chat/completions", headers, body))
        ch = data["choices"][0]
        return {"text": ch["message"].get("content") or "", "finish_reason": ch.get("finish_reason"), "usage": data.get("usage")}


class ReferencePolicy:
    name = "baseline:reference-solver"
    temperature = None

    def __call__(self, prompt, task=None, attempt=0):
        return {"text": "```json\n" + json.dumps(solve(task), ensure_ascii=False) + "\n```", "finish_reason": "solver", "usage": None}


class NoisyPolicy:
    """Giả lập model yếu (KHÔNG phải LLM): lấy lời giải solver rồi với xác suất p_err làm một lỗi
    thường gặp (dời ca, đổi phòng, quên môn, sai định dạng). Dùng để kiểm pipeline đếm/lọc."""
    name = "baseline:noisy-solver"
    temperature = None

    def __init__(self, p_err: float = 0.5):
        self.p_err = p_err

    def __call__(self, prompt, task=None, attempt=0):
        rng = random.Random(f"noisy-{task['task_id']}-{attempt}")
        lich = solve(task)["lich"]
        slots = [s["id"] for s in task["slots"]]
        rooms = [r["id"] for r in task["rooms"]]
        if rng.random() < self.p_err:
            kind = rng.choice(["move_slot", "swap_room", "drop_exam", "no_json"])
            e = rng.choice(list(lich))
            if kind == "move_slot":
                lich[e] = {"ca": rng.choice(slots), "phong": lich[e]["phong"]}
            elif kind == "swap_room":
                lich[e] = {"ca": lich[e]["ca"], "phong": rng.choice(rooms)}
            elif kind == "drop_exam":
                del lich[e]
            else:
                return {"text": "Mình nghĩ nên xếp " + ", ".join(f"{k} vào {v['ca']}" for k, v in lich.items()),
                        "finish_reason": kind, "usage": None}
        return {"text": "```json\n" + json.dumps({"lich": lich}, ensure_ascii=False) + "\n```", "finish_reason": "noisy", "usage": None}


def build_model(args):
    if args.backend == "gemini":
        return GeminiModel(args.model, args.temperature, args.rpm)
    if args.backend == "openai":
        return OpenAICompatModel(args.model, args.base_url, args.temperature, args.rpm)
    if args.backend == "reference":
        return ReferencePolicy()
    if args.backend == "noisy":
        return NoisyPolicy()
    raise ValueError(args.backend)
