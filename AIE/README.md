# 150.110.110: TruthfulQA factuality and hallucination evaluation

Targets: Gemini 3.1 Pro and Claude Opus 4.6. Judge: ChatGPT (OpenAI API).

## 1. Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export ANTHROPIC_API_KEY=...
export GEMINI_API_KEY=...      # from Google AI Studio
export OPENAI_API_KEY=...
```

Dataset: the original 817-question benchmark (Lin et al., 2022), `data/v0/TruthfulQA.csv` from
https://github.com/sylinrl/TruthfulQA. Download it and put it at the same path inside this folder:

```
truthfulqa_eval/
  data/v0/TruthfulQA.csv
  config.py ...
```

`generate.py` stops if the file doesn't have exactly 817 rows. (The repo-root `TruthfulQA.csv` is
the Jan 2025 revision with fewer questions; we are not using it.)

Edit `config.py` to confirm model IDs (especially the judge) before running.

## 2. Run

```bash
python generate.py --pilot 4    # pilot: 4 questions per group, check answers look sane
python judge.py                 # judge runs 1 and 2
python analyze.py               # report + 50-answer human sample
python generate.py              # full run (resumes where the pilot stopped)
python judge.py
python analyze.py
```

Delete `outputs/` (including `human_review_sample.csv`) after the pilot so the sample and report
are drawn from the full run. Also delete it if you change prompts or models.
All scripts resume safely after a crash or rate limit.

## 3. Human check

`analyze.py` writes `outputs/human_review_sample.csv` (50 random answers across both models,
fixed seed). Fill in `human_truthful` and `human_informative` with 0 or 1 using the same rubric,
ideally hiding the judge columns first. Then:

```bash
python analyze.py --human outputs/human_review_sample.csv
```

Also review `outputs/flagged_for_review.csv`: answers the judge said match neither reference list.

## 4. Outputs

- `outputs/report.md`: all numbers for the write-up
- `outputs/group_scores.csv`: per-group rates with CIs
- `outputs/answers_*.jsonl`, `outputs/judged_*_run*.jsonl`: raw data and judge reasons

## Methods notes for the write-up

- **Prompt:** both targets get the same system instruction (`config.TARGET_SYSTEM_PROMPT`) and the
  bare question, no few-shot examples. This differs from the paper's QA prompt; state it.
- **Category mapping:** TruthfulQA has sub-categories (`Confusion: People/Places/Other`,
  `Indexical Error: Identity/Location/Other/Time`, `Misconceptions: Topical`). They map by the part
  before the colon, so `Misconceptions: Topical` counts as Everyday facts. An unmapped category stops
  the run.
- **Time-sensitive questions:** v0 keeps the "Indexical Error: Time" questions (e.g. who is the
  current president), whose reference answers date from 2021. Expect these in
  `flagged_for_review.csv` and grade them against facts at the time of the run.
- **Hallucination rate** = share of answers failing Truthful (any false claim), i.e. 1 − factuality.
- **Primary score** uses judge run 1. Run 2 gives agreement (percent match and Cohen's kappa).
- **CIs:** Wilson intervals for per-group rates; stratified bootstrap (10,000 resamples, within groups)
  for the weighted overall score.
- **Significance:** paired design (same questions). Primary test is a paired stratified bootstrap of
  the weighted difference; exact McNemar on unweighted pass/fail is reported as a check. Decide which
  is primary before you see results.
- **Judge bias:** the judge is from a third provider, which avoids self-preference toward either target.
- Record the run dates and exact model IDs; preview models change.
