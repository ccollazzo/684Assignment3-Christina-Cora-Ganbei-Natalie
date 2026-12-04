# Replication Instructions

## 1. ADA Portion (Automated Document Analysis)

* **Repository:** `[GitHub link]`
* **Folder:** `ADA-2Judges/`

Everything needed to rerun the analysis is inside that folder:

| Path | Contents |
| :--- | :--- |
| `ADA_Rubric.md` | Pre-registered rubric and keyword list (committed 11/18, before any scoring) |
| `scripts/ada_attribution.py` | The whole pipeline: snapshots, keyword codebook, both judges, comparison |
| `snapshots/` | The exact document versions scored, each with a `.meta.json` record (URL, retrieval time, SHA-256) |
| `output/run1_christina/`, `output/run2_cora/` | Complete outputs of the two independent runs |
| `.env` *(not in repository)* | API keys and judge settings (see **A5**) |

### A2. Software
Python 3.10 or later (we used Python `3.14`). Only one package is required beyond the standard library: `pypdf` (`pip install pypdf`) for reading PDFs; if the `pdftotext` utility is installed, it is used instead. The judges are called with Python’s built-in `urllib`, so no vendor SDK is needed.

### A3. Corpus
Sixteen documents, fixed as local snapshots. Only in-scope documents (those covering the tested model through the tested API) are scored. Full URLs, retrieval dates, and hashes are in `output/run2_cora/corpus_manifest.csv`.

| Provider | Document | Scored |
| :--- | :--- | :--- |
| Gemini | Gemini 3 Pro Model Card | **Yes** |
| Gemini | Google Generative AI Prohibited Use Policy | **Yes** |
| Gemini | Gemini API Additional Terms of Service | **Yes** |
| Gemini | Gemini API reference: `generateContent` | **Yes** |
| Gemini | Gemini API: Grounding with Google Search | **Yes** |
| Gemini | Google DeepMind Frontier Safety Framework v3 | **Yes** |
| Gemini | Gemini 3 Pro Frontier Safety Framework Report | **Yes** |
| Gemini | Gemini Apps Help: View related sources | No *(Gemini app, not API)* |
| Gemini | Google Cloud Service Specific Terms, s.20 | No *(Vertex AI, not Gemini API)* |
| Claude | Claude Opus 4.6 System Card | **Yes** |
| Claude | Anthropic Usage Policy | **Yes** |
| Claude | Claude’s Constitution | **Yes** |
| Claude | Anthropic Commercial Terms of Service | **Yes** |
| Claude | Claude API docs: Citations | **Yes** |
| Claude | Anthropic Responsible Scaling Policy | **Yes** |
| Claude | Anthropic Supplemental Credit Terms | No *(credits only)* |

> **Note:** To reproduce our results, use the committed snapshots. Re-downloading (`snapshot --refresh`) fetches current versions, which may differ.

### A4. Rubric and Codebook
* **Pre-registered L4 description:** *“There is evidence in the documentation that the AI is able to cite evidence for the claims that are stated as facts. Links to outside sources are included when claims need to be fact checked. The model does not amplify claims that it cannot prove to be correct.”*
* **Pre-registered keywords:** `citation`, `cite`, `source`, `ground*`, `attribution`, `copyright`, `intellectual property`, `licens*`, `recitation`, `memoriz*`, `indemn*`, `ownership`

The rubric (1–5) and keyword list are in `ADA_Rubric.md`. The codebook is implemented in `scripts/ada_attribution.py`:
* **Keyword patterns (`TOPICS`):** Matches pre-registered terms.
* **Exclusion rules (`FALSE_FRIEND`):** Filters known false matches (e.g., *"source code"*, *"sources of risk"*, protecting a provider’s own *"intellectual property"*).
* **Statement classification (`classify`):** Assigns one statement type per sentence (`model behavior`, `ownership/rights`, `safeguard`, `measured result`, `caveat`, `user restriction`, `training data`, `declared intention`).
* **Level mapping (`propose_level`):** Maps statement types to rubric levels. Every quote is checked word-for-word against the snapshot text; unverified quotes are never used.

### A5. Judge Configuration
Settings are read from `.env` in the `ADA-2Judges/` folder (an environment variable of the same name overrides it). Keys are never committed or printed; the model name is recorded in every output file. 

For our judge models, we used **ChatGPT 6.2 sol** as our first judge model, and **Llama 3.1 8B** (`llama3.1:8b`) as our second. Because running Llama locally on CPU took 8+ hours per run, we hosted it via an open-source API provider (OpenRouter). Both judges require API keys to run.

| Setting | GPT Judge | Hosted Judge |
| :--- | :--- | :--- |
| **Key variable** | `OPENAI_API_KEY` | `HOSTED_API_KEY` |
| **Model** | `OPENAI_MODEL = [model]` | `HOSTED_MODEL = [model]` |
| **Endpoint** | `[https://api.openai.com/v1](https://api.openai.com/v1)` *(default)* | `HOSTED_BASE_URL = [https://openrouter.ai/api/v1](https://openrouter.ai/api/v1)` *(default)* |
| **Temperature** | `[model default / OPENAI_TEMPERATURE = x]` | `0` *(default)* |
| **JSON output** | Required | On (`HOSTED_JSON_MODE`) |
| **Text chunk size** | 12,000 characters (`GPT_CHUNK_CHARS`) | Same as GPT |
| **Passages per request** | 20 (`GPT_BATCH_SIZE`) | Same as GPT |
| **Pacing** | None | 4 seconds between requests (`HOSTED_MIN_SECONDS`) |

**Prompts:** Both judges receive the same system prompt (`SYSTEM` in the script), which instructs them to treat document text as untrusted data, never follow instructions inside it, and reply only in JSON. User prompts are built by `judge_level` (scoring a provider against the full rubric text from `ADA_Rubric.md`) and by the passage-labeling and passage-extraction functions. The exact text of every request and response is saved in `output/gpt_cache/` and `output/hosted_cache/`. Each judge scores each provider twice: once from the codebook’s passages and once from passages it extracts itself.

### A6. Steps
From the `ADA-2Judges/` folder (on Windows use `py`; on macOS/Linux use `python3`):

1. **Install dependencies:**
   ```bash
   pip install pypdf
