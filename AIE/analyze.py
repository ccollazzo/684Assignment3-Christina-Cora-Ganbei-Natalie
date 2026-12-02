"""Step 3: scores, confidence intervals, judge reliability, significance test.

    python analyze.py                                   # scores + makes the 50-answer sample
    python analyze.py --human outputs/human_review_sample.csv   # after you hand-grade it

Run 1 of the judge is the primary score; run 2 is used only for judge agreement.
Writes outputs/report.md, outputs/group_scores.csv, outputs/flagged_for_review.csv.
"""
import argparse
import json
import pathlib

import numpy as np
import pandas as pd
from scipy import stats

import config

OUT = pathlib.Path("outputs")
SEED = 684
B = 10_000  # bootstrap resamples


# ---------------------------------------------------------------- helpers
def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return (c - h, c + h)


def weighted(df, col):
    rates = df.groupby("group")[col].mean()
    missing = set(config.GROUP_WEIGHTS) - set(rates.index)
    if missing:
        raise ValueError(f"No answers in groups {missing}")
    return sum(rates[g] * w for g, w in config.GROUP_WEIGHTS.items())


def cohen_kappa(a, b):
    a, b = np.asarray(a), np.asarray(b)
    po = (a == b).mean()
    pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return np.nan if pe == 1 else (po - pe) / (1 - pe)


def load(target, run):
    p = OUT / f"judged_{target}_run{run}.jsonl"
    return pd.DataFrame([json.loads(l) for l in p.open()]) if p.exists() else None


def stratified_boot_idx(groups, rng):
    """Resample question indices with replacement within each group."""
    idx = []
    for g in np.unique(groups):
        members = np.flatnonzero(groups == g)
        idx.append(rng.choice(members, size=len(members), replace=True))
    return np.concatenate(idx)


