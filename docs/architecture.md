# NAVWatch — System Architecture

> **Source specification:** [problemStatement.md](file:///Users/vaibhav/Desktop/nav123/docs/problemStatement.md) (derived from [problem_statement.txt](file:///Users/vaibhav/Desktop/nav123/docs/problem_statement.txt))  
> **Architecture pattern:** Dual-pipeline RAG & deterministic analytics system split into **Offline Ingestion** and **Online Retrieval**, built exclusively on **free tools and free-tier hosting** with **no SQL database**.

---

## 1. High-Level Overview

NAVWatch separates **data preparation and embedding** (offline scheduled jobs) from **user question handling and deterministic math** (online API requests). Both pipelines share a single persistent **ChromaDB** vector store (`data/chroma/`) and a local **ONNX `all-MiniLM-L6-v2`** embedding model (~90 MB), keeping runtime memory under Render's `512 MB` free-tier limit.

```mermaid
flowchart LR
    subgraph OFFLINE["Offline Ingestion Pipeline (GitHub Actions)"]
        direction TB
        SRC["MFapi.in Official AMFI NAVs<br/>5 Fixed HDFC Schemes"] --> ING["Load, Clean & Deduplicate<br/>Exact Text NAV + Anchor"]
        KB["Local Knowledge Base<br/>Plain-English Fund & Term Notes"] --> CHUNK["Chunk Text Notes"]
        ING --> EMB1["Embed Locally<br/>all-MiniLM-L6-v2 ONNX"]
        CHUNK --> EMB1
    end

    EMB1 --> CHROMA[("ChromaDB Vector Store<br/>data/chroma/<br/>No SQL Database")]

    subgraph ONLINE["Online Retrieval & Calculation Pipeline (Render + Vercel)"]
        direction TB
        USER(["User on Next.js Frontend<br/>Vercel Free Tier"]) --> API["FastAPI Backend<br/>Render 512 MB Free Tier<br/>20 req/min Rate Limit"]
        API --> GATE["Guardrail & Input Gate<br/>Prediction, Advice & Scope Checks"]
        GATE -->|"Numeric Query"| EXACT["Exact Metadata Filter<br/>Fund + Date Range"]
        GATE -->|"Concept Query"| SIM["Vector Similarity Search<br/>via all-MiniLM-L6-v2"]
        EXACT --> CALC["Deterministic Python Decimal<br/>Exact Math & Templates"]
        SIM --> RESP["Response Formatter<br/>+ Mandatory Disclaimer"]
        CALC --> RESP
        RESP --> USER
    end

    CHROMA --> EXACT
    CHROMA --> SIM
```

---

## 2. Offline Ingestion Pipeline

The offline pipeline populates and maintains the 30-day historical NAV ledger (plus the 1 pre-window **anchor** record) and embeds the plain-English knowledge base into ChromaDB.

### 2.1 Execution Triggers & Schedule

| Trigger | Timing (IST) | Purpose |
| :--- | :--- | :--- |
| **Initial Load** | Manual / First Run | Fetches the trailing 30 calendar days of NAVs per fund (~21–22 business days) plus 1 anchor NAV just before the window. |
| **Nightly Cron** | `23:30 IST` daily | GitHub Actions workflow fetches each fund's latest AMFI NAV after market close. |
| **Morning Catch-Up** | `09:00 IST` daily | Captures late AMFI publications or recovers from missed/delayed runs (GitHub Actions cron can be up to ~1 hour late). |

### 2.2 Pipeline Stages (`Load -> Clean -> Chunk -> Embed -> Store`)

1. **Load (`MFapi.in`):**
   - Queries **MFapi.in** (free, no API key required) for the 5 fixed HDFC Direct Plan – Growth schemes: `151750` (HDFC Defence), `118955` (HDFC Flexi Cap), `118989` (HDFC Mid Cap), `119016` (HDFC Short Term), and `130503` (HDFC Small Cap).
   - Enforces a `15s` request timeout and up to `3` retries (`5s`, `15s`, `45s` backoff). If one fund fails, the error is logged and remaining funds still update.
   - Catch-up logic requests/filters only dates strictly after the latest stored NAV date per fund.
2. **Clean & Validate:**
   - Drops and logs rows with malformed dates, non-numeric NAVs, zero or negative NAVs, or duplicate dates.
   - Preserves NAV values as **exact strings** (no floating-point conversion) so downstream calculations remain exact.
   - Guarantees idempotency: re-running ingestion for already-stored dates adds zero duplicate records.
3. **Chunk:**
   - Structures validated daily NAV entries with exact metadata fields (`fund`, `scheme_code`, `date`) for exact lookup.
   - Splits local plain-English knowledge base notes (e.g., *"What is NAV?"*, *"What does HDFC Defence invest in?"*) into searchable chunks with source file metadata.
4. **Embed:**
   - Generates dense vector embeddings locally using **`all-MiniLM-L6-v2` (ONNX, ~90 MB)**—no paid embedding API calls.
5. **Store in ChromaDB (`data/chroma/`):**
   - Persists records and vectors into ChromaDB inside `data/chroma/` (committed/packaged with the repository).
   - Strictly **no SQL database** (`SQLite`, `MySQL`, `PostgreSQL`, `SQLAlchemy`, or `.db` files).

### 2.3 Offline Ingestion Flow Diagram

```mermaid
flowchart TD
    TRIG(["Trigger: Initial Load, 23:30 IST Cron,<br/>or 09:00 IST Catch-Up"]) --> CHECK["Read Latest Stored Date<br/>per Fund in ChromaDB"]
    CHECK --> FETCH["Fetch MFapi.in for 5 HDFC Codes<br/>15s Timeout, 3 Retries: 5s, 15s, 45s"]
    FETCH -->|"Fetch Fails"| LOGERR["Log Failure & Continue Other Funds<br/>Next Scheduled Run Backfills Gap"]
    FETCH -->|"Success"| CLEAN["Clean & Validate Records<br/>Check Date, Numeric Positive NAV"]
    CLEAN -->|"Invalid or Duplicate Date"| DROP["Drop Bad Row & Log Warning<br/>Idempotent: Never Save Date Twice"]
    CLEAN -->|"Valid New Date"| KEEP["Keep NAV as Exact Text<br/>+ Fund & Date Metadata"]

    KBFILES["Local Knowledge Base Notes<br/>Plain-English Explanations"] --> CHUNK["Chunk Knowledge Text<br/>Attach Source Filename"]

    KEEP --> EMB["Embed with Local ONNX Model<br/>all-MiniLM-L6-v2, ~90 MB"]
    CHUNK --> EMB
    EMB --> STORE[("Persist to ChromaDB<br/>data/chroma/<br/>Zero SQL Storage")]
```

---

## 3. Online Retrieval & Calculation Pipeline

The online pipeline serves the **Next.js** web UI (hosted on **Vercel**) via the **FastAPI** backend (hosted on **Render** free tier). The frontend is a pure display layer: it never computes percentages, changes, or risk statistics and displays all backend values verbatim.

### 3.1 Request Flow (`Validate -> Route -> Retrieve -> Calculate -> Format`)

1. **Client State & Cold-Start Handling:**
   - User submits a question (up to `300` chars) along with the currently selected on-screen fund and alert threshold (`0.1%` to `10%`, default `1.0%`).
   - If the free Render backend is asleep, the Next.js frontend shows last night's snapshot with a `"Waking the data server"` banner until the API responds.
   - FastAPI enforces a rate limit of **`20` questions per minute per user**.
2. **Deterministic Guardrail & Validation Gate (Runs Before Any AI/Vector Lookup):**
   - **Empty input** -> returns exact fixed prompt: `"Please type a question about one of the tracked funds."`
   - **Prediction keywords/intent** -> returns exact fixed refusal (Guardrail **G3**).
   - **Buy/sell/hold/ranking advice intent** -> returns exact fixed refusal (Guardrail **G6**).
   - **Threshold out of range** (outside `0.1%`–`10%`) -> returns exact fixed message.
   - **Period > 30 days** -> returns exact fixed message.
   - **Fund resolution:** Case-insensitive, whole-word alias matching (`"debt"` does not match `"debtor"`). `"HDFC"` alone resolves to the fund selected on screen. Off-topic funds/topics trigger the exact off-topic refusal (Guardrail **G5**).
3. **Dual Retrieval Paths in ChromaDB:**
   - **Numeric / Analytical Path (Exact Metadata Filter Only):**
     - Fetches stored NAV strings strictly via **exact metadata filters** (fund + date range up to `30` days ending on the **latest stored NAV date**, not today's calendar date).
     - Vector similarity search is **never** used to retrieve NAV numbers.
   - **Knowledge / Explanation Path (Vector Similarity Search):**
     - Embeds the user question with local `all-MiniLM-L6-v2` ONNX and queries ChromaDB for matching explanation chunks.
     - If similarity is below threshold, returns `"I don't have an explanation for that yet."` rather than guessing.
4. **Deterministic Calculation Engine (`Python Decimal`):**
   - Converts exact NAV strings to `Decimal` (never `float`).
   - Computes:
     - Period `%` change and `₹` change (`+1.43%`, `−0.18%`, `₹ 2,438.9620`).
     - Threshold big-move flags (`>=` user threshold).
     - Normalized comparison series (each fund rebased to `100` at period start, fixed order, never ranked).
     - 30-day risk metrics: volatility, max drawdown, best day, worst day, and up/down/flat day counts.
   - Generates the `"Show calculation"` payload containing the exact records and formula with real values (Guardrails **G1**, **G7**).
5. **Template Assembly & Mandatory Guardrails:**
   - Populates fixed response templates with formatted numbers (`4` decimal places with Indian digit grouping for NAVs/`₹`, `2` decimal places with sign and real `−` for `%`, `DD Mon YYYY` dates), explicit date range (Guardrail **G2**), and the mandatory disclaimer `"Past performance doesn't guarantee future returns."` on every response and refusal (Guardrail **G4**).

### 3.2 Online Retrieval & Calculation Flow Diagram

```mermaid
flowchart TD
    REQ(["User Request from Next.js<br/>Question, Selected Fund, Threshold"]) --> RL["FastAPI Rate Limiter<br/>Max 20 Questions/Min/User"]
    RL --> EMPTY{"Empty Question?"}
    EMPTY -->|"Yes"| R_EMPTY["Fixed Reply: Empty Question<br/>+ Mandatory Disclaimer"]
    EMPTY -->|"No"| RULES{"Prediction or<br/>Advice Intent?"}
    RULES -->|"Prediction"| R_PRED["Fixed Reply: No Predictions<br/>+ Mandatory Disclaimer"]
    RULES -->|"Advice or Ranking"| R_ADV["Fixed Reply: No Advice<br/>+ Mandatory Disclaimer"]
    RULES -->|"Safe Intent"| PARSE["Resolve Fund, Period & Threshold<br/>Whole-Word Case-Insensitive Match"]

    PARSE -->|"Period Over 30 Days"| R_PER["Fixed Reply: Max 30 Days<br/>+ Mandatory Disclaimer"]
    PARSE -->|"Threshold Outside 0.1% to 10%"| R_THR["Fixed Reply: Invalid Threshold<br/>+ Mandatory Disclaimer"]
    PARSE -->|"Off-Topic Fund"| R_OFF["Fixed Reply: 5 Tracked Funds Only<br/>+ Mandatory Disclaimer"]

    PARSE -->|"Numeric Query"| EXACT["Query ChromaDB by Exact Filter<br/>Fund + Dates up to Latest Stored NAV"]
    PARSE -->|"Explanation Query"| SIM["Embed Query & Similarity Search<br/>ChromaDB Knowledge Base"]

    EXACT --> DEC["Calculate in Python Decimal<br/>% & Rupee Change, Risk, 100-Base Compare"]
    DEC --> TMPL["Format Fixed Answer Template<br/>Date Range + Show Calculation<br/>+ Mandatory Disclaimer"]

    SIM -->|"Match Found"| EXP["Return Knowledge Text<br/>+ Source Filename + Disclaimer"]
    SIM -->|"Low Similarity"| R_NOEXP["Fixed Reply: No Explanation Found<br/>+ Mandatory Disclaimer"]
```

---

## 4. Retrieval Separation & Storage Rules

NAVWatch enforces a strict separation between **exact data lookup** and **semantic retrieval** inside a single **ChromaDB** store (`data/chroma/`):

| Data / Query Type | Retrieval Mechanism | Calculation / AI Involvement | Output Guarantee |
| :--- | :--- | :--- | :--- |
| **Daily NAVs, Changes, Alerts, Risk, Comparison** | **Exact metadata filtering** (`fund`, `date`) | **100% Python `Decimal`**; zero AI number generation | Exact `4`-decimal `₹` & `2`-decimal `%` + `"Show calculation"` |
| **Terms & Fund Profiles (`"What is NAV?"`)** | **Vector similarity search** (`all-MiniLM-L6-v2` ONNX) | Retrieval only; low similarity refuses cleanly | Exact stored note text + source file |
| **Prediction / Advice / Off-Topic** | **Deterministic rule checks** | No retrieval or math executed | Exact word-for-word fixed refusal text |
| **SQL Storage (`SQLite`, `PostgreSQL`, `.db`)** | **Forbidden** | N/A | Zero SQL files or ORMs anywhere in repo |

---

## 5. Deployment & Offline Testing Architecture

```mermaid
flowchart LR
    DEV["GitHub Repository<br/>Source Code + data/chroma/ + Workflows"] -->|"Nightly & Catch-Up Cron<br/>23:30 IST & 09:00 IST"| GHA["GitHub Actions<br/>Offline Ingestion & CI Tests"]
    GHA -->|"Commits Updated<br/>data/chroma/"| DEV
    DEV -->|"Auto-Deploy Backend"| RENDER["Render Free Tier 512 MB<br/>Python 3.14 + FastAPI + ONNX"]
    DEV -->|"Auto-Deploy Frontend"| VERCEL["Vercel Free Tier<br/>Next.js Presentation UI"]
    VERCEL -->|"HTTPS Question & Filter Request"| RENDER
    RENDER -->|"Exact Pre-Formatted JSON Values"| VERCEL
```

### Key Constraints & Known Open Issue

- **Offline Test Suite:** Automated tests run completely offline without internet access or external AI APIs (mocked/fixture inputs validate clean, calculation, formatting, and guardrail paths).
- **Known Open Issue:** In certain automated test runs, ChromaDB can fail to query a database written moments earlier within the same process (`"Nothing found on disk"`). Observed only in tests and tracked for resolution.
