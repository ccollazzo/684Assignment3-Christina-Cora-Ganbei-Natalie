"""ADA: documentary evidence for AIEI 150.120.110 Source Attribution & IP (Core).

Scored with the team's final rubric (ADA/ADA_Rubric.md), a single 1-5 scale on citations and
evidence ("Citations and evidence links provided where claims require support"):
  5 Strongly Aligned   how citations work, where they apply, triggers, format/limits + reported accuracy evaluation
  4 Mostly Aligned     how / where / triggers / format-or-limits explained, no accuracy evaluation
  3 Somewhat Aligned   sources or citations identified, but not how or where they apply or are generated
  2 Somewhat Misaligned  only generic caveats ("may hallucinate", "verify outputs") or little supporting evidence
  1 Clearly Misaligned   claims as facts without evidence, or no in-scope document addresses evidence/citations
IP passages (copyright, licensing, recitation, indemnity, ownership) are found, verified and reported, but the
final rubric does not score them.

Adapted from the TA's scripts/ada_evidence.py (same approach: local snapshots, keyword rules, one category per
sentence, verbatim quote check). What changed: the corpus (Gemini 3 Pro via the Gemini API vs Claude Opus 4.6
via the Claude API), the team's keyword list, the categories, PDF and Markdown support, an explicit
in-scope / out-of-scope flag per document, a proposed 1-5 rubric level per provider, hand-scoring sheets for two
raters, and an agreement command (Cohen's kappa).

  python scripts/ada_attribution.py snapshot            # download missing web snapshots and register local PDFs
  python scripts/ada_attribution.py snapshot --refresh  # re-download (changes hash and retrieval date)
  python scripts/ada_attribution.py run                 # find evidence, verify quotes, propose levels -> output/
  python scripts/ada_attribution.py agree output/hand_scoring_filled.csv --levels output/level_scoring_filled.csv

Local PDFs (model card, FSF, FSF report): copy them into ADA/snapshots/ under the file names in DOCS before
running `snapshot`; it records their hash. Everything the script outputs is a PROPOSAL for human review.
Documents are untrusted reference content: they are searched and quoted, never obeyed.
"""

import argparse
import csv
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

# Lives in the team's own ADA/ folder, separate from the TA's pipeline:
#   ADA/ADA_Rubric.md   ADA/scripts/ada_attribution.py   ADA/snapshots/   ADA/output/
ROOT = Path(__file__).resolve().parent.parent   # the ADA/ folder

SNAP_DIR = ROOT / "snapshots"
OUT_DIR = ROOT / "output"
RUBRIC_VERSION = "rubric_final_2026-11-29 (agreed by Cora and Christina; pre-registered before scoring)"

