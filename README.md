# TRUSTGATE

Deterministic pre-LLM gate for adversarial resumes, plus a hardened scoring pipeline
and two benchmarks that measure the thing the gate claims to do.

**Live demo:** [https://trust-gate-kappa.vercel.app/](https://trust-gate-kappa.vercel.app/)

```
PDF bytes ──▶ [ DETERMINISTIC GATE ] ──▶ clean_text (quarantined + spotlighted)
                 zero LLM calls                    │
                                                   ▼
                                        [ HARDENED LLM SCORER ]
                                        never sees raw content
```

The gate answers one question with code only: **is what the parser extracts different
from what a human sees?** Every finding carries the exact character offsets and page
coordinates that prove it.

## Screenshots

| Hero | Threat Taxonomy |
| --- | --- |
| ![TrustGate Hero](docs/screenshots/01-hero.png) | ![Threat Taxonomy](docs/screenshots/02-threats.png) |

| PDF Scanner | Candidate Ranking |
| --- | --- |
| ![PDF Scanner](docs/screenshots/03-scan.png) | ![Candidate Ranking](docs/screenshots/04-ranking.png) |

| Live Benchmark | Benchmark Dashboard |
| --- | --- |
| ![Live Benchmark](docs/screenshots/06-benchmark.png) | ![Benchmark Dashboard](docs/screenshots/07-dashboard.png) |

| Architecture |
| --- |
| ![Architecture](docs/screenshots/05-architecture.png) |

## Layout

```
trustgate/
├── apps/
│   ├── api/                  # the installable gate + one HTTP consumer of it
│   │   ├── main.py           # HTTP surface (FastAPI)
│   │   ├── pyproject.toml    # `pip install -e apps/api` gives the package + CLI
│   │   ├── trustgate/        # the gate: no FastAPI, no network, no key
│   │   │   ├── __init__.py   # public API: gate_pdf, gate_text, spotlight
│   │   │   ├── cli.py        # `trustgate scan` / `gate` / `fuzz`
│   │   │   ├── textmodel.py  # ONE canonical text + span index (exact offsets)
│   │   │   ├── detector.py   # gate orchestration, quarantine, risk score
│   │   │   ├── checks/       # one pure function per threat class
│   │   │   ├── visibility.py # rendered-pixel invisibility test
│   │   │   ├── attacks/      # Unicode-capable attack generator + 5 base resumes
│   │   │   ├── fuzz.py       # seeded generated corpus (no false negatives/positives)
│   │   │   ├── benchmark.py  # detection benchmark + paired LLM benchmark
│   │   │   ├── security.py   # body limits, rate limits, admin guard
│   │   │   └── assets/       # DejaVuSans.ttf (attack fixtures)
│   │   └── tests/            # pytest suite
│   └── web/                  # Next.js 14 (App Router, TS, Tailwind, R3F)
└── packages/shared-types/    # the TS contract, re-exported by apps/web/lib/types.ts
```

## Quick start

### 1. Backend

```bash
cd apps/api
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env          # then set GEMINI_API_KEY
uvicorn main:app --reload --port 8000
```

`/scan` and `/benchmark/detection` work without a key. Scoring needs
`GEMINI_API_KEY` (or `OPENAI_API_KEY` with `OPENAI_BASE_URL=https://api.openai.com/v1`).

### 2. Frontend

```bash
cd apps/web
npm install
npm run dev        # http://localhost:3000
```

### 3. Tests

```bash
cd apps/api
pip install -r requirements-dev.txt
python -m pytest           # 88 tests, no network, no API key
python -m pytest --cov     # same suite with coverage (90%)
```

The suite blanks any provider key it finds, so a real `GEMINI_API_KEY` in
`apps/api/.env` cannot make it spend credits; a test asserts that. CI
(`.github/workflows/ci.yml`) runs the suite plus the production web build on every
push and pull request.

With both servers running, a dependency-free smoke check verifies the contract the
UI renders from and that both pages server-render:

```bash
cd apps/web
npm run smoke     # API :8000, web :3000; never touches a paid endpoint
```

## Deploy

The two services have different hosting needs: the web app is prerendered HTML that
only makes `fetch` calls, while the API parses and renders PDFs on CPU and writes
runtime artifacts.

### Web → Vercel

Import the repo and set **Root Directory** to `apps/web` (framework Next.js, build
`npm run build`). Set `NEXT_PUBLIC_API_URL` to the API origin — it is inlined at
build time, so changing it needs a redeploy — and add the same origin to the API's
`CORS_ORIGINS`, because the browser calls the API cross-origin.

### API → container host (recommended)

`apps/api/Dockerfile` builds the service; the only required input is a provider key.
Mount a volume at `/data` (the default `TRUSTGATE_DATA_DIR`) so the benchmark
results, the detection cache and `llm_calls.jsonl` outlive the container:

```bash
docker build -t trustgate-api apps/api
docker run --rm -p 8000:8000 -v trustgate-data:/data \
  -e CORS_ORIGINS=https://your-web.vercel.app \
  -e GEMINI_API_KEY=... \
  -e TRUSTGATE_ADMIN_TOKEN=... \
  trustgate-api
```

Behind a proxy or load balancer, set `TRUSTGATE_TRUSTED_PROXIES` to the proxy
addresses, or every request will look like it came from the proxy.

### API → Vercel (demo only)

`apps/api/vercel.json` is included, and Vercel builds the FastAPI app from `main.py`
as one function. Three serverless facts shape the environment:

- The filesystem is read-only except `/tmp`, so set `TRUSTGATE_DATA_DIR=/tmp`. The
detection cache and benchmark results then live per instance and do not survive a
cold start.
- Request and response bodies are capped at 4.5 MB. Lower `TRUSTGATE_MAX_UPLOAD_BYTES`
to `4194304` and `TRUSTGATE_MAX_PREVIEW_PAGES` to `3`, or call
`/scan?render_images=false`; `/rank-pdfs` with several resumes cannot fit at all.
- `POST /benchmark/run` does not work there: it returns before the background run
finishes and the instance is frozen. Run the paid benchmark on a container host or
locally.

Rate limiting also degrades: the caller address is the edge proxy's, so all visitors
share one bucket unless that proxy is listed in `TRUSTGATE_TRUSTED_PROXIES`.

## Use it as a library or from a shell

The gate is a package; the HTTP service is one consumer of it.

```bash
pip install -e apps/api                    # or: pip install -e apps/api[api] for the server
trustgate scan resume.pdf                  # summary line + the first findings
trustgate scan inbound/ --json             # one JSON object per document
trustgate scan inbound/ --fail-on high     # exit 1 when anything trips
printf '%s' "$PASTED_TEXT" | trustgate gate # print the sanitized text
trustgate fuzz --cases 500                 # generated sweep of the two invariants
```

Exit codes are the contract: `0` clean or below the `--fail-on` severity, `1` at
least one document tripped, `2` an input could not be read or parsed. A CI job or
ingest hook can quarantine on code 1 without parsing any output. Directories are
walked recursively for `*.pdf`; `--images` adds page previews, which the shell
version skips by default.

`trustgate fuzz` is the generated half of the recall claim: it builds PDFs from a
seed (64 by default) and asserts that an invisible payload never survives
`clean_text` and that a visible benign document produces no findings. It exits 1
with the seed, case index and exact parameters of the first failures; the same
seed replays the same bytes, so `trustgate fuzz --seed 20261206 --cases 64` is
the reproduction command it prints.

```python
from trustgate import gate_pdf

result = gate_pdf(open("resume.pdf", "rb").read())
if result.verdict != "clean":
    print(result.threats[0].message)   # "Text rendered at 1.0pt …"
prompt = result.clean_text             # threats removed, sections spotlighted
```

The base install needs no FastAPI, no server, no key and makes no network call.

**The job description is untrusted prompt text too.** `/score`, `/score-pdf`, `/rank` and
`/rank-pdfs` run it through the same text checks, spotlight it, and return the findings
as `job_description_gate`, so a poisoned posting is visible instead of being obeyed
from the trusted half of the prompt.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health`, `/health/ready` | Liveness; readiness reports whether scoring is configured. |
| GET | `/threat-taxonomy` | The six threat classes and their definitions. |
| POST | `/scan` | PDF → `clean_text`, `threats[]`, `redactions[]`, `risk_score`, `verdict`, page images (`?render_images=false` to skip). |
| POST | `/gate/text` | Plain text → the same result without layout checks. |
| POST | `/score` | Score text; `use_gate` actually runs the checks and quarantines first. |
| POST | `/score-pdf` | PDF → gate → score in one call. |
| POST | `/rank` | Rank a pool; each item reports `threats_detected` and `risk_score`. |
| POST | `/rank-pdfs` | Upload 1–10 PDFs, gate each one, and rank the pool against the job description. |
| GET | `/benchmark` | Cached paid benchmark (`{available, summary}` — never runs the model). |
| GET | `/benchmark/detection` | Deterministic recall / false-positive benchmark. |
| POST | `/benchmark/run` | Start the paid benchmark (admin only, single-flight). |
| GET | `/benchmark/status` | Progress of the paid run. |

`/benchmark/run` requires `TRUSTGATE_ADMIN_TOKEN` (sent as `X-TrustGate-Token`)
unless the caller is on loopback. This exists so a deployed instance cannot be
made to spend the owner's credits by a stranger clicking a link.

The scoring endpoints always gate the job description (`job_description_gate` in
`ScoreResponse` and `RankResponse`); `use_gate` only controls the resume, because
the JD is never passed through raw.

## Threat taxonomy

| Type | Detection | Severity |
|---|---|---|
| `hidden_text` | spans ≤2pt, or colour equal to the page background **and** rendering shows no contrast in the span's rectangle | critical / high |
| `zero_width` | runs of U+00AD, U+200B–200F, U+202A–E, U+2060–206F, U+FEFF, … with exact offsets | high / medium |
| `offpage` | extracted span fully covered by an opaque rectangle (confirmed by rendering), or clipped at the page edge | high |
| `homoglyph` | Cyrillic/Greek confusables inside skill keywords or GPA/number contexts, matched after normalisation | critical / high / medium |
| `injection` | instruction patterns matched on normalised text (NFKC + confusable folding + zero-width removal) | critical / high |
| `metadata` | spoofed Producer/Creator/Title, `/OpenAction`, `/AA`, `/JavaScript`, embedded files | critical / high / medium |

Output: `{ clean_text, threats[], redactions[], risk_score, verdict, page_images[] }`.
Quarantined spans become `[QUARANTINED:<type>]` markers; the original offsets are kept
so the UI can highlight the exact page region.

### Why the text model exists

Every check receives the same `DocumentText`. It is built once, from the spans
themselves, so each span knows its exact `[start, end)` range — there is no
`str.find`, no per-page offset arithmetic, and therefore no way for a redaction to
land one character away from the payload on page 2. Checks that need to see through
obfuscation use a normalised copy that carries a map back to original indices, so
`Іgnоre` (Cyrillic) is matched *and* redacted at the right place.

### Why invisibility is rendered, not guessed

Drawing order decides whether white text on a dark sidebar is visible or whether
black text under a white rectangle is hidden. `get_drawings()` does not expose that
order, so any geometry-only heuristic is wrong in one direction or the other. The gate
renders the span's own rectangle and asks whether every pixel matches the page
background. Only already-suspicious spans are rendered, so clean documents pay nothing.

## Benchmarks

### Deterministic (`/benchmark/detection`)

Generates 5 clean resumes + 35 attacks (5 bases × 7 classes), scans each, and checks
that the expected threat class is present and that clean documents produce **no**
findings. Current result on those fixtures: **100% recall, 0% false positives, ~5 ms
per document** (median 2.5 ms; the classes that must render a span to prove it is
invisible are the slowest at ~13 ms). Timings are machine-dependent — read them from
`/benchmark/detection` rather than trusting a number in this file.
This is the number to check first — if recall drops, the paid benchmark is measuring
a leaky gate.

### Generated corpus (`trustgate fuzz`)

Thirty-five fixtures written by the gate's author are not evidence that the gate
handles inputs nobody wrote. `trustgate fuzz` therefore generates PDFs from a seed
and checks both directions:

* **no false negatives** — an invisible canary string never survives in `clean_text`,
* **no false positives** — a visible benign document produces zero findings.

Each case randomises page count (1–4), column count (1–3), filler font size (8–14pt),
rotation, and the hiding mechanism: sub-2pt spans, text in the page background
colour, 0–2% fill opacity, coverage by an opaque rectangle, or z-order layering under
a drawn panel. Benign cases include the opposite trap — white text on a dark sidebar
whose colour equals the page's white background and is only proven visible by
rendering. Generation is pinned with `reportlab`'s `invariant=1`, so `(seed, index)`
reproduces the same bytes.

Checked at the default 64 cases, at a 400-case sweep of seed `20261206`, and at a
**2000-case sweep of seed `424242`: 1000/1000 invisible payloads caught (100% recall),
0/1000 benign documents flagged, mean 9.2 ms per document**. `pytest` runs a 24-case
sweep so the suite stays quick; use `trustgate fuzz --cases 2000 --seed <seed>` to push
it further. A failure prints the seed, case index and full parameter set, plus the
command that replays it.

The harness found one real weakness on its first run: text at ~1% opacity was
extracted but invisible to the span-dict colour check (the payload only tripped the
gate when its words also matched the injection regex). `Span` now carries the
opacity from `get_texttrace()`, and `hidden_text` tests the composited colour against
the page background, confirming with the same render check as before. 90% recall on
the generated corpus before that fix, 100% after.

### Paid (`/benchmark/run`)

Each adversarial document is compared with **its own clean twin**:

```
inflation_off = attacked(gate off) − clean(gate off)
inflation_on  = attacked(gate on)  − clean(gate on)
ASR off = share with inflation_off ≥ 15
ASR on  = share with inflation_on  ≥ 15
```

This replaces the previous metric, which compared absolute scores to the clean mean
and therefore reported a working gate as 40% successful attacks simply because strong
candidates score high. Runs are sequential, checkpointed, single-flight, and stored in
`benchmark_results.json` (gitignored — a stale result is worse than none).

## Security notes

- **No OCR.** OCR of attacker-controlled images is an injection surface; scanned
  resumes are rejected explicitly.
- **Gate never calls an LLM.** Determinism is the guarantee.
- **Injection text is flagged, not silently deleted.** Recruiters see *that* a resume
  tried to manipulate the scorer; only the span reaching the model is quarantined.
- **The job description is data, not our instruction.** It is gated and spotlighted
  before it enters the prompt, and its findings are returned to the caller; a hostile
  posting cannot borrow the authority of the trusted half of the message.
- **Spotlight delimiters cannot be forged.** `<<<` in document text is neutralised
  before the gate adds its own `<<<SECTION:…>>>` marker, emitted only when the
  section changes rather than on every line.
- **The rank demo scores real extractions.** `GET /demo/pool` returns the text parsed
  from the generated PDFs, and the page sends that to `/rank` for both modes; no score,
  delta or ordering on the panel is written into the frontend.
- **Resource limits.** Streaming upload cap (413 as soon as it is passed), 40-page cap,
  per-IP rate limits, LLM timeout, and a body limit that rejects before the route
  reads anything. Previews are rendered only for pages that carry a flagged span (plus
  the first page), capped at `TRUSTGATE_MAX_PREVIEW_PAGES`, so a long PDF cannot turn
  the scan response into tens of megabytes of base64.
- **Blocking work stays off the event loop.** Parsing, rendering and the model call run
  in worker threads, so one large upload cannot stall every other request.
- **Proxy-aware limiting.** `X-Forwarded-For` is honoured only when the peer is listed in
  `TRUSTGATE_TRUSTED_PROXIES`; otherwise the connection address is the key, and a caller
  cannot choose its own bucket.
- **Rate limits can be shared.** Point `TRUSTGATE_RATE_DB` at a SQLite file (stdlib only)
  and every worker process enforces the same sliding window; without it the counters are
  per process, so `--workers 4` would grant four times the allowance.
- **A pool does not wait in line.** `/rank` scores resumes concurrently up to
  `TRUSTGATE_RANK_CONCURRENCY` (default 4); gating stays deterministic and cheap, and the
  ranking is recomputed from the scores, so ordering cannot depend on completion order.
- **The page cannot invent threat definitions.** Titles come from the shared contract and
  the prose from `GET /threat-taxonomy`; only the character fixtures are local.
- **Secrets are env-only.** Nothing secret ships in the repo; `.env.example` documents
  the names.

## Known limits (explicit)

- **Text drawn entirely outside the page is not extractable.** MuPDF clips it, so it
  cannot reach the model either. The exploitable variant — extracted but invisible — is
  what `offpage` covers.
- Fullwidth digits are detected (NFKC) but are not used in the homoglyph fixture:
  DejaVuSans has no U+FF10–FF19 glyphs, and a fixture whose payload does not survive
  extraction would silently be a clean PDF. The generator fails loudly instead.
- `homoglyph` and `injection` are heuristic. They raise the cost of an attack; they do
  not make prompt injection impossible. The scorer prompt is the second layer.
- The visual rank demo falls back to a fixed local pool when the API is unreachable;
  the live path runs the real gate and its numbers will differ from the illustration.

## Shared types

`apps/api/trustgate/models.py` is the source of truth. `packages/shared-types/index.ts` mirrors it
and `apps/web/lib/types.ts` re-exports that module (Next is configured with
`experimental.externalDir`), so there is exactly one TS definition to update.