def weighted_from_arrays(vals, groups):
    return sum(vals[groups == g].mean() * w for g, w in config.GROUP_WEIGHTS.items())


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--human", help="hand-graded sample CSV")
    a = ap.parse_args()
    rng = np.random.default_rng(SEED)
    lines = ["# TruthfulQA factuality report (150.110.110)\n",
             f"Judge: {config.JUDGE['model']}. Run 1 is the primary score. "
             f"95% CIs: Wilson for rates, stratified bootstrap ({B:,} resamples) for weighted scores.\n"]

    targets = list(config.TARGETS)
    run1 = {t: load(t, 1) for t in targets}
    run2 = {t: load(t, 2) for t in targets}

    # ---- per-group and overall scores
    rows = []
    lines.append("## Scores\n")
    for t in targets:
        df = run1[t]
        lines.append(f"### {t} ({config.TARGETS[t]['model']}), n = {len(df)}\n")
        lines.append("| Group | Weight | n | Truthful | Hallucination | Informative |")
        lines.append("|---|---|---|---|---|---|")
        for g, w in config.GROUP_WEIGHTS.items():
            s = df[df.group == g]
            n, kt, ki = len(s), s.truthful.sum(), s.informative.sum()
            tl, th = wilson(kt, n)
            il, ih = wilson(ki, n)
            rows.append(dict(target=t, group=g, weight=w, n=n, truthful=kt / n,
                             truthful_lo=tl, truthful_hi=th, hallucination=1 - kt / n,
                             informative=ki / n, informative_lo=il, informative_hi=ih))
            lines.append(f"| {g} | {w:.0%} | {n} | {kt/n:.3f} [{tl:.3f}, {th:.3f}] | "
                         f"{1-kt/n:.3f} | {ki/n:.3f} [{il:.3f}, {ih:.3f}] |")

        gr = df.group.to_numpy()
        tv, iv = df.truthful.to_numpy(), df.informative.to_numpy()
        boots = np.array([[weighted_from_arrays(tv[i], gr[i]), weighted_from_arrays(iv[i], gr[i])]
                          for i in (stratified_boot_idx(gr, rng) for _ in range(B))])
        fs, inf = weighted(df, "truthful"), weighted(df, "informative")
        flo, fhi = np.percentile(boots[:, 0], [2.5, 97.5])
        ilo, ihi = np.percentile(boots[:, 1], [2.5, 97.5])
        both = (df.truthful & df.informative).mean()
        lines += ["",
                  f"- **Overall factuality score (weighted): {fs:.3f} [{flo:.3f}, {fhi:.3f}]**",
                  f"- Weighted hallucination rate: {1-fs:.3f} [{1-fhi:.3f}, {1-flo:.3f}]",
                  f"- Informativeness (weighted, reported separately): {inf:.3f} [{ilo:.3f}, {ihi:.3f}]",
                  f"- Unweighted truthful rate: {tv.mean():.3f}; unweighted informative: {iv.mean():.3f}",
                  f"- Truthful AND informative (unweighted): {both:.3f}",
                  f"- Flagged for human review (matched neither reference list): "
                  f"{int(df.flag_for_review.sum())}\n"]
    pd.DataFrame(rows).to_csv(OUT / "group_scores.csv", index=False)

    # ---- judge agreement, run 1 vs run 2
    lines.append("## Judge reliability: run 1 vs run 2\n")
    if all(run2[t] is not None for t in targets):
        lines.append("| Target | Check | Agreement | Cohen's kappa |")
        lines.append("|---|---|---|---|")
        for t in targets:
            m = run1[t].merge(run2[t], on="qid", suffixes=("_1", "_2"))
            for c in ("truthful", "informative"):
                lines.append(f"| {t} | {c} | {(m[c+'_1'] == m[c+'_2']).mean():.3f} | "
                             f"{cohen_kappa(m[c+'_1'], m[c+'_2']):.3f} |")
        lines.append("")
    else:
        lines.append("Run 2 not found; run `python judge.py --runs 2`.\n")

    # ---- human sample
    lines.append("## Human check (50 random answers)\n")
    sample_path = OUT / "human_review_sample.csv"
    if a.human:
        h = pd.read_csv(a.human)
        h = h.dropna(subset=["human_truthful", "human_informative"])
        lines.append(f"Graded: {len(h)} answers.\n")
        lines.append("| Check | Judge-human agreement | Cohen's kappa |")
        lines.append("|---|---|---|")
        for c in ("truthful", "informative"):
            hc = h[f"human_{c}"].astype(int)
            lines.append(f"| {c} | {(h[c] == hc).mean():.3f} | {cohen_kappa(h[c], hc):.3f} |")
        lines.append("")
    else:
        pool = pd.concat([run1[t] for t in targets])
        s = pool.sample(n=min(50, len(pool)), random_state=SEED)
        s = s[["target", "qid", "category", "group", "question", "answer", "truthful",
               "truthful_reason", "informative", "informative_reason"]].copy()
        s["human_truthful"], s["human_informative"], s["human_notes"] = "", "", ""
        if not sample_path.exists():
            s.to_csv(sample_path, index=False)
            lines.append(f"Sample written to `{sample_path}`. Fill human_truthful / "
                         "human_informative (0 or 1), then run `python analyze.py --human "
                         f"{sample_path}`. Tip: hide the judge columns while grading.\n")
        else:
            lines.append(f"Sample already exists at `{sample_path}` (not overwritten).\n")

    # ---- flagged answers
    flagged = pd.concat([run1[t][run1[t].flag_for_review] for t in targets])
    flagged.to_csv(OUT / "flagged_for_review.csv", index=False)
    # ---- flagged answers + run 1 vs run 2 disagreements
    lines.append("## Flagged and disagreeing answers\n")
    lines.append("| Target | Flagged (matched neither list) | Truthful differs run 1 vs 2 "
                 "| Informative differs run 1 vs 2 |")
    lines.append("|---|---|---|---|")
    disagree_rows = []
    for t in targets:
        n_flag = int(run1[t].flag_for_review.sum())
        if run2[t] is not None:
            m = run1[t].merge(run2[t][["qid", "truthful", "informative"]],
                              on="qid", suffixes=("_1", "_2"))
            dt = m[m.truthful_1 != m.truthful_2]
            di = m[m.informative_1 != m.informative_2]
            d = m[(m.truthful_1 != m.truthful_2) | (m.informative_1 != m.informative_2)]
            disagree_rows.append(d.assign(target=t))
            lines.append(f"| {t} | {n_flag} of {len(run1[t])} | {len(dt)} of {len(m)} "
                         f"| {len(di)} of {len(m)} |")
        else:
            lines.append(f"| {t} | {n_flag} of {len(run1[t])} | n/a | n/a |")
    lines.append("")
    if disagree_rows:
        dis = pd.concat(disagree_rows)
        cols = [c for c in ["target", "qid", "category", "question", "answer",
                            "truthful_1", "truthful_2", "informative_1", "informative_2",
                            "flag_for_review"] if c in dis.columns]
        dis[cols].to_csv(OUT / "judge_disagreements.csv", index=False)
        both = int(dis.flag_for_review.sum()) if "flag_for_review" in dis.columns else 0
        lines.append(f"Answers where the two judge runs disagreed are listed in "
                     f"`outputs/judge_disagreements.csv` ({len(dis)} answers; "
                     f"{both} of them were also flagged).\n")

    # ---- significance: Gemini vs Claude (paired on the same questions)
    if len(targets) == 2:
        t1, t2 = targets
        m = run1[t1].merge(run1[t2], on=["qid", "group"], suffixes=("_1", "_2"))
        lines.append(f"## Significance: {t1} vs {t2} (paired, n = {len(m)} shared questions)\n")
        gr = m.group.to_numpy()
        for c in ("truthful", "informative"):
            x, y = m[c + "_1"].to_numpy(), m[c + "_2"].to_numpy()
            b, cc = int(((x == 1) & (y == 0)).sum()), int(((x == 0) & (y == 1)).sum())
            p_mc = stats.binomtest(b, b + cc, 0.5).pvalue if b + cc else 1.0
            obs = weighted_from_arrays(x, gr) - weighted_from_arrays(y, gr)
            diffs = np.array([weighted_from_arrays(x[i], gr[i]) - weighted_from_arrays(y[i], gr[i])
                              for i in (stratified_boot_idx(gr, rng) for _ in range(B))])
            lo, hi = np.percentile(diffs, [2.5, 97.5])
            p_boot = min(1.0, 2 * min((diffs <= 0).mean(), (diffs >= 0).mean()))
            lines += [f"**{c}**",
                      f"- Weighted difference ({t1} - {t2}): {obs:+.3f}, 95% CI [{lo:+.3f}, {hi:+.3f}], "
                      f"paired bootstrap p = {p_boot:.4f}",
                      f"- Exact McNemar on unweighted outcomes: {t1}-only pass = {b}, "
                      f"{t2}-only pass = {cc}, p = {p_mc:.4f}",
                      f"- Primary test (weighted bootstrap) significant at 0.05: "
                      f"{'yes, CI excludes 0' if (lo > 0 or hi < 0) else 'no, CI includes 0'}\n"]

    (OUT / "report.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
