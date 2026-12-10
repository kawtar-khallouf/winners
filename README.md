# VeriClaim — HackShield Data & AI Challenge

**Team:** winners (Kawtar Khallouf and Sohail Charef)  |  **GitHub fork:** https://github.com/kawtar-khallouf/winners  |  **Submission branch:** `BRANCH_winners`


A working **explainable deterministic baseline** for synthetic auto-insurance claims. This repository is a fork-ready extension of the organizers' starter kit. The original project description, architecture, data samples, and rubric are retained.

> **Scope and integrity.** This release is not a trained fraud classifier, not a computer-vision damage model, and not a production decision engine. For the synthetic SVGs, it reads author-provided descriptions in the files, not pixels. Real raster images are accepted but explicitly flagged as **not analyzed**; the claim then goes to human review unless other independent evidence safely resolves it. Actual deployment requires validated insurance rules, privacy controls, calibrated models, and human oversight.

## Run on Windows / macOS / Linux

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On macOS/Linux activate with `source .venv/bin/activate`. Open <http://127.0.0.1:8000> and click **Lancer l'analyse**. No API key or database is required. Use Python 3.11 or newer.

### Tests and metrics

```powershell
python -m pytest -q
python scripts/evaluate.py
```

The commands generate `results/evaluation.json` and `results/example-decision.json`. The four organizer cases are **visible development examples, not a hidden test set**. The evaluation script includes four extra perturbations, but this is not a statistically meaningful estimate of production performance. A hidden split with representative labels is required for model quality claims.

## Demo scenarios

| ID | Expected | Explanation |
| --- | --- | --- |
| CLM-SYN-001 | covered / automatic | Collision, evidence, C-01 and C-05, €300 deductible |
| CLM-SYN-002 | undetermined / human_review | No repair estimate, C-03 |
| CLM-SYN-003 | undetermined / fraud_review | Quote/declared amount and chronology discrepancy, C-04 |
| CLM-SYN-004 | not_covered / automatic | Mechanical breakdown excluded, C-02 |

The fifth `CLM-DEMO-001` illustrates form + synthetic SVG captions + estimate. Its adapter assumes demo policy validity dates (warning shown); it is excluded from accuracy metrics.

## Data-flow and trust boundary

```text
Form / Policy / Attachments
  -> deterministic validation and path controls
  -> form evidence + document extraction + SVG-caption reader
  -> EvidenceStore (required fields and unique IDs)
  -> contract sections C-01 ... C-05
  -> contradiction rules / explainable risk score
  -> arbiter(EvidenceStore, clauses)  [NO RAW INPUTS]
  -> citation validation -> decision / human review -> letter draft
```

**EvidenceStore:** `contracts/evidence-store.schema.json`; the pipeline also validates the essential schema attributes. Each cited `ev-*` ID is required to exist. Every `C-XX` citation is matched against parsed contract headings. Unsupported attachments, corrupt PDFs and absent estimates create warnings and/or review routes. No silent hallucinated claim amounts.

**Score:** a heuristic indicator on `[0,1]`, never a calibrated probability. Base `0.06`; a material amount mismatch adds `0.58`; a repair quote preceding the incident adds `0.26`; mismatched policy IDs add `0.35`. Scores of at least `0.65` cause a `fraud_review` for otherwise eligible collisions. Missing documents do not in themselves imply fraud. Engine rules are examples for the synthetic pack, not actuarial rules.

**Decision:** covered if in term, collision coverage active, a usable synthetic damage caption and estimate are available, and no material contradiction is detected. Apply the deductible and provide valid citations. Out-of-policy or mechanical exclusions are cited; uncertain cases go to human review. Claims and supporting records are never used as direct arbiter arguments.

## REST API

- `GET /api/health`
- `GET /api/cases`
- `GET /api/analyze/CLM-SYN-001` (also 002, 003, 004 or CLM-DEMO-001)
- `POST /api/analyze` with `claim`, `policy`, and an optional list of uploaded files as `{name, content_base64}`. The API imposes a per-file 6 MB limit and accepts PDF, TXT, SVG and common image extensions. `POST` does not persist files or claim data.
- Open `http://127.0.0.1:8000/docs` for interactive API documentation.

## Repository

- `app/pipeline.py` — extractors, evidence validation, fraud rules, blind arbiter, letter.
- `app/main.py` — FastAPI routes.
- `app/web/index.html` — offline dashboard, risk display, evidence and citations.
- `tests/test_pipeline.py` — nominal and adversarial unit tests.
- `tests/test_api.py` — HTTP integration checks (FastAPI TestClient).
- `scripts/evaluate.py` — case-by-case development benchmark and perturbations.
- `results/` — generated development outputs.
- `submission/REPORT_HACKSHIELD_WINNERS.pdf` — team report with roster and reproducible evaluation.
- `BRIEF.md`, `ARCHITECTURE.md`, `DATASETS.md`, `EVALUATOR_GUIDE.md` — organizers' supplied documents.

