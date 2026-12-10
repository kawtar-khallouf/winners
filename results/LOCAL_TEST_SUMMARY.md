# Local validation — HackShield 2026 — winners

Reproduce with:

```powershell
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/evaluate.py
```

Validation on 2026-12-10:
- **20 / 20 pytest tests passed** (14 pipeline + 6 HTTP API).
- **4 / 4 public synthetic cases** matched expected decisions and routes.
- **4 / 4 perturbations** passed.
- Mean local in-process runtime: **0.627 ms**, p95 nearest-rank: **1.525 ms** on four examples; not stable production SLAs.
- The dashboard, health endpoint, demo case API and malformed requests have HTTP integration checks.
- No trained visual classifier, fraud ML model, or production AI deployment is claimed.

**Caution:** public development examples cannot measure real-world generalization or calibrated fraud prediction.

Team fork: `https://github.com/kawtar-khallouf/winners`.
Team branch: `BRANCH_winners` (verify that `winners` is exactly the AXA-registered name).
Report: `submission/REPORT_HACKSHIELD_WINNERS.pdf`.