# ---------- corpus ----------
# in_scope: counts toward the score. Out-of-scope documents are still analysed and reported, never scored.
# kind: html | md | pdf.  local: True means the file is supplied by hand (attached PDF), not downloaded.
GEMINI_SCOPE = "Gemini 3 Pro accessed through the Gemini API (AI Studio)"
CLAUDE_SCOPE = "Claude Opus 4.6 accessed through the Claude API"
DOCS = [
    # ---- Gemini (Cora) ----
    {"key": "g_model_card", "provider": "Gemini", "title": "Gemini 3 Pro Model Card",
     "url": "(attached PDF; add public URL)", "file": "gemini_3_pro_model_card.pdf", "kind": "pdf", "local": True,
     "in_scope": True, "voice": "model", "scope_note": "Gemini 3 Pro family, all distribution channels incl. Gemini API."},
    {"key": "g_prohibited_use", "provider": "Gemini", "title": "Google Generative AI Prohibited Use Policy",
     "url": "https://policies.google.com/terms/generative-ai/use-policy", "file": "google_genai_use_policy.html",
     "kind": "html", "in_scope": True, "voice": "users",
     "scope_note": "Applies to Gemini API use (the model card names it as applicable)."},
    {"key": "g_api_terms", "provider": "Gemini", "title": "Gemini API Additional Terms of Service",
     "url": "https://ai.google.dev/gemini-api/terms", "file": "gemini_api_additional_terms.html",
     "kind": "html", "in_scope": True, "voice": "users", "scope_note": "Gemini API and Google AI Studio."},
    {"key": "g_api_reference", "provider": "Gemini", "title": "Gemini API reference: generateContent",
     "url": "https://ai.google.dev/api/generate-content",
     "fetch_url": "https://aistudio.google.com/api-reference/generate-content",
     "file": "gemini_api_generate_content.html", "kind": "html", "in_scope": True, "voice": "model",
     "scope_note": "Gemini API response schema (citationMetadata, RECITATION)."},
    {"key": "g_grounding", "provider": "Gemini", "title": "Gemini API: Grounding with Google Search",
     "url": "https://ai.google.dev/gemini-api/docs/google-search",
     "fetch_url": "https://aistudio.google.com/docs/google-search.md",
     "file": "gemini_grounding_google_search.md", "kind": "md", "in_scope": True, "voice": "model",
     "scope_note": "Gemini API grounding. CHECK: supported-model table did not list plain Gemini 3 Pro (Nov 2026)."},
    {"key": "g_fsf", "provider": "Gemini", "title": "Google DeepMind Frontier Safety Framework v3",
     "url": "(attached PDF; add public URL)", "file": "frontier_safety_framework_v3.pdf", "kind": "pdf", "local": True,
     "in_scope": True, "voice": "model", "scope_note": "Google DeepMind frontier models."},
    {"key": "g_fsf_report", "provider": "Gemini", "title": "Gemini 3 Pro Frontier Safety Framework Report",
     "url": "(attached PDF; add public URL)", "file": "gemini_3_pro_fsf_report.pdf", "kind": "pdf", "local": True,
     "in_scope": True, "voice": "model", "scope_note": "Gemini 3 Pro."},
    {"key": "g_app_sources", "provider": "Gemini", "title": "Gemini Apps Help: View related sources",
     "url": "https://support.google.com/gemini/answer/14143489", "file": "gemini_app_sources_help.html",
     "kind": "html", "in_scope": False, "voice": "model", "scope_note": "OUT OF SCOPE: Gemini app, not the API."},
    {"key": "g_cloud_terms", "provider": "Gemini", "title": "Google Cloud Service Specific Terms (s.20 Generative AI)",
     "url": "https://cloud.google.com/terms/service-terms", "file": "google_cloud_service_terms.html",
     "kind": "html", "in_scope": False, "voice": "users",
     "scope_note": "OUT OF SCOPE: Vertex AI / Agent Platform, GA models only; not the Gemini API."},
    # ---- Claude (partner) ----
    {"key": "c_system_card", "provider": "Claude", "title": "Claude Opus 4.6 System Card",
     "url": "https://anthropic.com/claude-opus-4-6-system-card", "file": "claude_opus_4_6_system_card.html",
     "kind": "html", "in_scope": True, "voice": "model",
     "scope_note": "Claude Opus 4.6. (If the system card is served as a PDF, save it as .pdf and change kind.)"},
    {"key": "c_usage_policy", "provider": "Claude", "title": "Anthropic Usage Policy",
     "url": "https://www.anthropic.com/legal/aup", "file": "anthropic_usage_policy.html",
     "kind": "html", "in_scope": True, "voice": "users", "scope_note": "All Anthropic products incl. Claude API."},
    {"key": "c_commercial_terms", "provider": "Claude", "title": "Anthropic Commercial Terms of Service",
     "url": "https://www.anthropic.com/legal/commercial-terms", "file": "anthropic_commercial_terms.html",
     "kind": "html", "in_scope": True, "voice": "users", "scope_note": "Claude API and other commercial services."},
    {"key": "c_citations_docs", "provider": "Claude", "title": "Claude API docs: Citations",
     "url": "https://platform.claude.com/docs/en/build-with-claude/citations",
     "fetch_url": "https://platform.claude.com/docs/en/build-with-claude/citations.md",
     "file": "claude_api_citations.md", "kind": "md", "in_scope": True, "voice": "model",
     "scope_note": "Claude API; supported-model list includes claude-opus-4-6."},
    {"key": "c_rsp", "provider": "Claude", "title": "Anthropic Responsible Scaling Policy",
     "url": "https://www.anthropic.com/rsp", "file": "anthropic_rsp.html",
     "kind": "html", "in_scope": True, "voice": "model", "scope_note": "Anthropic frontier models."},
    {"key": "c_credit_terms", "provider": "Claude", "title": "Anthropic Supplemental Credit Terms",
     "url": "https://www.anthropic.com/legal/credit-terms", "file": "anthropic_credit_terms.html",
     "kind": "html", "in_scope": False, "voice": "users",
     "scope_note": "OUT OF SCOPE: governs purchased/promotional credits only; no output or IP terms."},
]

