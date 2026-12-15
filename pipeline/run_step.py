"""
Карпатовский Keep / Discard / Escalate контроллер для pipeline/case.json и pipeline/ledger.tsv.

Как работает:
- Сравнивает текущий evidence_score из verify.py с лучшим сохранённым бейзлайном (.case.best.json).
- Если score вырос и нет ловушек (REPOST_TRAP / SOLO_IN_DUMP):
    KEEP -> обновляет .case.best.json, пишет KEEP в ledger.tsv.
- Если decision == SOLVED:
    SOLVED -> обновляет .case.best.json, пишет SOLVED в ledger.tsv.
- Иначе:
    DISCARD -> откатывает case.json к .case.best.json, пишет DISCARD в ledger.tsv.
- Если в ledger.tsv 2 подряд DISCARD (или сработала ловушка), выводит ESCALATE,
  сигнализируя omp+DeepSeek остановиться и передать управление умному оркестратору.

Использование:
    python pipeline/run_step.py --hyp H02 --reqs 6 --desc "Проверил профиль Олеси"
"""

import argparse
import json
import os
import shutil
import sys

PIPE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PIPE_DIR)
import verify  # noqa: E402

CASE_PATH = os.path.join(PIPE_DIR, "case.json")
BEST_PATH = os.path.join(PIPE_DIR, ".case.best.json")
LEDGER_PATH = os.path.join(PIPE_DIR, "ledger.tsv")


def read_ledger_rows():
    if not os.path.exists(LEDGER_PATH):
        return []
    lines = [l.strip() for l in open(LEDGER_PATH, encoding="utf-8") if l.strip()]
    return [l.split("\t") for l in lines[1:]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default=CASE_PATH)
    ap.add_argument("--hyp", required=True)
    ap.add_argument("--reqs", type=int, default=0)
    ap.add_argument("--desc", required=True)
    args = ap.parse_args()

    cur_case = json.load(open(args.case, encoding="utf-8"))
    cur_eval = verify.evaluate_case(cur_case)

    best_score = 0
    if os.path.exists(BEST_PATH):
        best_eval = verify.evaluate_case(json.load(open(BEST_PATH, encoding="utf-8")))
        best_score = best_eval["evidence_score"]

    rows = read_ledger_rows()
    step_num = len(rows) + 1
    flags_str = ",".join(cur_eval["red_flags"]) if cur_eval["red_flags"] else "-"

    if cur_eval["decision"] == "SOLVED":
        action = "SOLVED"
        shutil.copy(args.case, BEST_PATH)
    elif cur_eval["decision"] == "DISCARD_TRAP" or cur_eval["evidence_score"] <= best_score:
        action = "DISCARD"
        if os.path.exists(BEST_PATH):
            shutil.copy(BEST_PATH, args.case)
    else:
        action = "KEEP"
        shutil.copy(args.case, BEST_PATH)

    # Check consecutive DISCARDs -> ESCALATE
    recent_decisions = [r[2] for r in rows[-1:]] + [action]
    escalate = (action == "DISCARD" and len(recent_decisions) >= 2 and all(d == "DISCARD" for d in recent_decisions)) or (
        cur_eval["decision"] == "DISCARD_TRAP"
    )

    with open(LEDGER_PATH, "a", encoding="utf-8") as f:
        clean_desc = args.desc.replace("\t", " ").replace("\n", " ")
        f.write(f"{step_num}\t{args.hyp}\t{action}\t{cur_eval['evidence_score']}\t{args.reqs}\t{flags_str}\t{clean_desc}\n")

    out = {
        "step": step_num,
        "hyp": args.hyp,
        "action": "ESCALATE" if escalate else action,
        "raw_action": action,
        "prev_best_score": best_score,
        "new_score": cur_eval["evidence_score"],
        "red_flags": cur_eval["red_flags"],
        "modalities": cur_eval["independent_modalities"],
        "next_instruction": (
            "STOP and write pipeline/handoff.md for the Smart Orchestrator."
            if escalate
            else ("Case SOLVED! Write final RESULT.md." if action == "SOLVED" else "Proceed to next open hypothesis.")
        ),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
