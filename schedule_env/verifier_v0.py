"""Verifier v0 - bản viết đầu tiên, GIỮ LẠI để red team so sánh. KHÔNG dùng để lọc dataset.

Cách viết "tự nhiên" nhưng có lỗ:
- regex lấy khối {...} đầu tiên tới } cuối cùng rồi json.loads -> khóa trùng bị nuốt lặng lẽ
- chỉ duyệt các môn CÓ trong câu trả lời -> thiếu môn vẫn qua
- không kiểm kiểu dữ liệu -> "ca": ["S1","S2"] hoặc số nguyên lọt qua vài kiểm tra
- không kiểm mã ca/phòng có tồn tại không
- bỏ qua lặng lẽ mã môn lạ
"""
from __future__ import annotations

import json
import re


def verify(task: dict, text: str) -> dict:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return {"passed": False, "reasons": [{"code": "PARSE_NO_JSON", "detail": "không thấy JSON"}]}
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return {"passed": False, "reasons": [{"code": "PARSE_NO_JSON", "detail": "JSON lỗi"}]}
    lich = obj.get("lich", {}) if isinstance(obj, dict) else {}
    exams = {e["id"]: e for e in task["exams"]}
    rooms = {r["id"]: r for r in task["rooms"]}
    reasons = []
    for eid, entry in lich.items():
        if eid not in exams:
            continue  # bỏ qua môn lạ
        s, r = entry.get("ca"), entry.get("phong")
        if r in rooms and exams[eid]["students"] > rooms[r]["capacity"]:
            reasons.append({"code": "CAPACITY", "detail": eid})
        if s in task["unavailable"].get(eid, []):
            reasons.append({"code": "UNAVAILABLE", "detail": eid})
    keys = list(lich)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if lich[a].get("ca") == lich[b].get("ca") and lich[a].get("phong") == lich[b].get("phong"):
                reasons.append({"code": "ROOM_CLASH", "detail": f"{a},{b}"})
    for a, b in task["conflicts"]:
        if a in lich and b in lich and lich[a].get("ca") == lich[b].get("ca"):
            reasons.append({"code": "STUDENT_CONFLICT", "detail": f"{a},{b}"})
    for a, b in task["precedence"]:
        if a in lich and b in lich and not str(lich[a].get("ca")) < str(lich[b].get("ca")):
            reasons.append({"code": "PRECEDENCE", "detail": f"{a},{b}"})
    return {"passed": not reasons, "reasons": reasons}