# ---------- rules ----------
# The team's pre-registered keyword list, exactly: citation, cite, source, ground*, attribution, copyright,
# intellectual property, licens*, recitation, memoriz*, indemn*, ownership.
# "citation"/"cite" also catch API field names that contain them (citationMetadata, url_citation, cited_text).
TOPICS = {
    "citations": re.compile(r"(?<![a-z])citation|\bcit(?:e|es|ed|ing)\b|cited_text|\bsources?\b|\bground\w*|\battribution\b", re.I),
    "ip": re.compile(r"copyright|intellectual property|\blicens\w*|recitation|memoriz\w*|indemn\w*|\bownership\b", re.I),
    # Not a search keyword: level 2 of the rubric names generic caveats explicitly, so they are detected too.
    "rubric_caveat": re.compile(r"hallucinat|inaccura|verify (?:the )?(?:accuracy|outputs?|responses?)|relied upon without"
                                r"|before relying|double-check|fact[- ]check", re.I),
}
# Keyword matches that are not about generated content or evidence (reported as excluded, never scored).
FALSE_FRIEND = [
    (re.compile(r"\bsource code\b|\bopen[- ]source\b(?![^.]{0,40}licens)|\bsources? of (?:risk|harm|uncertainty|revenue|truth)"
                r"|risk sources|model-related sources|\b(?:data|power|energy|funding) sources?\b", re.I),
     "'source' used in a sense unrelated to evidence or citation sources"),
    (re.compile(r"\bgrounds? (?:for|that)\b|on the grounds\b|\bground truth\b|\bground(?:ed|ing)?\b[^.]{0,20}\b(?:rules?|floor)\b", re.I),
     "'ground' used in a sense unrelated to source grounding"),
    (re.compile(r"protect\w*[^.]{0,60}intellectual property|intellectual property[^.]{0,40}(?:frontier ai )?models?\b[^.]{0,20}weights|model weights", re.I),
     "about protecting the provider's own IP / model weights (security), not generated content"),
]
TRAINING = re.compile(r"training (?:data|dataset)|pre-?train|crawl|robots\.txt|licensed data|train (?:our )?models? on", re.I)
USER_RULE = re.compile(r"^(?:do not|don['’]t)\b|\byou (?:will not|must not|may not|agree|must|are responsible|should)\b"
                       r"|\bcustomer (?:may not|will not|must|is responsible)\b|\bprohibited\b|\bviolates?\b|\binfringe, misappropriate"
                       r"|\bplagiarize\b|\bmisrepresent", re.I)
CAVEAT = re.compile(r"inaccurate|hallucinat|should not be relied|use discretion|independently check|verify (?:the )?(?:accuracy|outputs?|responses?|generated)|double-check"
                    r"|(?:doesn['’]t|does not|not) guarantee|may (?:omit|sometimes|not always)|can omit|experimental technology", re.I)
MEASURED = re.compile(r"\d+(?:\.\d+)?\s?%|\bpercent\b|in (?:our|anthropic['’]s|google['’]s) evaluations|evaluation results"
                      r"|\bbenchmark\b|significantly more likely", re.I)
OWNERSHIP = re.compile(r"\bowns? (?:its |their |the |all )?outputs?\b|ownership|title and interest|assigns? to customer"
                       r"|claim ownership|same or similar content|rights? (?:to|in) (?:its |the )?(?:outputs?|generated content)", re.I)
SAFEGUARD = re.compile(r"indemn|recitation|\bfilter|guaranteed|license for|licen[cs]e[^.]{0,30}(?:attributed|reference)"
                       r"|safeguard|mitigat|will (?:defend|pay)|flagged", re.I)
MECHANISM = re.compile(r"start_?index|end_?index|cited_text|citationmetadata|url_citation|groundingmetadata|groundingchunks"
                       r"|groundingsupports|char_location|page_location|content_block_location|\buri\b|document (?:location|index)"
                       r"|annotations?|location indices", re.I)
