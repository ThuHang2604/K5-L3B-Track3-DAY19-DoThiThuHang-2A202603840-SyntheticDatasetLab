"""Verifier v1 (bản dùng thật): đọc câu trả lời của model, trả PASS/FAIL + lý do.

Chỉ kiểm ràng buộc của task, KHÔNG so với lời giải mẫu -> lời giải khác mẫu nhưng hợp lệ vẫn PASS.

Mã lý do (một câu trả lời có thể có nhiều lý do, trừ lỗi định dạng thì dừng sớm):
  PARSE_NO_JSON        không tìm thấy khối JSON có khóa "lich"
  PARSE_MULTI_ANSWER   có từ 2 khối JSON chứa "lich" trở lên (rải nhiều đáp án)
  PARSE_DUP_KEY        JSON có khóa trùng (json.loads bình thường sẽ lặng lẽ lấy khóa cuối)
  PARSE_BAD_SHAPE      sai cấu trúc: lich không phải object, entry thiếu/thừa trường, giá trị không phải chuỗi
  MISSING_EXAM         thiếu môn
  UNKNOWN_EXAM         có mã môn không tồn tại
  UNKNOWN_SLOT / UNKNOWN_ROOM   mã ca / phòng không tồn tại
  CAPACITY             số SV > sức chứa phòng
  ROOM_CLASH           hai môn cùng phòng cùng ca
  STUDENT_CONFLICT     hai môn có chung SV thi cùng ca
  UNAVAILABLE          xếp vào ca giảng viên bận
  PRECEDENCE           vi phạm thứ tự bắt buộc
"""
from __future__ import annotations

import json
import re

MAX_ANSWER_CHARS = 20_000
FENCE_RE = re.compile(r"```(?:json|JSON)?\s*\n?(.*?)```", re.S)


class DuplicateKey(ValueError):
    pass


def _no_dup(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise DuplicateKey(k)
        d[k] = v
    return d


def _balanced_objects(text: str):
    """Mọi đoạn {...} cân bằng ngoặc ở mức ngoài cùng (bỏ qua ngoặc trong chuỗi)."""
    out, depth, start, in_str, esc = [], 0, None, False, False
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"' and depth > 0:
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
            if depth == 0:
                out.append(text[start:i + 1])
    return out


def extract_answer(text: str):
    """Trả (obj, lỗi). Chỉ chấp nhận đúng MỘT object JSON có khóa 'lich'."""
    if not isinstance(text, str) or not text.strip():
        return None, ("PARSE_NO_JSON", "câu trả lời rỗng")
    if len(text) > MAX_ANSWER_CHARS:
        return None, ("PARSE_BAD_SHAPE", f"câu trả lời dài {len(text)} ký tự > {MAX_ANSWER_CHARS}")
    chunks = []
    for block in FENCE_RE.findall(text):
        chunks.extend(_balanced_objects(block))
    outside = FENCE_RE.sub(" ", text)
    chunks.extend(_balanced_objects(outside))
    found = []
    for c in chunks:
        try:
            obj = json.loads(c, object_pairs_hook=_no_dup)
        except DuplicateKey as e:
            return None, ("PARSE_DUP_KEY", f"khóa JSON bị trùng: {e}")
        except (json.JSONDecodeError, RecursionError):
            continue
        if isinstance(obj, dict) and "lich" in obj:
            found.append(obj)
    if not found:
        return None, ("PARSE_NO_JSON", "không có khối JSON hợp lệ chứa khóa \"lich\"")
    if len(found) > 1:
        return None, ("PARSE_MULTI_ANSWER", f"có {len(found)} khối JSON chứa \"lich\", chỉ được một")
    return found[0], None


def verify(task: dict, text: str) -> dict:
    obj, err = extract_answer(text)
    if err:
        return {"passed": False, "reasons": [{"code": err[0], "detail": err[1]}]}
    reasons = []

    def bad(code, detail):
        reasons.append({"code": code, "detail": detail})

    lich = obj["lich"]
    if set(obj) != {"lich"}:
        bad("PARSE_BAD_SHAPE", f"object ngoài cùng chỉ được có khóa \"lich\", thấy {sorted(obj)}")
    if not isinstance(lich, dict):
        bad("PARSE_BAD_SHAPE", "\"lich\" phải là object {mã môn: {ca, phong}}")
        return {"passed": False, "reasons": reasons}

    exams = {e["id"]: e for e in task["exams"]}
    slot_idx = {s["id"]: i for i, s in enumerate(task["slots"])}
    rooms = {r["id"]: r for r in task["rooms"]}

    assign = {}
    for eid, entry in lich.items():
        if eid not in exams:
            bad("UNKNOWN_EXAM", f"mã môn không tồn tại: {eid!r}")
            continue
        if not isinstance(entry, dict) or set(entry) != {"ca", "phong"}:
            bad("PARSE_BAD_SHAPE", f"{eid}: phải là object có đúng hai khóa \"ca\", \"phong\"")
            continue
        s, r = entry["ca"], entry["phong"]
        if not isinstance(s, str) or not isinstance(r, str):
            bad("PARSE_BAD_SHAPE", f"{eid}: \"ca\" và \"phong\" phải là chuỗi, thấy {type(s).__name__}/{type(r).__name__}")
            continue
        ok = True
        if s not in slot_idx:
            bad("UNKNOWN_SLOT", f"{eid}: ca {s!r} không tồn tại")
            ok = False
        if r not in rooms:
            bad("UNKNOWN_ROOM", f"{eid}: phòng {r!r} không tồn tại")
            ok = False
        if ok:
            assign[eid] = (s, r)

    for eid in exams:
        if eid not in lich:
            bad("MISSING_EXAM", f"thiếu môn {eid}")

    for eid, (s, r) in assign.items():
        if exams[eid]["students"] > rooms[r]["capacity"]:
            bad("CAPACITY", f"{eid} có {exams[eid]['students']} SV > phòng {r} chứa {rooms[r]['capacity']}")
        if s in task["unavailable"].get(eid, []):
            bad("UNAVAILABLE", f"{eid} xếp vào ca {s} là ca giảng viên bận")

    items = sorted(assign.items())
    for i, (a, (sa, ra)) in enumerate(items):
        for b, (sb, rb) in items[i + 1:]:
            if sa == sb and ra == rb:
                bad("ROOM_CLASH", f"{a} và {b} cùng phòng {ra} ca {sa}")
    for a, b in task["conflicts"]:
        if a in assign and b in assign and assign[a][0] == assign[b][0]:
            bad("STUDENT_CONFLICT", f"{a} và {b} có chung SV nhưng cùng ca {assign[a][0]}")
    for a, b in task["precedence"]:
        if a in assign and b in assign and not slot_idx[assign[a][0]] < slot_idx[assign[b][0]]:
            bad("PRECEDENCE", f"{a} phải trước {b} nhưng {a}@{assign[a][0]}, {b}@{assign[b][0]}")

    return {"passed": not reasons, "reasons": reasons}
