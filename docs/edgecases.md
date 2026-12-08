# NAVWatch — Edge Cases & Test Matrix

> **Source specifications:** [architecture.md](file:///Users/vaibhav/Desktop/nav123/docs/architecture.md) and [implementation.md](file:///Users/vaibhav/Desktop/nav123/docs/implementation.md) (grounded in [problemStatement.md](file:///Users/vaibhav/Desktop/nav123/docs/problemStatement.md))  
> **Scope:** Every operational, data, retrieval, guardrail, calculation, UI, and deployment edge case NAVWatch can encounter, each assigned a unique **Test ID** (`EC-01` through `EC-40`).

---

## 1. Data Ingestion & Cleaning (`MFapi.in` & Schedule)

| Test ID | Edge Case | Expected Behavior |
| :--- | :--- | :--- |
| **EC-01** | `MFapi.in` request times out (`> 15s`) | Client aborts at `15s` and retries up to `3` times with `5s`, `15s`, `45s` backoff. |
| **EC-02** | Single fund fetch fails after all retries | Failure is logged; the remaining `4` funds still update; next scheduled run backfills the gap. |
| **EC-03** | Source row has malformed or unparseable date | Row is dropped and logged; valid rows in the same response are still ingested. |
| **EC-04** | Source row has non-numeric, `0`, or negative NAV | Row is dropped and logged; only strictly positive `Decimal`-parseable NAVs are kept as exact text. |
| **EC-05** | Duplicate `(fund, date)` in source or re-run ingestion | Deduplication prevents saving any date twice; re-running ingestion adds `0` new records. |
| **EC-06** | Nightly `23:30 IST` run is missed or AMFI publishes late | `09:00 IST` catch-up run fetches all dates strictly after the latest stored NAV date per fund. |
| **EC-07** | GitHub Actions cron starts up to ~1 hour late | Catch-up logic ingests all missing business dates since the latest stored date without gaps. |
| **EC-08** | Initial 30-day load needs first day's daily change | Ingestion also loads the `1` **anchor** NAV immediately preceding the 30-day window. |
| **EC-09** | Weekend or market holiday (no NAV published) | No empty/placeholder record is created; Monday's daily change compares against Friday (last trading day). |
| **EC-10** | Today is a holiday or pre-publication | Every period ends on the **latest stored NAV date**, never today's calendar date. |

---

## 2. Storage & ChromaDB (`data/chroma/`)

| Test ID | Edge Case | Expected Behavior |
| :--- | :--- | :--- |
| **EC-11** | Accidental SQL dependency or `.db` file in repo | Repository contains zero SQLite, MySQL, PostgreSQL, SQLAlchemy, or `.db` application files. |
| **EC-12** | ChromaDB in-process test search immediately after write | Mitigate known open issue (`"Nothing found on disk"`) via isolated test client/collection lifecycle or refresh. |
| **EC-13** | Render free-tier ephemeral disk wipes on restart | `data/chroma/` is committed in GitHub by Actions and packaged with the deployment so data persists across restarts. |
| **EC-14** | Memory pressure on Render `512 MB` free tier | Local `all-MiniLM-L6-v2` ONNX (~90 MB) + FastAPI + ChromaDB stay within `512 MB` RAM. |

---

## 3. Input Validation & Fund / Parameter Resolution

| Test ID | Edge Case | Expected Behavior |
| :--- | :--- | :--- |
| **EC-15** | Empty or whitespace-only question | Returns exact fixed reply: `"Please type a question about one of the tracked funds."` + disclaimer. |
| **EC-16** | Question exceeds `300` characters | Rejected cleanly by input validation before retrieval or LLM calls. |
| **EC-17** | Question contains only `"HDFC"` without scheme name | `"HDFC"` alone is not treated as a fund; resolves to the fund currently selected on screen. |
| **EC-18** | Substring collision in fund alias (e.g., `"debtor"` vs `"debt"`) | Whole-word, case-insensitive matching ensures `"debt"` does **not** match `"debtor"`. |
| **EC-19** | Question names no fund at all | Uses the fund currently selected on screen. |
| **EC-20** | Question asks about an untracked fund or off-topic subject | Returns exact fixed off-topic refusal listing the 5 tracked funds + disclaimer (**G5**). |
| **EC-21** | Requested period exceeds `30` days | Returns exact fixed reply: `"NAVWatch answers questions for periods up to 30 days. Please ask about 30 days or less."` + disclaimer. |
| **EC-22** | Alert threshold `< 0.1%` or `> 10%` | Returns exact fixed reply: `"Please choose a threshold between 0.1% and 10%."` + disclaimer. |
| **EC-23** | Question specifies no alert threshold | Uses the alert threshold currently selected on screen (default `1.0%`). |

---

## 4. Guardrails & Fixed Refusals (`G1–G7`)

| Test ID | Edge Case | Expected Behavior |
| :--- | :--- | :--- |
| **EC-24** | Prediction or forecast question (e.g., *"What will NAV be next week?"*) | Deterministic rule check returns exact prediction refusal + disclaimer (**G3**). |
| **EC-25** | Buy, sell, hold, or fund-ranking question (e.g., *"Which fund is best?"*) | Deterministic rule check returns exact advice refusal + disclaimer (**G6**). |
| **EC-26** | Chart or response date range past latest stored NAV | Clamped strictly to the latest stored NAV date; charts never extend into the future (**G3**). |
| **EC-27** | Disclaimer visibility across all responses and pages | `"Past performance doesn't guarantee future returns."` appears on every answer, refusal, and page (**G4**). |
| **EC-28** | LLM attempts to generate or alter a number | Blocked by architecture: all numbers are computed in Python `Decimal` and injected via fixed templates (**G1**). |
| **EC-29** | User exceeds `20` questions per minute | FastAPI rate limiter returns HTTP `429` cleanly. |

---

## 5. Retrieval, Calculation & Formatting

| Test ID | Edge Case | Expected Behavior |
| :--- | :--- | :--- |
| **EC-30** | Numeric query accidentally routed to vector similarity | Numeric queries must use **exact metadata filters** (`fund`, `date`) only; never similarity search. |
| **EC-31** | Explanation query has low similarity in knowledge base | Returns exact fixed reply: `"I don't have an explanation for that yet."` + disclaimer (never guesses). |
| **EC-32** | Floating-point rounding drift in NAV arithmetic | All arithmetic uses `Python Decimal` from exact stored strings; never `float`. |
| **EC-33** | Number, sign, and date formatting | NAVs/₹ to `4` decimals with Indian grouping (`₹ 2,438.9620`); `%` to `2` decimals with sign & real `−` (`+1.43%`, `−0.18%`); dates as `DD Mon YYYY`. |
| **EC-34** | Day with `0.00%` NAV change | Counted as a **flat** day in the 30-day up/down/flat day breakdown. |
| **EC-35** | Normalized `100`-base multi-fund comparison | Each fund is rebased to `100` at period start and displayed in fixed order, never ranked. |
| **EC-36** | `"Show calculation"` transparency check | Every numeric answer includes the exact stored NAV records and formula populated with real values (**G7**). |
| **EC-37** | Groq free-tier `429`, timeout, or missing `GROQ_API_KEY` | Automatically falls back to deterministic template / verbatim knowledge-base chunk + source file without error. |

---

## 6. Frontend & Deployment

| Test ID | Edge Case | Expected Behavior |
| :--- | :--- | :--- |
| **EC-38** | Render free-tier backend asleep (`15`-min spin-down) | Next.js displays last night's snapshot with `"Waking the data server"` banner until the API responds. |
| **EC-39** | Frontend calculation drift | Next.js performs zero math and renders all numbers, signs, and dates verbatim from the FastAPI JSON response. |
| **EC-40** | Offline CI / test execution without internet or AI keys | Full `pytest` suite passes 100% offline with mocked `MFapi.in` fixtures and no `GROQ_API_KEY`. |