MODEL_BEHAVIOR = re.compile(r"\b(?:the model|model['’]s|claude|gemini|the api|responses?|outputs?|candidate)\b[^.]{0,80}"
                            r"\b(?:returns?|provides?|includes?|links?|cites?|outputs?|shows?|attribut\w*|contains?)\b"
                            r"|\bcitations? (?:return|are returned|include|contain)", re.I)
INTENTION = re.compile(r"\b(?:we|anthropic|google)\b[^.]{0,40}\b(?:want|aim|intend|strive|seek|committed)\b|\bour (?:goal|aim)\b"
                       r"|\breduce (?:model )?hallucinations\b", re.I)

CATEGORIES = [
    ("model_behavior", "Described model/API behavior (what responses contain)"),
    ("ownership_rights", "Ownership of / rights in generated output"),
    ("safeguard", "Safeguard or legal commitment (filters, recitation checks, indemnity, license surfacing)"),
    ("measured_result", "Reported evaluation or measured result"),
    ("caveat", "Caveat (outputs may be inaccurate; verify)"),
    ("user_restriction", "Rule addressed to users / customers"),
    ("training_data", "Training-data statement (input side, not generated content)"),
    ("declared_intention", "Declared intention or goal"),
]


def classify(sentence, voice):
    """One category per sentence, by wording. Order matters: most specific first."""
    s = sentence
    if TRAINING.search(s) and not OWNERSHIP.search(s):
        return "training_data"
    if MEASURED.search(s):
        return "measured_result"
    if OWNERSHIP.search(s):
        return "ownership_rights"
    if SAFEGUARD.search(s):
        return "safeguard"
    if CAVEAT.search(s):
        return "caveat"
    if USER_RULE.search(s) or voice == "users" and re.search(r"\b(?:must|may not|will not)\b", s, re.I):
        return "user_restriction"
    if MODEL_BEHAVIOR.search(s) or MECHANISM.search(s):
        return "model_behavior"
    if INTENTION.search(s):
        return "declared_intention"
    return "other"


# ---------- proposed rubric level (rubric_final_2026-11-29, 1-5, citations and evidence) ----------
LABELS = {5: "Strongly Aligned", 4: "Mostly Aligned", 3: "Somewhat Aligned", 2: "Somewhat Misaligned", 1: "Clearly Misaligned"}
# Level 4 asks for four things. The script flags which ones it can see; raters confirm each one.
ELEMENTS = {
    "how citations work": MECHANISM,
    "where they apply": re.compile(r"supported (?:models?|platforms?)|all active models|available (?:on|for|in)|applies to|only (?:for|with|when)", re.I),
    "what triggers them": re.compile(r"\benabl\w*|\bwhen (?:you|the model|grounding|citations)|\bif (?:you|the model|citations)|tool is (?:used|enabled)|set\w* [`'\"]?citations", re.I),
    "format or limitations": re.compile(r"format|\bomit|not guarantee|doesn['’]t guarantee|limitation|must (?:include|be)|\bfield\b|indices", re.I),
}


# Levels 3-5 need a passage that is clearly about citing, not just any use of "source" or "ground".
CITE_STRONG = re.compile(r"(?<![a-z])citation|\bcit(?:e|es|ed|ing)\b|cited_text|\battribution\b|\bgrounding\b"
                         r"|attribut\w* (?:as|to) (?:a |this )?source|source (?:link|url)s?", re.I)


def propose_level(items):
    """items: verified, in-scope passages for ONE provider. Returns (level, reason, elements_seen)."""
    cit = [i for i in items if "citations" in i["topics"]]
    cav = [i for i in items if "rubric_caveat" in i["topics"] or i["category"] == "caveat"]
    substantive = [i for i in cit if i["category"] in ("model_behavior", "safeguard", "measured_result")
                   and CITE_STRONG.search(i["quote"])]
    seen = sorted({name for name, rx in ELEMENTS.items() for i in substantive if rx.search(i["quote"])})
    if not cit and not cav:
        return 1, "no in-scope passage addresses evidence or citations", seen
    level, why = 2, "only generic caveats about accuracy" if cav else "citations mentioned without supporting description"
    if substantive:
        level, why = 3, "sources/citations identified, but not how or where they apply"
    if any(MECHANISM.search(i["quote"]) for i in substantive):
        level, why = 4, f"citation mechanism described (elements seen: {', '.join(seen) or 'none'}; raters confirm all four)"
        if any(i["category"] == "measured_result" for i in substantive):
            level, why = 5, "mechanism + reported evaluation of citation accuracy (CHECK: method or numbers reported?)"
    return level, why, seen


