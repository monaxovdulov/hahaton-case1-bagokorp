"""
READ-ONLY объективный оценщик состояния расследования (аналог evaluate_bpb в autoresearch).

Агенту ЗАПРЕЩЕНО редактировать этот файл.
Считает детерминированный `evidence_score`, выявляет красные флаги (ловушки фейков,
одиночные совпадения в дампах, неразрешённые тёзки, галлюцинации без URL)
и возвращает вердикт: SOLVED | KEEP_CANDIDATE | DISCARD | ESCALATE.

Использование:
    python pipeline/verify.py pipeline/case.json
"""

import json
import re
import sys

URL_RE = re.compile(r"^https?://[a-z0-9.-]+\.[a-z]{2,}/", re.I)


def is_valid_url(u: str) -> bool:
    return isinstance(u, str) and bool(URL_RE.match(u.strip()))


def evaluate_case(case: dict) -> dict:
    score = 0
    breakdown = {}
    red_flags = []
    modalities = set()

    # 1. Дифференциальный аудит (+1)
    da = case.get("differential_audit") or {}
    if da.get("target_host") and len(da.get("peer_hosts") or []) >= 2 and len(da.get("unique_routes") or []) >= 1:
        score += 1
        breakdown["differential_audit"] = 1
        modalities.add("text_diff")
    else:
        breakdown["differential_audit"] = 0

    # 2. Первоисточник цели по дате (+2 / штраф -5 за репост-фейк)
    tp = case.get("target_person") or {}
    if tp.get("earlier_copy_detected"):
        score -= 5
        breakdown["target_origin"] = -5
        red_flags.append("REPOST_TRAP")
    elif tp.get("name") and is_valid_url(tp.get("profile_url", "")) and tp.get("event_date") and tp.get("origin_post_date"):
        if tp["origin_post_date"] <= tp["event_date"]:
            score += 2
            breakdown["target_origin"] = 2
            modalities.add("temporal_origin")
        else:
            score -= 3
            breakdown["target_origin"] = -3
            red_flags.append("POST_LATER_THAN_EVENT")
    else:
        breakdown["target_origin"] = 0

    # 3. Пространственно-временные якоря (+2)
    anchors = case.get("anchors") or []
    valid_anchors = [a for a in anchors if a.get("value") and is_valid_url(a.get("source_url", ""))]
    has_sys_id = any(re.match(r"^[A-Z]{2}\d{4}$", str(a.get("system_id", "")).strip()) for a in valid_anchors)
    if len(valid_anchors) >= 2 and has_sys_id:
        score += 2
        breakdown["anchors"] = 2
        modalities.add("route_and_system_id")
    elif len(valid_anchors) >= 1:
        score += 1
        breakdown["anchors"] = 1
    else:
        breakdown["anchors"] = 0

    # 4. Связь в сливе (+3 / штраф -4 за SOLO_IN_DUMP)
    le = case.get("leak_evidence") or {}
    if le.get("is_solo_in_dump"):
        score -= 4
        breakdown["leak_evidence"] = -4
        red_flags.append("SOLO_IN_DUMP")
    elif (
        le.get("is_pair_confirmed")
        and is_valid_url(le.get("dump_url", ""))
        and le.get("target_mask")
        and le.get("partner_mask")
        and float(le.get("room_sim", 0)) >= 0.92
    ):
        score += 3
        breakdown["leak_evidence"] = 3
        modalities.add("leak_dump_pair")
    else:
        breakdown["leak_evidence"] = 0

    # 5. Снятие тёзок и вторая модальность (+3)
    cands = case.get("candidates") or []
    confirmed = [c for c in cands if c.get("verdict") == "confirmed"]
    if len(confirmed) > 1:
        red_flags.append("MULTIPLE_CONFIRMED_CANDIDATES")
        breakdown["disambiguation"] = 0
    elif len(confirmed) == 1:
        cand = confirmed[0]
        sec = cand.get("second_modality_evidence") or {}
        sec_kind = sec.get("kind", "none")
        if sec_kind != "none" and is_valid_url(sec.get("url", "")) and sec.get("detail"):
            score += 3
            breakdown["disambiguation"] = 3
            modalities.add(sec_kind)
        else:
            breakdown["disambiguation"] = 0
            red_flags.append("NO_SECOND_MODALITY")

        # 6. Кросс-платформенная визуальная/идентификационная связка (+3)
        fm = cand.get("cross_platform_face_match") or {}
        if fm.get("confirmed") and float(fm.get("score", 0)) >= 0.72 and len(cand.get("pages") or []) >= 2:
            score += 3
            breakdown["cross_platform_match"] = 3
            modalities.add("visual_face")
        elif len(cand.get("pages") or []) >= 1 and all(is_valid_url(u) for u in cand.get("pages")):
            score += 1
            breakdown["cross_platform_match"] = 1
        else:
            breakdown["cross_platform_match"] = 0
    else:
        breakdown["disambiguation"] = 0
        breakdown["cross_platform_match"] = 0

    # Проверка заполненности итогового ответа
    ans = case.get("answer") or {}
    ans_pages = ans.get("pages") or []
    ans_valid = bool(ans.get("name")) and len(ans_pages) >= 1 and all(is_valid_url(u) for u in ans_pages)
    if ans.get("name") and not ans_valid:
        red_flags.append("INVALID_ANSWER_URLS")

    # Итоговое решение
    if score >= 12 and not red_flags and len(modalities) >= 3 and ans_valid:
        decision = "SOLVED"
    elif "REPOST_TRAP" in red_flags or "SOLO_IN_DUMP" in red_flags:
        decision = "DISCARD_TRAP"
    elif red_flags:
        decision = "NEEDS_FIX"
    else:
        decision = "IN_PROGRESS"

    return {
        "case_id": case.get("case_id", ""),
        "evidence_score": score,
        "max_score": 14,
        "independent_modalities": sorted(modalities),
        "modalities_count": len(modalities),
        "red_flags": red_flags,
        "answer_ready": ans_valid,
        "decision": decision,
        "breakdown": breakdown,
    }


def main():
    if len(sys.argv) < 2:
        print("Usage: python pipeline/verify.py <path_to_case.json>")
        sys.exit(1)
    case = json.load(open(sys.argv[1], encoding="utf-8"))
    res = evaluate_case(case)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
