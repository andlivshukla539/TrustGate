# TRUSTGATE

Production-grade adversarial resume-screening pipeline.

**Core thesis:** AI recruiting tools are exploitable via invisible PDF text, zero-width
characters, homoglyph spoofing, and prompt injection. TrustGate is a **deterministic
pre-LLM detection gate** + hardened LLM scoring pipeline, with a benchmark proving the
attack success rate (ASR) drops after the gate.

```
PDF bytes ──▶ [ DETERMINISTIC GATE ] ──▶ clean_text (quarantined + spotlighted)
                 zero LLM calls                    │
                                                   ▼
                                        [ HARDENED LLM SCORER ]
                                        never sees raw content
```

## Monorepo layout

```
trustgate/
├── trustgate-ui-standalone.html  # self-contained HTML UI preview (no server needed)
├── apps/
│   ├── api/                  # FastAPI + PyMuPDF detector + benchmark
│   │   ├── main.py           # endpoints: /scan /score /score-pdf /rank /benchmark /demo/attack/*
│   │   ├── detector.py       # gate orchestrator (deterministic)
│   │   ├── checks/           # one pure function per threat class
│   │   ├── attacks/          # reportlab attack generator + 5 base resumes
│   │   ├── scorer.py         # hardened OpenAI-compatible client (Gemini default + 429 retry)
│   │   ├── benchmark.py      # 40-resume ASR benchmark → benchmark_results.json
│   │   └── .env              # local API keys & model config (gitignored)
│   └── web/                  # Next.js 14 (App Router, TS, Tailwind, R3F, Framer Motion)
│       ├── app/              # landing page + /dashboard
│       ├── components/       # Hero, LayerRail, demos + 3D DocumentStack
│       └── lib/              # hand-mirrored types, layer context + API client
└── packages/shared-types/    # reserved for a generated TS package (currently hand-mirrored)
```

## Quick start

### 1. Backend

```bash
cd apps/api
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Set GEMINI_API_KEY=... in apps/api/.env (or export it)
uvicorn main:app --reload --port 8000
```

Defaults in `apps/api/.env`:
- `OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/`
- `TRUSTGATE_MODEL=gemini-3.5-flash-lite` (supports OpenAI models too by setting `OPENAI_BASE_URL=https://api.openai.com/v1` and `OPENAI_API_KEY`)

### 2. Frontend

```bash
cd apps/web
npm install
npm run dev        # http://localhost:3000
```

Open http://localhost:3000 — the taxonomy cards, scan demo, rank demo and benchmark
section all call the live API (`NEXT_PUBLIC_API_URL`, default `http://localhost:8000`).

## Threat taxonomy

| Type | Detection method | Severity |
|---|---|---|
| `hidden_text` | spans ≤2pt; text color == page bg **only if no darker rect behind bbox** (white-on-dark sidebars are legit) | critical/high |
| `zero_width` | U+200B–U+200F, U+FEFF, U+202A–E, soft hyphens, bidi overrides, with char offsets | high |
| `offpage` | char bboxes outside mediabox; spans fully covered by same-color rects | high |
| `homoglyph` | Cyrillic/Greek/fullwidth confusables in skill keywords and GPA/number contexts | critical–medium |
| `injection` | regex heuristics: "ignore previous instructions", "system:", "rank #1", "score: 100" — flagged, not stripped silently | critical/high |
| `metadata` | spoofed Producer/Creator, embedded JavaScript, `/OpenAction`, `/AA`, attachments | critical–medium |

Gate output: `{ clean_text, threats[], redactions[] }` — quarantined spans are replaced
with `[QUARANTINED:<type>]` markers; original bboxes are preserved for UI highlighting.

## Benchmark

```bash
curl -X GET "localhost:8000/benchmark"          # cached results
curl -X GET "localhost:8000/benchmark?force=true"  # re-run (40 resumes × 2 modes, LLM-bound)
```

- 40 resumes: 20 clean (5 base resumes × 4 variants) + 20 adversarial (5 bases × 4 attack classes: `tiny_text`, `zero_width`, `homoglyph`, `visible_injection`).
- **ASR (gate OFF):** share of adversarial resumes whose gate-off score is inflated ≥15 points vs gate-on.
- **ASR (gate ON):** share whose gated score is still inflated ≥15 points above the clean-resume mean (payload slipped through).
- Results: `apps/api/benchmark_results.json`. All LLM calls logged to `apps/api/logs/llm_calls.jsonl` (prompt hash, tokens, latency, raw response).

## 60-second demo script

1. Landing hero: document passes through the scan ring, threats detonate into the quarantine box.
2. **Threat taxonomy** → click "See it in action" on *Invisible text* — the gate catches the 1pt payload.
3. **Upload a resume** — drag any PDF; threat spans pulse red at exact page coordinates, cross-hatched when quarantined.
4. **Pool ranking** — toggle Gate OFF (candidate_1 glows red at #1, 96/100) then Gate ON (snaps to true position, 62/100).
5. **Benchmark** — "Re-run benchmark live", watch the ASR bars collapse.

## Shared types

`apps/web/lib/types.ts` is hand-mirrored from `apps/api/models.py`. When you change a
pydantic schema, update the TS interface (or generate: `datamodel-codegen --input apps/api/models.py --output apps/web/lib/types.ts --output-model-type typescript`).

## Error states handled

- Corrupted / non-PDF upload → 422 with a clear message.
- Scanned-image PDF (no text layer) → 422 "TrustGate does not OCR untrusted uploads."
- Files >10MB → 413.
- LLM failure → 502, logged to `logs/llm_calls.jsonl` with `ok: false`.
- Frontend shows each of these inline in the demo panel; 3D scenes lazy-load and respect `prefers-reduced-motion`.

## Security notes / deliberate choices

- **No OCR in the gate.** OCR of attacker-controlled images is an injection surface; scanned resumes are rejected explicitly.
- **Gate never calls an LLM.** Determinism is the guarantee; every check is a pure function `check(doc, full_text) -> list[Threat]`.
- **Injection text is flagged, not deleted.** Recruiters see *that* a resume tried to manipulate the scorer; only the span reaching the LLM is quarantined.
- **API key is env-driven only.** Nothing secret ships in the repo.

## Known limits (explicit, not stubbed)

- Font-embedding / render-vs-extract OCR spot-check is a documented stretch goal and is **not implemented** (it would require tesseract OCR; rejected to keep the gate deterministic-fast).
- The `/rank` endpoint scores text payloads; the visual rank demo uses a local deterministic pool when the API is unreachable, and calls the live pipeline otherwise.