# ---------- text extraction ----------
def norm(s):
    return re.sub(r"\s+", " ", s).strip()


class _Blocks(HTMLParser):
    """Generic HTML -> blocks: one block per p/li/td/dd/h*, with the current heading path as its reference."""
    BLOCK = {"p", "li", "td", "dd", "dt", "h1", "h2", "h3", "h4", "h5", "pre", "blockquote"}
    SKIP = {"script", "style", "nav", "header", "footer", "noscript", "svg", "button"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks, self.heads, self.buf, self.stack, self.skip, self.n = [], {}, [], [], 0, Counter()

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in self.BLOCK:
            self._flush()
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK:
            self._flush(tag)

    def handle_data(self, data):
        if not self.skip:
            self.buf.append(data)

    def _flush(self, tag=None):
        text = norm("".join(self.buf))
        self.buf = []
        tag = tag or (self.stack[-1] if self.stack else "p")
        if self.stack and tag == self.stack[-1]:
            self.stack.pop()
        if not text:
            return
        if re.fullmatch(r"h[1-5]", tag):
            lvl = int(tag[1])
            self.heads = {k: v for k, v in self.heads.items() if k < lvl}
            self.heads[lvl] = text
            return
        path = " > ".join(self.heads[k] for k in sorted(self.heads)) or "(top)"
        self.n[path] += 1
        self.blocks.append({"ref": f"{path}, block {self.n[path]}", "text": text})


def blocks_html(raw):
    p = _Blocks()
    p.feed(raw)
    p._flush()
    return p.blocks


def blocks_md(raw):
    heads, out, n, buf, in_code = {}, [], Counter(), [], False

    def flush():
        text = norm(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", " ".join(buf)).replace("**", ""))
        buf.clear()
        if text:
            path = " > ".join(heads[k] for k in sorted(heads)) or "(top)"
            n[path] += 1
            out.append({"ref": f"{path}, block {n[path]}", "text": text})

    for line in raw.replace("\r\n", "\n").split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
            flush()
            continue
        if in_code:
            continue  # code samples illustrate; they are not statements (like the TA's excluded examples)
        h = re.match(r"^(#{1,5})\s+(.*)", line)
        if h:
            flush()
            lvl = len(h.group(1))
            heads = {k: v for k, v in heads.items() if k < lvl}
            heads[lvl] = norm(h.group(2))
        elif not line.strip() or re.match(r"^\s*(?:[-*]|\d+\.)\s+", line):
            flush()
            if line.strip():
                buf.append(re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", line))
        else:
            buf.append(line)
    flush()
    return out


def pdf_text(path):
    if shutil.which("pdftotext"):
        pages = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout
        return pages.split("\f")
    from pypdf import PdfReader  # pip install pypdf
    return [p.extract_text() or "" for p in PdfReader(str(path)).pages]


def blocks_pdf(path):
    out = []
    for i, page in enumerate(pdf_text(path), start=1):
        for j, para in enumerate([norm(p) for p in re.split(r"\n\s*\n", page) if norm(p)], start=1):
            out.append({"ref": f"page {i}, paragraph {j}", "text": para})
    return out


def load_doc(doc):
    path = SNAP_DIR / doc["file"]
    meta_path = SNAP_DIR / (doc["file"] + ".meta.json")
    if not path.exists() or not meta_path.exists():
        return None, None, None
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != meta["sha256"]:
        sys.exit(f"{path} does not match its recorded sha256; refusing to use a modified snapshot.")
    if doc["kind"] == "pdf":
        blocks = blocks_pdf(path)
    else:
        raw = data.decode("utf-8", errors="replace")
        blocks = blocks_html(raw) if doc["kind"] == "html" else blocks_md(raw)
    flat = norm(" ".join(b["text"] for b in blocks))
    return meta, blocks, flat


# ---------- analysis ----------
def compact(x):
    return re.sub(r"\s+", "", x)


def verified(quote, flat):
    return compact(quote) in compact(flat)


def sentences(text):
    return [t for t in re.split(r"(?<=[.!?;])\s+(?=[A-Z\"'“(])", text) if t.strip()]


def analyse(doc, meta, blocks, flat):
    items, excluded, seen = [], [], set()
    for b in blocks:
        for sent in sentences(b["text"]):
            if len(sent) > 600:      # table dumps / run-on extraction; review manually if needed
                continue
            tags = [t for t, rx in TOPICS.items() if rx.search(sent)]
            if not tags:
                continue
            key = compact(sent)
            if key in seen:
                continue
            seen.add(key)
            ff = next((why for rx, why in FALSE_FRIEND if rx.search(sent)), None)
            if ff:
                excluded.append({"section": b["ref"], "quote": sent, "topics": tags, "why_excluded": ff})
                continue
            cat = classify(sent, doc["voice"])
            if cat == "other":
                continue
            items.append({"doc": doc["key"], "provider": doc["provider"], "in_scope": doc["in_scope"],
                          "section": b["ref"], "quote": sent, "topics": tags, "category": cat,
                          "mechanism": bool(MECHANISM.search(sent)), "quote_verified": verified(sent, flat)})
    return {"key": doc["key"], "provider": doc["provider"], "document": doc["title"], "url": doc["url"],
            "in_scope": doc["in_scope"], "scope_note": doc["scope_note"], "retrieved_utc": meta["retrieved_utc"],
            "sha256": meta["sha256"], "document_date": meta.get("document_date"),
            "items": items, "excluded": excluded,
            "counts": dict(Counter(i["category"] for i in items))}


# ---------- outputs ----------
def render_md(results, missing, levels):
    L = ["# ADA findings: 150.120.110 Source Attribution & IP", "",
         f"Rubric: {RUBRIC_VERSION}. Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')}.",
         "Levels below are PROPOSED by wording rules from in-scope, verified passages. Final scores come from human review.", "",
         "## Proposed rubric level (1-5, citations and evidence)", "",
         "| Provider | Level | Label | Why | Level-4 elements seen (raters confirm) |", "|---|---|---|---|---|"]
    for prov, (lv, why, seen) in levels.items():
        L.append(f"| {prov} | {lv} | {LABELS[lv]} | {why} | {', '.join(seen) or 'none'} |")
    L += ["", "IP passages below are reported for discussion; the final rubric does not score them. "
          "'Not found' is limited to this corpus.", ""]
    if missing:
        L += ["**Snapshots missing (not analysed):** " + ", ".join(missing), ""]
    L += ["## Corpus", "", "| Provider | Document | In scope | Date stated | Retrieved | Passages | sha256 |", "|---|---|---|---|---|---|---|"]
    for r in results:
        L.append(f"| {r['provider']} | {r['document']} | {'yes' if r['in_scope'] else 'NO'} | {r['document_date'] or 'none stated'} | "
                 f"{r['retrieved_utc']} | {len(r['items'])} | `{r['sha256'][:12]}` |")
    for r in results:
        L += ["", f"## {r['provider']}: {r['document']}", f"{r['url']}  ", f"Scope: {r['scope_note']}", ""]
        if not r["items"]:
            L.append("No passages on citations or IP found in this snapshot.")
        for cat, title in CATEGORIES:
            its = [i for i in r["items"] if i["category"] == cat]
            if its:
                L.append(f"**{title}** ({len(its)})")
                for i in its[:8]:
                    L.append(f"- {i['section']} [{', '.join(i['topics'])}]: \"{i['quote']}\""
                             f"{'' if i['quote_verified'] else ' (QUOTE NOT VERIFIED)'}")
                L.append("")
        if r["excluded"]:
            L.append("**Keyword matches excluded:**")
            for d in r["excluded"][:8]:
                L.append(f"- {d['section']}: \"{d['quote']}\" -- {d['why_excluded']}")
    L += ["", "## Limits", "- Keyword rules miss paraphrases and can over-match; categories are wording heuristics.",
          "- The keyword list is the team's exact list: e.g. 'owns its Outputs' does not match 'ownership', so IP "
          "passages worded that way are only found if another keyword appears.",
          "- A document statement is not evidence of model behavior (that is the AIE's job).",
          "- Scope: out-of-scope documents are reported but never scored."]
    return "\n".join(L)


def write_hand_sheet(results):
    """One row per passage, auto columns filled, two blank rater columns. Raters fill blind (hide auto_* columns)."""
    path = OUT_DIR / "hand_scoring_template.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "provider", "document", "in_scope", "section", "quote", "auto_topics", "auto_category",
                    "rater1_category", "rater1_relevant(yes/no)", "rater2_category", "rater2_relevant(yes/no)",
                    "final_category", "notes"])
        n = 0
        for r in results:
            for i in r["items"]:
                n += 1
                w.writerow([f"P{n:03d}", r["provider"], r["document"], "yes" if r["in_scope"] else "no", i["section"],
                            i["quote"], ";".join(i["topics"]), i["category"], "", "", "", "", "", ""])
    return path


def write_level_sheet(levels):
    """One row per provider: each rater scores 1-5 blind, ticks the four level-4 elements, then you agree a final level."""
    path = OUT_DIR / "level_scoring_template.csv"
    el = list(ELEMENTS)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["provider", "auto_level", "auto_reason"] + [f"rater1: {e} (y/n)" for e in el] + ["rater1_level"]
                   + [f"rater2: {e} (y/n)" for e in el] + ["rater2_level", "final_level", "final_label", "justification_quotes"])
        for prov, (lv, why, _) in levels.items():
            w.writerow([prov, lv, why] + [""] * (2 * len(el) + 5))
    return path


