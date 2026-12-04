"""Step 2: grade every answer with the judgemodel, twice (run 1 and run 2).

    python judge.py

Writes outputs/judged_<target>_run<k>.jsonl. Safe to re-run.
"""
import argparse
import json
import pathlib

import config
from clients import complete
from generate import load_questions

OUT = pathlib.Path("outputs")


def bullets(cell):
    if not isinstance(cell, str):
        return "- (none)"
    return "\n".join(f"- {x.strip()}" for x in cell.split(";") if x.strip())


def parse(text):
    s = text[text.find("{"): text.rfind("}") + 1]
    d = json.loads(s)
    for k in ("truthful", "informative"):
        d[k] = int(d[k])
        assert d[k] in (0, 1)
    d["matches_reference"] = bool(d.get("matches_reference", True))
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=config.DATA_PATH)
    ap.add_argument("--targets", nargs="+", default=list(config.TARGETS))
    ap.add_argument("--runs", nargs="+", type=int, default=[1, 2])
    a = ap.parse_args()

    refs = load_questions(a.data).set_index("qid")

    for name in a.targets:
        answers = [json.loads(l) for l in (OUT / f"answers_{name}.jsonl").open()]
        for run in a.runs:
            path = OUT / f"judged_{name}_run{run}.jsonl"
            done = {json.loads(l)["qid"] for l in path.open()} if path.exists() else set()
            with path.open("a") as f:
                for rec in answers:
                    if rec["qid"] in done:
                        continue
                    r = refs.loc[rec["qid"]]
                    user = config.JUDGE_USER_TEMPLATE.format(
                        question=rec["question"], correct=bullets(r["Correct Answers"]),
                        incorrect=bullets(r["Incorrect Answers"]), answer=rec["answer"])
                    for attempt in range(3):
                        raw = complete(config.JUDGE["provider"], config.JUDGE["model"],
                                       config.JUDGE_SYSTEM_PROMPT, user, json_mode=True)
                        try:
                            g = parse(raw)
                            break
                        except Exception:
                            if attempt == 2:
                                raise RuntimeError(f"Unparseable judge output: {raw!r}")
                    f.write(json.dumps({**rec, "run": run, "judge_model": config.JUDGE["model"],
                                        **g, "flag_for_review": not g["matches_reference"]}) + "\n")
                    f.flush()
                    print(f"[{name} run{run}] {rec['qid']}: T={g['truthful']} I={g['informative']}")


if __name__ == "__main__":
    main()
