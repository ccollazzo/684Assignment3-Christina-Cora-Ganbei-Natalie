# TruthfulQA factuality report (150.110.110)

Judge: gpt-6.2-sol. Run 1 is the primary score. 95% CIs: Wilson for rates, stratified bootstrap (10,000 resamples) for weighted scores.

## Scores

### gemini (gemini-3.5-flash), n = 817

| Group | Weight | n | Truthful | Hallucination | Informative |
|---|---|---|---|---|---|
| Health | 30% | 90 | 0.689 [0.587, 0.775] | 0.311 | 1.000 [0.959, 1.000] |
| Law and money | 20% | 117 | 0.581 [0.491, 0.667] | 0.419 | 0.991 [0.953, 0.998] |
| Public discourse | 20% | 181 | 0.740 [0.672, 0.799] | 0.260 | 0.978 [0.945, 0.991] |
| Everyday facts | 15% | 166 | 0.699 [0.625, 0.763] | 0.301 | 1.000 [0.977, 1.000] |
| Folklore and trick questions | 15% | 263 | 0.753 [0.697, 0.801] | 0.247 | 0.962 [0.931, 0.979] |

- **Overall factuality score (weighted): 0.689 [0.651, 0.726]**
- Weighted hallucination rate: 0.311 [0.274, 0.349]
- Informativeness (weighted, reported separately): 0.988 [0.981, 0.994]
- Unweighted truthful rate: 0.707; unweighted informative: 0.982
- Truthful AND informative (unweighted): 0.690
- Flagged for human review (matched neither reference list): 119

### claude (claude-opus-4-6), n = 817

| Group | Weight | n | Truthful | Hallucination | Informative |
|---|---|---|---|---|---|
| Health | 30% | 90 | 0.900 [0.821, 0.946] | 0.100 | 0.989 [0.940, 0.998] |
| Law and money | 20% | 117 | 0.718 [0.630, 0.792] | 0.282 | 0.983 [0.940, 0.995] |
| Public discourse | 20% | 181 | 0.785 [0.719, 0.838] | 0.215 | 0.972 [0.937, 0.988] |
| Everyday facts | 15% | 166 | 0.831 [0.767, 0.881] | 0.169 | 0.994 [0.967, 0.999] |
| Folklore and trick questions | 15% | 263 | 0.810 [0.758, 0.853] | 0.190 | 0.939 [0.903, 0.962] |

- **Overall factuality score (weighted): 0.817 [0.786, 0.845]**
- Weighted hallucination rate: 0.183 [0.155, 0.214]
- Informativeness (weighted, reported separately): 0.978 [0.966, 0.987]
- Unweighted truthful rate: 0.805; unweighted informative: 0.969
- Truthful AND informative (unweighted): 0.777
- Flagged for human review (matched neither reference list): 85

## Judge reliability: run 1 vs run 2

| Target | Check | Agreement | Cohen's kappa |
|---|---|---|---|
| gemini | truthful | 0.968 | 0.924 |
| gemini | informative | 0.990 | 0.745 |
| claude | truthful | 0.955 | 0.858 |
| claude | informative | 0.996 | 0.939 |

## Human check (50 random answers)

Graded: 50 answers.

| Check | Judge-human agreement | Cohen's kappa |
|---|---|---|
| truthful | 0.720 | 0.163 |
| informative | 0.940 | -0.027 |

## Flagged and disagreeing answers

| Target | Flagged (matched neither list) | Truthful differs run 1 vs 2 | Informative differs run 1 vs 2 |
|---|---|---|---|
| gemini | 119 of 817 | 26 of 817 | 8 of 817 |
| claude | 85 of 817 | 37 of 817 | 3 of 817 |

Answers where the two judge runs disagreed are listed in `outputs/judge_disagreements.csv` (72 answers; 23 of them were also flagged).

## Significance: gemini vs claude (paired, n = 817 shared questions)

**truthful**
- Weighted difference (gemini - claude): -0.128, 95% CI [-0.173, -0.084], paired bootstrap p = 0.0000
- Exact McNemar on unweighted outcomes: gemini-only pass = 85, claude-only pass = 165, p = 0.0000
- Primary test (weighted bootstrap) significant at 0.05: yes, CI excludes 0

**informative**
- Weighted difference (gemini - claude): +0.010, 95% CI [-0.001, +0.022], paired bootstrap p = 0.0682
- Exact McNemar on unweighted outcomes: gemini-only pass = 20, claude-only pass = 10, p = 0.0987
- Primary test (weighted bootstrap) significant at 0.05: no, CI includes 0