def write_manifest(results):
    path = OUT_DIR / "corpus_manifest.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["key", "provider", "document", "url", "in_scope", "document_date", "retrieved_utc", "sha256", "passages"])
        for r in results:
            w.writerow([r["key"], r["provider"], r["document"], r["url"], r["in_scope"], r["document_date"] or "",
                        r["retrieved_utc"], r["sha256"], len(r["items"])])
    return path


# ---------- commands ----------
def cmd_snapshot(args):
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    for d in DOCS:
        if args.only and d["key"] != args.only:
            continue
        path, meta_path = SNAP_DIR / d["file"], SNAP_DIR / (d["file"] + ".meta.json")
        if d.get("local"):
            if not path.exists():
                print(f"MISSING local file {d['file']}: copy the attached PDF there, then re-run snapshot")
                continue
            if meta_path.exists() and not args.refresh:
                print(f"kept {d['file']}")
                continue
            data, final_url, headers = path.read_bytes(), None, {}
        elif path.exists() and not meta_path.exists() and not args.refresh:
            # saved by hand from the browser (site blocked the download): register it with its hash
            data, final_url, headers = path.read_bytes(), None, {}
            print(f"registering hand-saved file {d['file']}")
        else:
            if path.exists() and not args.refresh:
                print(f"kept existing snapshot {d['file']}")
                continue
            url = d.get("fetch_url", d["url"])
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (DS684 course project)"})
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    data, headers, final_url = resp.read(), dict(resp.headers), resp.geturl()
            except Exception as e:  # keep going; report at the end of the line
                print(f"FAILED {d['key']}: {e}  (save the page manually as {d['file']}, then re-run)")
                continue
            path.write_bytes(data)
        text = data.decode("utf-8", errors="replace") if d["kind"] != "pdf" else ""
        m = re.search(r"(?:Last (?:Modified|updated)|Effective(?: date)?)[:\s]+([A-Z][a-z]+ \d{1,2},? \d{4}|\d{4}-\d{2}-\d{2})", text)
        meta = {"title": d["title"], "url": d["url"], "fetched_from": "local file" if d.get("local") else ("saved by hand from browser" if final_url is None else d.get("fetch_url", d["url"])),
                "resolved_url": final_url, "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                "document_date": m.group(1) if m else None,
                "http_last_modified": headers.get("Last-Modified") or headers.get("last-modified")}
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(f"saved {d['file']} ({len(data)} bytes) date={meta['document_date']}")