## Outstanding work / limits

1. **Real vision model:** train or benchmark a VehiDE-based model, license and source verified. Do not present SVG author captions as predicted vision labels.
2. **Genuine contract retrieval:** the included small contract uses exact section retrieval and deterministic clause rules, not neural RAG; benchmark retrieval before introducing a model.
3. **Real fraud model:** require labeled data, separate training/test split, calibration, false-positive analysis and human review policies.
4. **Validation:** currently no customer identity validation, OCR for image-based PDFs, audio transcription, cloud persistence or access-controlled review portal.
5. **Privacy & security:** synthesized local data only; production would need authentication, at-rest encryption, file antivirus scanning, audit logging and retention policies.
6. **Cost and latency:** no external per-call API charges in the base path; host hardware costs and reviewer time excluded. Benchmark timings are environment-dependent.

## Fork / submission rules — organizer email supersedes older README

1. Fork the organizer repository into **one GitHub account per team**, not into the central repo.
2. Create `BRANCH_winners` in this fork (only if AXA registration confirms this name), replacing spaces with `-`.
3. Commit project and PDF report to that branch, and push the branch to your fork.
4. The report includes team roster and member emails provided by the team; never commit real claim data, private API keys, or `.env`.
5. The organizer emails conflict about the deadline (Dec 11 at 12:00 PM versus Dec 11 at midnight, Morocco time). Submit as early as possible and request clarification if needed. Follow the explicit email fork instructions rather than the outdated `COLLABORATION.md`.

Git example for this team's **existing** fork (Windows PowerShell):
```powershell
git clone https://github.com/kawtar-khallouf/winners.git
cd winners
git switch -c BRANCH_winners
# Now COPY THE CONTENTS of this ZIP's project folder into this cloned winners directory, keeping the .git directory.
git add -A
git status
git commit -m "Implement VeriClaim prototype and winners report"
git push -u origin BRANCH_winners
```

**Important:** if `BRANCH_winners` already exists remotely, use `git switch --track origin/BRANCH_winners` instead of `git switch -c`. Only submit on the branch after verifying `git branch --show-current` prints `BRANCH_winners`.

No write permission to the central repository is needed. `COLLABORATION.md` in the original starter is outdated according to the Dec 9 organizer clarification.

<!-- VERICLAIM_DEMO_START -->
## Demo screenshots - 4 synthetic insurance claims

The screenshots below were captured from the locally running VeriClaim dashboard on the organizer-provided synthetic claim cases. The system is a **deterministic explainable prototype**, not a production or trained AI fraud detector.

Run the demo using `python -m uvicorn app.main:app --reload` then open http://127.0.0.1:8000. Selecting a scenario in the left panel automatically analyzes that case; the **Lancer l’analyse** button re-runs the selected case and displays the last execution status.

| Case | Observed decision | Screenshot |
|---|---|---|
| CLM-SYN-001 | Covered / automatic | [Open screenshot](demo/01_couverture.png) |
| CLM-SYN-002 | Human review | [Open screenshot](demo/02_piece_absente.png) |
| CLM-SYN-003 | Fraud review | [Open screenshot](demo/03_incoherences.png) |
| CLM-SYN-004 | Not covered / automatic | [Open screenshot](demo/04_exclusion.png) |

### Evidence from the local application

**01. Covered claim - CLM-SYN-001**

Covered / automatic. Risk 6/100; eligible payout EUR 1,550; clauses C-01 and C-05.

![01. Covered claim](demo/01_couverture.png)

**02. Missing supporting document - CLM-SYN-002**

Human review. Missing supporting damage evidence / estimate; no fraud allegation.

![02. Missing supporting document](demo/02_piece_absente.png)

**03. Inconsistent information - CLM-SYN-003**

Fraud review. Rule-based risk 90/100: amount mismatch and quote date discrepancy.

![03. Inconsistent information](demo/03_incoherences.png)

**04. Contract exclusion - CLM-SYN-004**

Not covered / automatic. Mechanical failure excluded under clause C-02; risk 6/100.

![04. Contract exclusion](demo/04_exclusion.png)

### Reproduce the checks

```bash
python -m pytest -q
python scripts/evaluate.py
```

See the [PDF report with four screenshot annexes](submission/REPORT_HACKSHIELD_WINNERS.pdf). The scores are heuristic and the visible synthetic tests are not independent performance estimates.

<!-- VERICLAIM_DEMO_END -->
