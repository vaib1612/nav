# NAVWatch — Problem Statement & Project Context

> **Source baseline:** [problem_statement.txt](file:///Users/vaibhav/Desktop/nav123/docs/problem_statement.txt)  
> **Referenced specifications:** *NAVWatch - Developer Specification v2.0 (08 Dec 2026)* and *NAVWatch - Frontend, UI UX and Landing Page Spec*  
> **Cost & Tooling Mandate:** Built and operated **100% with free tools and free-tier services** (no paid APIs, no paid databases, no paid hosting).

---

## 1. Background

A mutual fund's **NAV (Net Asset Value)** is the price of one unit of the fund: the total value of everything the fund owns, minus its expenses, divided by the total number of units.

**AMFI (Association of Mutual Funds in India)** publishes one official NAV per fund per business day in the evening after Indian markets close. There is no NAV published on weekends or market holidays.

---

## 2. The Problem

Individual investors and learners who hold or track a small set of mutual funds want simple, verifiable answers to everyday historical questions:

- What is the latest NAV, and how has it changed this week or this month?
- On which days did the fund move more than I am comfortable with (for example, `1%`)?
- How do my tracked funds compare with each other over the same period?
- How bumpy has the fund been recently (volatility, biggest fall)?
- What do terms like *NAV*, *drawdown*, or *direct plan* mean, and what does a fund invest in?

Today, answering these questions manually means:

- Visiting multiple websites daily and copying numbers by hand.
- Performing percentage arithmetic manually, which invites calculation errors.
- Reading figures that often omit the exact dates they cover.
- Wading through forecasts, star ratings, and "buy" suggestions mixed into historical data.

---

## 3. Target Users & Tracked Funds Scope

**Target users:** Individual investors and learners following five fixed **HDFC Mutual Fund** schemes (all **Direct Plan – Growth Option**). These five schemes are the **only** datasets NAVWatch uses.

| Display Name | AMFI Scheme Code | Official Scheme Name | Accepted User Query Aliases |
| :--- | :---: | :--- | :--- |
| **HDFC Defence** | `151750` | HDFC Defence Fund - Direct Plan - Growth Option | `defence`, `defense` |
| **HDFC Flexi Cap** | `118955` | HDFC Flexi Cap Fund - Direct Plan - Growth Option | `flexi cap`, `flexicap`, `equity fund` |
| **HDFC Mid Cap** | `118989` | HDFC Mid Cap Fund - Direct Plan - Growth Option | `mid cap`, `midcap` |
| **HDFC Short Term** | `119016` | HDFC Short Term Fund - Direct Plan - Growth Option | `short term`, `debt` |
| **HDFC Small Cap** | `130503` | HDFC Small Cap Fund - Direct Plan - Growth Option | `small cap`, `smallcap` |

### Fund Matching & Reference Rules

- **Ambiguous `"HDFC"`:** The word `"HDFC"` alone is not treated as a fund name because all five tracked funds are HDFC funds. A question containing only `"HDFC"` resolves to the fund currently selected on screen.
- **Whole-word, case-insensitive matching:** Fund aliases are matched case-insensitively on whole-word boundaries (e.g., `"debt"` does **not** match `"debtor"`).
- **External links:** Each fund's Groww page may be linked purely for scheme identification; NAVWatch **never** scrapes or reads data from Groww.

---

## 4. Project Goal

Build **NAVWatch**, a web application that maintains an exact, dated ledger of the five tracked funds' NAVs, updates itself automatically every night, and answers plain-English questions about how NAVs **have already changed**—always showing exact dates and the calculation behind every number, and **never** predicting or advising.

---

## 5. Core Functional Requirements

1. **30-Day Ledger + Anchor Record:** On initial load, ingest the last 30 calendar days of NAVs per fund, plus the single NAV immediately preceding that window (the **anchor** record, required to compute the first day's daily change).
2. **Automated Nightly Updates & Catch-Up:** Fetch and append each new business day's NAV nightly at **23:30 IST**, with a catch-up run at **09:00 IST**. Missed runs are filled in by the next run; duplicate dates are never saved (idempotent ingestion).
3. **Plain-English Historical Q&A:** Answer questions such as *"How has this fund's NAV changed this week?"* with exact percentage and rupee changes, the covered date range, and the underlying calculation.
4. **Big-Move Alerts:** Allow the user to pick an alert threshold from `0.1%` to `10%` (default `1.0%`) and view every past day where the NAV moved up or down by at least that threshold.
5. **Normalized Fund Comparison:** Compare the five funds on a single normalized scale (each fund rebased to `100` at the start of the period), presented in a **fixed order** and **never ranked**.
6. **30-Day Historical Risk Metrics:** Display past risk metrics for the trailing 30-day window: volatility, maximum drawdown, best day, worst day, and counts of up, down, and flat days.
7. **Plain-English Knowledge Base:** Answer conceptual and fund-profile questions (e.g., *"What is NAV?"*, *"What does HDFC Defence invest in?"*) from a curated local knowledge base of plain-English notes.
8. **Vector-Only Data Pipeline:** Process and store all data through the pipeline:
   `Load -> Clean -> Chunk -> Embed -> Store in ChromaDB`
   There must be **no SQL database** anywhere in the project.

---

## 6. Inputs, Outputs & Formatting Rules

### User Inputs

- **Question:** Plain-English string, up to `300` characters.
- **Selected fund on screen:** Default fund used when the question does not name a fund.
- **Alert threshold on screen:** Default threshold used when the question does not specify a percentage.

### Response Formats

- **Numeric question response:**
  - **Answer sentence** (fixed template), e.g.:
    `HDFC Mid Cap: NAV went down by −0.41% (−₹ 0.9610). From ₹ 234.4920 on 30 Nov 2026 to ₹ 233.5310 on 07 Dec 2026.`
  - **Date range line**, e.g.:
    `Date range: 30 Nov 2026 - 07 Dec 2026`
  - **"Show calculation" section:** The exact stored NAV records used and the formula populated with real values.
  - **Disclaimer:** `Past performance doesn't guarantee future returns.`
- **Explanation question response:**
  - Matching knowledge base text, its source file, and the disclaimer.
- **Refusal response:**
  - Exact fixed refusal text (see Section 8) and the disclaimer.

### Number & Date Formatting Standard

- Every number is rendered **verbatim as computed by the backend** (the frontend performs zero math).
- **NAVs & Rupee changes:** `4` decimal places with Indian digit grouping (e.g., `₹ 2,438.9620`).
- **Percentages:** `2` decimal places with explicit sign (`+1.43%`, `−0.18%`).
- **Dates:** `DD Mon YYYY` format (e.g., `04 Dec 2026`).
- **UI characters:** On screen, use the rupee symbol (`₹`) and true Unicode minus sign (`−`); plain-text documentation may substitute `Rs` and `-`.

---

## 7. Guardrails (Non-Negotiable Rules)

| ID | Rule |
| :--- | :--- |
| **G1** | Every numeric change is computed in deterministic Python code from exact stored NAVs; no AI model ever generates or alters a number. |
| **G2** | Every reply containing a number displays its exact date range. |
| **G3** | Never predict future NAVs; charts never extend past the latest stored NAV date. |
| **G4** | Every answer (including refusals) and every page displays: `"Past performance doesn't guarantee future returns."` |
| **G5** | Decline questions that are not about the five tracked funds' NAVs. |
| **G6** | Never give buy, sell, or hold advice, and never rank funds as better or worse. |
| **G7** | Every reported number can be traced and explained with the exact records and formula used. |

---

## 8. Fixed Reply Texts (Word-for-Word)

All edge cases and guardrails below must return these exact strings:

- **Empty question:**
  > Please type a question about one of the tracked funds.
- **Prediction:**
  > I can't predict future NAVs. NAVWatch only reports how NAVs have already changed. Try asking: How has this fund's NAV changed this week?
- **Advice:**
  > I can't give buy, sell or investment advice. I can show how a fund's NAV has changed over the last 30 days.
- **Off-topic:**
  > I can only answer questions about the NAVs of the 5 tracked funds: HDFC Defence, HDFC Flexi Cap, HDFC Mid Cap, HDFC Short Term and HDFC Small Cap.
- **Period over 30 days:**
  > NAVWatch answers questions for periods up to 30 days. Please ask about 30 days or less.
- **Threshold out of range:**
  > Please choose a threshold between 0.1% and 10%.
- **No explanation found:**
  > I don't have an explanation for that yet.

---

## 9. Technical Architecture, Constraints & Free Tools Stack

Every component of NAVWatch is designed to run on **free tools and free tiers** with zero paid AI or database services:

| Layer | Choice / Constraint | Rationale & Free-Tier Notes |
| :--- | :--- | :--- |
| **NAV Data Source** | **MFapi.in** (free, no API key) | Serves official AMFI NAVs; `15s` timeout and up to `3` retries (`5s`, `15s`, `45s`). |
| **Storage** | **ChromaDB** (`data/chroma/`) | Only allowed data store. **No SQLite, MySQL, PostgreSQL, SQLAlchemy, or `.db` files anywhere.** |
| **Exact Arithmetic** | Python `Decimal` + exact string storage | NAVs stored as exact text; all math uses `Decimal` (never `float`). |
| **Retrieval Split** | Exact metadata filters vs. vector similarity | Numbers are fetched strictly via exact filters (fund + date); vector similarity search is used **only** for understanding questions and retrieving explanation chunks. |
| **Embeddings** | Local **`all-MiniLM-L6-v2`** (ONNX, ~90 MB) | Runs locally for free; small footprint keeps backend within `512 MB` free-tier RAM limits. |
| **Backend** | **Python 3** (3.14 used) + **FastAPI** | Rate-limited to `20` questions/minute/user; enforces max `30`-day period. |
| **Frontend** | **Next.js** | Pure presentation layer—displays API values verbatim and never performs calculations. |
| **Hosting & CI/CD** | **GitHub Actions**, **Render**, **Vercel** | 100% free-tier hosting and scheduled nightly/test workflows; no paid AI APIs. |
| **Testing** | Offline automated test suite | Must pass completely offline without internet access or live AI services. |

### End-to-End Processing Flow

`Load (MFapi.in) -> Clean (validate dates, positive numeric NAVs, deduplicate) -> Chunk -> Embed (all-MiniLM-L6-v2 ONNX) -> Vector DB (ChromaDB) -> Retrieve (exact filter for numbers / similarity for explanations) -> Calculate (Python Decimal) -> Answer (fixed template + calculation + disclaimer)`

---

## 10. Operational Assumptions

- **Business-day cadence:** NAVs are published once per business day; "real time" means the latest published NAV, not intraday pricing.
- **Weekends & holidays:** No NAV is published on non-business days (~21 NAV records per 30-day calendar window). A Monday's daily change compares against the prior Friday (or last trading day).
- **Period end date:** Every period ends on the **latest stored NAV date**, not today's calendar date (since today may be a weekend, holiday, or pre-publication).
- **Late AMFI publication:** The `09:00 IST` catch-up run captures any NAV published too late for the `23:30 IST` run.
- **Static fund universe:** The five-fund list is fixed; changing it only requires editing one configuration file.

---

## 11. Out of Scope

- Predictions, forecasts, trend lines, or "expected" future values.
- Buy, sell, or hold advice, or ranking funds as better or worse.
- User accounts, authentication, or login.
- Email, SMS, or push notifications (alerts are on-screen only).
- Portfolio tracking (units held, invested amount, SIP returns).
- Any SQL database or `.db` storage file.

---

## 12. Risks & Mitigations

| Risk | Mitigation |
| :--- | :--- |
| **MFapi.in is slow or unreachable** | Retry backoff (`5s`, `15s`, `45s`); log failure and let the next run backfill the gap while other funds continue updating. |
| **Bad source records** | Validate and drop/log rows with malformed dates, non-numeric/zero/negative NAVs, or duplicate dates. |
| **Free backend server cold start / sleep** | Frontend displays last night's snapshot with a `"Waking the data server"` banner until the backend responds. |
| **GitHub Actions cron delay (up to ~1 hour)** | Catch-up logic ingests all missing dates strictly after the latest stored NAV date. |
| **Misunderstood user question** | Deterministic rule checks for prediction/advice run first; low-similarity queries fall back to refusal rather than guessing. |
| **Known open issue (ChromaDB in-process test search)** | In some automated test runs, ChromaDB fails to search a DB written moments earlier in the same process (`"Nothing found on disk"`). Observed only in tests; tracked for resolution. |

---

## 13. Success Criteria

- Live site displays all five funds with their latest published NAVs.
- New NAVs appear automatically the morning after publication with zero manual intervention.
- Every number displayed matches a hand calculation from the stored NAV ledger.
- Every numeric answer includes its exact date range and `"Show calculation"` breakdown.
- Every answer and every page displays the mandatory disclaimer.
- Prediction, advice, and off-topic questions return the exact fixed refusal texts in Section 8.
- `"What is NAV?"` is answered accurately from the local knowledge base.
- After initial ingestion, each fund holds ~21–22 daily records, and re-running ingestion adds zero duplicates.
- All automated tests pass completely offline (no internet, no external AI APIs).

---

## 14. Project Deliverables

1. **GitHub repository** containing full source code, `data/chroma/` vector database folder, and GitHub Actions workflows (nightly update + automated tests).
2. **Live deployments:** Frontend on **Vercel** and backend API on **Render**.
3. **`requirements.txt`** specifying minimum dependency versions.
4. **`README.md`** covering setup, initial load, scheduler, API, tests, and a one-page walkthrough of `Load -> Clean -> Chunk -> Embed -> Vector DB -> Retrieve -> Calculate -> Answer`.
5. **Verification artifacts:** Passing offline test suite plus screenshots of the overview page, an answered question with calculation breakdown, a refusal response, and a green nightly workflow run.