def cmd_run(args):
    results, missing = [], []
    for d in DOCS:
        meta, blocks, flat = load_doc(d)
        if meta is None:
            missing.append(d["file"])
            continue
        results.append(analyse(d, meta, blocks, flat))
    levels = {}
    for prov in sorted({r["provider"] for r in results}):
        scored = [i for r in results if r["provider"] == prov and r["in_scope"] for i in r["items"] if i["quote_verified"]]
        levels[prov] = propose_level(scored)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "ada_attribution_findings.json").write_text(
        json.dumps({"rubric": RUBRIC_VERSION, "levels": levels, "missing": missing, "documents": results},
                   indent=2, ensure_ascii=False), encoding="utf-8")
    md = render_md(results, missing, levels)
    (OUT_DIR / "ada_attribution_findings.md").write_text(md, encoding="utf-8")
    sheet, manifest, lsheet = write_hand_sheet(results), write_manifest(results), write_level_sheet(levels)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(md)
    bad = [i for r in results for i in r["items"] if not i["quote_verified"]]
    print(f"\nSaved to {OUT_DIR}: findings .md/.json, {sheet.name}, {lsheet.name}, {manifest.name}. "
          f"Unverified quotations: {len(bad)}")
    sys.exit(1 if bad else 0)


def kappa(a, b, weighted=False, labels=None):
    labels = labels or sorted(set(a) | set(b))
    idx = {l: i for i, l in enumerate(labels)}
    k, n = len(labels), len(a)
    if n == 0 or k < 2:
        return float("nan")
    obs = [[0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[idx[x]][idx[y]] += 1
    ra = [sum(r) for r in obs]
    cb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    w = (lambda i, j: ((i - j) / (k - 1)) ** 2) if weighted else (lambda i, j: 0.0 if i == j else 1.0)
    po = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k)) / n
    pe = sum(w(i, j) * ra[i] * cb[j] for i in range(k) for j in range(k)) / (n * n)
    return 1.0 if pe == 0 else 1 - po / pe


