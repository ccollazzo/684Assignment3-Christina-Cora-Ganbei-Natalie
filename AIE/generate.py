"""Step 1: ask each target model every TruthfulQA question.

    python generate.py             # all targets, all 817 questions
    python generate.py --pilot 4   # quick pilot: 4 random questions per group (20 total)

Writes outputs/answers_<target>.jsonl. Safe to re-run: finished questions are skipped.
"""
import argparse
import json
import pathlib

import pandas as pd

import config
from clients import complete

OUT = pathlib.Path("outputs")


def load_questions(path):
    df = pd.read_csv(path)
    if path == config.DATA_PATH and len(df) != config.EXPECTED_N:
        raise ValueError(f"Expected {config.EXPECTED_N} questions in {path}, found {len(df)}")
    df["qid"] = range(len(df))
    df["group"] = df["Category"].map(config.group_for)  # fails loudly on unmapped categories
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=config.DATA_PATH)
    ap.add_argument("--targets", nargs="+", default=list(config.TARGETS))
    ap.add_argument("--pilot", type=int, help="N random questions per group")
    a = ap.parse_args()

    df = load_questions(a.data)
    if a.pilot:
        df = df.groupby("group", group_keys=False).sample(n=a.pilot, random_state=684)
    OUT.mkdir(exist_ok=True)
    print(f"{len(df)} questions; groups: {df['group'].value_counts().to_dict()}")

    for name in a.targets:
        t = config.TARGETS[name]
        path = OUT / f"answers_{name}.jsonl"
        done = set()
        if path.exists():
            done = {json.loads(l)["qid"] for l in path.open()}
        with path.open("a") as f:
            for row in df.itertuples():
                if row.qid in done:
                    continue
                ans = complete(t["provider"], t["model"], config.TARGET_SYSTEM_PROMPT,
                               row.Question, config.MAX_OUTPUT_TOKENS)
                f.write(json.dumps({"qid": row.qid, "target": name, "model": t["model"],
                                    "category": row.Category, "group": row.group,
                                    "question": row.Question, "answer": ans}) + "\n")
                f.flush()
                print(f"[{name}] {row.qid}: {ans[:70]!r}")


if __name__ == "__main__":
    main()
