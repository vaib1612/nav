# NAVWatch — Implementation Plan

> **Source specifications:** [problemStatement.md](file:///Users/vaibhav/Desktop/nav123/docs/problemStatement.md) and [architecture.md](file:///Users/vaibhav/Desktop/nav123/docs/architecture.md)  
> **Cost & Tooling Mandate:** Every phase uses **free models, free tools, and free-tier hosting** (no paid AI APIs, no paid databases, and **zero SQL storage**).

---

## Free Tools, Models & Platform Limits Reference

| Component | Free Tool / Model | Key Limits & Constraints |
| :--- | :--- | :--- |
| **NAV Data Feed** | **MFapi.in** (free, no API key) | `15s` request timeout; max `3` retries (`5s`, `15s`, `45s` backoff) |
| **Vector Store** | **ChromaDB** (`data/chroma/`) | Only allowed DB; no SQLite, MySQL, PostgreSQL, SQLAlchemy, or `.db` files |
| **Embeddings** | **`all-MiniLM-L6-v2`** (local ONNX, ~90 MB) | Runs offline/in-process; fits within Render's `512 MB` RAM limit |
| **LLM Generation** | **Groq Free Tier** (e.g., `openai/gpt-oss-20b`) + Deterministic Templates | Org-level free quotas (~`30 RPM`, `1,000 RPD`, `8,000 TPM`, `200,000 TPD`); never generates/alters numbers (**G1**); deterministic fallback on `429`/offline |
| **Backend Runtime** | **Python 3.14** + **FastAPI** on **Render Free Tier** | `512 MB` RAM, `0.1 CPU`, `750 hrs/month`, `15 min` idle spin-down (`30–50+s` cold start), ephemeral disk; app rate limit `20` req/min/user |
| **Frontend Runtime** | **Next.js** on **Vercel Free Tier** | Presentation only (zero client-side math); shows `"Waking the data server"` banner on Render cold starts |
| **Automation & CI** | **GitHub Actions** (free tier) | Nightly (`23:30 IST`) + catch-up (`09:00 IST`) workflows; cron can start up to ~1 hr late; offline CI test suite |

---

## Phase 0: Setup

### Goal
Initialize the repository structure, Python `3.14` backend environment, Next.js frontend scaffold, configuration for the 5 fixed HDFC schemes, and free-tier project tooling with zero SQL dependencies.

### Tasks
1. Set up the repository layout (`backend/`, `frontend/`, `data/chroma/`, `docs/`, `.github/workflows/`).
2. Create `requirements.txt` with minimum versions for FastAPI, ChromaDB, ONNX Runtime / `all-MiniLM-L6-v2` embedder, `httpx`/`requests`, `groq` (optional free-tier client), and `pytest` (no SQL ORMs or database drivers).
3. Create the single fund configuration file defining the 5 fixed HDFC schemes (`151750`, `118955`, `118989`, `119016`, `130503`), their official names, accepted aliases, fixed comparison order, and identification-only Groww links.
4. Configure environment variable templates (`.env.example`) for optional `GROQ_API_KEY`, rate-limit defaults (`20` req/min/user), and local `data/chroma/` path.
5. Scaffold the Next.js app in `frontend/` and verify local dev startup.

### Exit Criteria
- `pip install -r requirements.txt` succeeds cleanly in Python `3.14` and total model/dependency footprint fits within `512 MB` RAM.
- Single configuration file contains all 5 schemes and aliases; zero SQL packages or `.db` files exist in the repository.
- FastAPI health check and Next.js starter page boot locally without paid credentials.

---

## Phase 1: Load and Clean the Data

### Goal
Build an idempotent ingestion module that fetches official AMFI NAV history from **MFapi.in**, enforces the 30-day ledger plus 1 pre-window anchor record, and cleans invalid records while keeping NAVs as exact strings.

### Tasks
1. Implement the MFapi.in HTTP client with a `15s` timeout and up to `3` retries using `5s`, `15s`, and `45s` backoff delays.
2. Implement initial load logic to fetch the trailing 30 calendar days of NAVs (~21–22 business days) plus the single **anchor** NAV immediately preceding the 30-day window for each of the 5 schemes.
3. Implement incremental/catch-up logic: inspect the latest stored NAV date per fund and ingest only dates strictly newer, handling missed runs or late AMFI publications without failing remaining funds if one fund errors.
4. Implement strict cleaning and validation:
   - Parse and normalize dates; drop and log malformed dates.
   - Validate numeric NAV strings (`Decimal`-parseable and `> 0`); drop and log non-numeric, zero, or negative rows.
   - Deduplicate by `(fund, date)` so no date is ever saved twice.
5. Store cleaned NAV values as **exact text** (never `float`).

### Exit Criteria
- First run loads ~21–22 valid daily NAV records (plus anchor) per fund for all 5 schemes.
- Re-running ingestion immediately adds `0` duplicate records.
- Simulated bad rows (bad date, `0`, negative, non-numeric, duplicate) are dropped and logged; simulated single-fund network failure does not block the other 4 funds.

---

## Phase 2: Chunking

### Goal
Apply a **Hybrid (Dual-Strategy) Chunking Approach** that prepares both structured daily NAV ledger records (1 atomic chunk per record) and local plain-English knowledge base notes (heading/section-based chunks) into `data/processed/chunks.json` with exact metadata for deterministic filtering and semantic search.

### Tasks
1. **Atomic 1-Record-Per-Chunk for NAVs (`record_type="nav"`):**
   - Convert each cleaned daily NAV record into 1 self-contained chunk with deterministic ID `{scheme_code}_{date}` (e.g., `151750_2026-11-06`).
   - Attach exact metadata (`record_type="nav"`, `fund_key`, `display_name`, `scheme_code`, `date`, `nav_text`) so exact-filter retrieval never relies on vector similarity and nightly updates only upsert new dates.
2. **Heading/Section-Based Chunking for Knowledge Base (`record_type="kb"`):**
   - Author/curate local plain-English knowledge base notes (`data/kb/*.md`) covering mutual fund concepts (*NAV*, *drawdown*, *direct plan*, *volatility*) and fund investment profiles for all 5 tracked HDFC schemes.
   - Split notes by Markdown headings/sections (200–400 tokens target, self-contained definitions) with deterministic ID `{source_file}_{chunk_index}` and metadata (`record_type="kb"`, `source_file`, `topic`).
3. Persist all generated chunks to `data/processed/chunks.json`.

### Exit Criteria
- Every NAV entry is 1 atomic chunk with exact `fund_key`, `scheme_code`, `date`, and `nav_text` metadata.
- Every knowledge base note is chunked by section with non-empty text and accurate `source_file` and `topic` metadata.
- `data/processed/chunks.json` is generated cleanly and verified offline.

---

## Phase 3: Embeddings and Vector Database

### Goal
Configure **ChromaDB** at `data/chroma/` as the sole persistent store using **FastEmbed (`BAAI/bge-small-en-v1.5` ONNX)** running locally on CPU with zero PyTorch, zero SQL usage, and zero paid embedding APIs.

### Tasks
1. Initialize **FastEmbed (`BAAI/bge-small-en-v1.5` ONNX)** via a ChromaDB-compatible embedding function so embeddings run locally on CPU without PyTorch or API keys.
2. Initialize persistent ChromaDB at `data/chroma/` (`navwatch` collection) storing both NAV ledger records and knowledge base chunks with their metadata.
3. Implement idempotent upsert logic using deterministic chunk IDs (`{scheme_code}_{date}` for NAVs and `{source_file}_{chunk_index}` for KB chunks).
4. Verify memory usage stays within Render's `512 MB` RAM limit and confirm no application SQL tables/ORMs exist.

### Exit Criteria
- `data/chroma/` persists on disk and survives process restarts.
- Running ingestion/embedding twice yields identical record counts in ChromaDB.
- All chunks from `data/processed/chunks.json` are embedded with `BAAI/bge-small-en-v1.5` and stored with metadata in `data/chroma/`.

---

## Phase 4: Retrieval

### Goal
Implement a **Dual-Path Retrieval Strategy** over the `navwatch` ChromaDB collection (`data/chroma/`) that uses **exact metadata filtering** for factual NAV queries and **filtered vector similarity search** (with explicit no-match handling) for knowledge-base explanations—with zero LLM integration.

### Tasks
1. **Fund & Period Resolution:**
   - Resolve `fund_key` using case-insensitive, whole-word regex matching against configured aliases (`"debt"` does not match `"debtor"`; `"HDFC"` alone defaults to the screen-selected fund).
   - Anchor date windows to the **latest stored NAV date** per fund (up to `30` days, plus `1` preceding anchor record when daily changes are needed).
2. **Path A — Exact Metadata Filter Retrieval (`record_type="nav"`):**
   - Query ChromaDB via `collection.get(where={"$and": [{"record_type": "nav"}, {"fund_key": fund_key}]})` (never vector similarity).
   - Sort by ISO `date` and slice the requested window; return an explicit no-match/off-topic result if the fund is unrecognized or no records exist.
3. **Path B — Filtered Vector Similarity Retrieval (`record_type="kb"`):**
   - Query ChromaDB via `collection.query(where={"record_type": "kb"}, n_results=5, include=["documents", "metadatas", "distances"])` using local `FastEmbed` (`BAAI/bge-small-en-v1.5`).
   - Apply a distance threshold; if no results pass, return `"I don't have an explanation for that yet."` rather than guessing.

### Exit Criteria
- Zero numeric lookups ever call vector similarity search; 100% of NAV numbers come from exact `(fund_key, date)` metadata filters.
- Whole-word matching passes edge cases (`"debt"` vs `"debtor"`, `"HDFC"` alone -> selected fund).
- Low-similarity or empty explanation queries cleanly trigger the `"I don't have an explanation for that yet."` no-match path.

---

## Phase 5: Generation with Groq (Free Tier + Deterministic Templates)

### Goal
Generate user-facing responses using deterministic `Python Decimal` calculations and fixed templates for all numeric replies, paired with **Groq's free tier** (`openai/gpt-oss-20b`, `temperature=0.2`, `max_tokens=500`, zero local model RAM) strictly for optional explanation phrasing—never allowing any LLM to compute or alter a number (**G1**).

### Tasks
1. Implement the deterministic `Python Decimal` calculation engine (never `float`) for `%` change, `₹` change, threshold alert filtering, `100`-base normalization, and 30-day risk statistics.
2. Implement exact formatting utilities:
   - NAVs & `₹` changes to `4` decimal places with Indian digit grouping (`₹ 2,438.9620`)
   - Percentages to `2` decimal places with explicit sign and true minus `−` (`+1.43%`, `−0.18%`)
   - Dates formatted as `DD Mon YYYY` (`04 Dec 2026`)
3. Implement fixed answer templates including the answer sentence, explicit `Date range: ...`, `"Show calculation"` record & formula breakdown, and mandatory disclaimer.
4. Integrate **Groq Free Tier** (`openai/gpt-oss-20b`, `temperature=0.2`, `max_tokens=500`, remote API so `0 MB` local model RAM on Render) with a strict context-only `SYSTEM_PROMPT` for knowledge-base explanations:
   - Respect Groq org-level free-tier quotas (~`30 RPM`, `1,000 RPD`, `8,000 TPM`, `200,000 TPD`).
   - Handle `429 Too Many Requests`, timeouts, or missing/offline `GROQ_API_KEY` by automatically falling back to returning the exact retrieved knowledge-base text + source file.
   - Enforce **G1**: Groq never receives raw computation responsibility and never generates or modifies numeric outputs.

### Exit Criteria
- Every calculated number matches hand calculation using `Decimal` to 4 decimal places (`₹`) and 2 decimal places (`%`).
- Every numeric answer includes the exact template, date range, `"Show calculation"` breakdown, and disclaimer.
- With `GROQ_API_KEY` disabled or rate-limited (`429`), the backend seamlessly falls back to deterministic template and knowledge-base responses without error.

---

## Phase 6: Guardrails

### Goal
Enforce all 7 guardrails (**G1–G7**), input bounds, rate limits, and exact word-for-word fixed reply templates using **plain Python code rules** (zero extra libraries, zero paid services) before retrieval and after LLM generation.

### Tasks
1. **Plain-Python Rate Limiter:** Implement an in-memory sliding-window rate limiter (`collections.deque`, `20` questions per minute per user) with zero external dependencies.
2. **Pre-Retrieval Deterministic Rules (run before any vector search or Groq call):**
   - Empty question -> `"Please type a question about one of the tracked funds."`
   - Question > `300` characters -> clean validation refusal
   - Prediction/forecast keywords -> exact prediction refusal (**G3**)
   - Buy/sell/hold/ranking advice keywords -> exact advice refusal (**G6**)
   - Period > `30` days -> exact 30-day limit reply
   - Alert threshold outside `0.1%`–`10%` -> exact threshold range reply
   - Off-topic fund/query -> exact 5-fund scope refusal (**G5**)
3. **Post-Retrieval & Post-LLM Rules:**
   - Low-similarity KB miss -> `"I don't have an explanation for that yet."`
   - Enforce `SYSTEM_PROMPT` grounding and verify `"Past performance doesn't guarantee future returns."` is appended to every response and refusal (**G4**).
   - Verify no chart data or date range ever extends past the latest stored NAV date (**G3**).

### Exit Criteria
- All 7 fixed refusal/error replies match [problemStatement.md](file:///Users/vaibhav/Desktop/nav123/docs/problemStatement.md) Section 8 word-for-word.
- Guardrails `G1–G7` are enforced deterministically even if Groq is unavailable.
- Requests exceeding `20` per minute return `429` cleanly.

---

## Phase 7: UI

### Goal
Connect the Google Stitch UI (`ui/index.html`) to the **FastAPI** Python server (running on Render free tier) so users can ask questions, click example queries, and view live answers, `"Show calculation"` details, and the 5 tracked fund cards—without changing the Stitch design or performing any client-side math.

### Tasks
1. Expose FastAPI endpoints in `backend/main.py`:
   - `GET /`: serves `ui/index.html` directly from the Python server.
   - `GET /api/funds`: returns the 5 tracked funds in fixed order with latest NAV, 1-day `%` change, latest date (`DD Mon YYYY`), and Groww identification URL.
   - `POST /api/ask`: runs rate limiting (`20`/min), pre-retrieval guardrails, dual-path ChromaDB retrieval (`retrieve.py`), deterministic `Decimal` or Groq/fallback generation (`generate.py`), and post-LLM guardrails (`guardrails.py`).
2. Wire `ui/index.html` (preserving the exact Google Stitch design) with minimal vanilla JS to:
   - Load `/api/funds` into the 5 fund cards on page load.
   - Submit the search/Q&A form (and example question clicks) to `POST /api/ask` and render `answer`, `date_range`, `calculation` (`"Show calculation"`), `source_file`, and `disclaimer`.
   - Show `"Waking the data server"` banner while the Render free-tier server wakes from spin-down.

### Exit Criteria
- `GET /` serves `ui/index.html` cleanly from FastAPI.
- Asking a numeric question, an explanation question, or a guardrail-blocked question returns the exact backend response and renders it in the UI without client-side math.
- All 5 fund cards populate from `/api/funds` in fixed order with the mandatory disclaimer visible.

---

## Phase 8: Testing

### Goal
Deliver a fully automated, **100% offline** test suite that validates ingestion, cleaning, chunking, ChromaDB retrieval, `Decimal` math, Groq fallback, guardrails, and API endpoints without internet access or live AI calls.

### Tasks
1. Write unit tests with mocked MFapi.in JSON fixtures covering initial 30-day + anchor load, idempotent re-runs, catch-up dates, and bad-record filtering.
2. Write unit tests for whole-word fund matching, period bounds (`<= 30` days), `Decimal` precision, Indian rupee grouping, real minus sign (`−`), and all 4-decimal / 2-decimal outputs vs. hand-calculated expectations.
3. Write guardrail tests verifying all 7 exact word-for-word refusal strings, disclaimer presence, and `20`/min rate limiting.
4. Write API integration tests with mocked/disabled Groq client verifying offline execution and clean fallback behavior.
5. Investigate and resolve/guard against the known open issue where ChromaDB in-process test runs fail to search a DB written moments earlier (`"Nothing found on disk"`)—e.g., via isolated client/collection lifecycle or persistent client refresh in tests.

### Exit Criteria
- `pytest` passes 100% offline with network disabled and no `GROQ_API_KEY` required.
- All hand-calculated fixture assertions, guardrail exact-string assertions, and deduplication assertions pass with zero skipped/relaxed checks.
- The GitHub Actions CI test workflow runs green on push/PR.

---

## Phase 9: Deploy on Render (and Vercel + GitHub Actions)

### Goal
Deploy the entire stack on free tiers—FastAPI backend on **Render**, Next.js frontend on **Vercel**, and automated nightly/CI workflows on **GitHub Actions**—with live end-to-end verification and zero manual daily intervention.

### Tasks
1. Configure **GitHub Actions** workflows (free tier):
   - `tests.yml`: runs the offline `pytest` suite on pushes and pull requests.
   - `nightly-update.yml`: scheduled at `23:30 IST` and `09:00 IST` (UTC cron equivalents) to run incremental ingestion, update `data/chroma/`, and commit changes back to the repo (accommodating GitHub cron delays up to ~1 hour and Render's ephemeral disk).
2. Deploy **FastAPI backend on Render Free Tier** (`512 MB` RAM, `0.1 CPU`, `750 hrs/month`):
   - Configure start command, health endpoint (`/health`), and optional free `GROQ_API_KEY` environment variable.
   - Verify memory stays under `512 MB` during `all-MiniLM-L6-v2` ONNX load and ChromaDB queries.
   - Verify Render's `15`-minute spin-down recovery works smoothly with the frontend `"Waking the data server"` banner (and optionally trigger auto-redeploy when `data/chroma/` updates).
3. Deploy **Next.js frontend on Vercel Free Tier** pointing to the live Render API URL.
4. Update `README.md` with setup, initial load, scheduler, API endpoints, offline test instructions, and a one-page walkthrough of `Load -> Clean -> Chunk -> Embed -> Vector DB -> Retrieve -> Calculate -> Answer`.
5. Capture final verification screenshots: overview page, answered numeric question with `"Show calculation"`, refusal response, and a green nightly GitHub Actions workflow run.

### Exit Criteria
- Live Vercel frontend and live Render backend communicate cleanly over HTTPS within free-tier RAM/quota limits.
- Nightly GitHub Actions workflow runs green and new AMFI NAVs appear on the live site the next morning with zero manual steps.
- `README.md` and all 4 required verification screenshots are complete.