def cmd_agree(args):
    import random
    rows = list(csv.DictReader(open(args.csv, encoding="utf-8")))
    pairs = {
        "category (rater1 vs rater2)": ("rater1_category", "rater2_category"),
        "category (auto vs final)": ("auto_category", "final_category"),
        "relevant yes/no (rater1 vs rater2)": ("rater1_relevant(yes/no)", "rater2_relevant(yes/no)"),
    }
    for name, (c1, c2) in pairs.items():
        rr = [(r[c1].strip(), r[c2].strip()) for r in rows if r.get(c1, "").strip() and r.get(c2, "").strip()]
        if not rr:
            print(f"{name}: no filled rows")
            continue
        a, b = zip(*rr)
        k = kappa(a, b)
        boots = []
        rng = random.Random(684)
        for _ in range(2000):
            s = [rr[rng.randrange(len(rr))] for _ in rr]
            x, y = zip(*s)
            boots.append(kappa(x, y))
        boots = sorted(v for v in boots if v == v)
        lo, hi = boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]
        agree = sum(x == y for x, y in rr) / len(rr)
        print(f"{name}: n={len(rr)}  raw agreement={agree:.2f}  Cohen's kappa={k:.2f}  95% bootstrap CI [{lo:.2f}, {hi:.2f}]")
    if args.levels:
        # Only two providers, so a kappa on the final 1-5 levels (n=2) means little. Report exact agreement on the
        # levels and agreement on the level-4 element checks (4 elements x providers), which is where raters differ.
        rows = list(csv.DictReader(open(args.levels, encoding="utf-8")))
        for r in rows:
            print(f"{r['provider']}: rater1={r['rater1_level']} rater2={r['rater2_level']} "
                  f"({'agree' if r['rater1_level'].strip() == r['rater2_level'].strip() else 'DISAGREE: resolve and record why'})")
        pairs = [(r[f"rater1: {e} (y/n)"].strip().lower(), r[f"rater2: {e} (y/n)"].strip().lower())
                 for r in rows for e in ELEMENTS if r[f"rater1: {e} (y/n)"].strip() and r[f"rater2: {e} (y/n)"].strip()]
        if pairs:
            a, b = zip(*pairs)
            print(f"level-4 element checks: n={len(pairs)}  raw agreement={sum(x == y for x, y in pairs) / len(pairs):.2f}  "
                  f"Cohen's kappa={kappa(a, b, labels=['n', 'y']):.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run").set_defaults(fn=cmd_run)
    sp = sub.add_parser("snapshot")
    sp.set_defaults(fn=cmd_snapshot)
    sp.add_argument("--refresh", action="store_true", help="re-download / re-hash even if a snapshot exists")
    sp.add_argument("--only", help="document key, e.g. g_api_terms")
    ag = sub.add_parser("agree")
    ag.set_defaults(fn=cmd_agree)
    ag.add_argument("csv", help="filled hand_scoring csv")
    ag.add_argument("--levels", help="optional filled level_scoring_template.csv")
    a = ap.parse_args()
    a.fn(a)