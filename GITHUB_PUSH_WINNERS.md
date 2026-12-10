# Publish VeriClaim for team winners (Windows / GitHub)

Your fork already exists: https://github.com/kawtar-khallouf/winners
This file is documentation; nothing has been pushed automatically.

## A. Confirm the registration name

AXA requires the exact team name used at registration. The participants believe it is `winners`, and this package uses the proposed branch `BRANCH_winners`.

## B. Clone the fork and create your team branch

Install Git for Windows (https://git-scm.com/downloads/win) if required. Open PowerShell in an EMPTY working folder:

```powershell
git clone https://github.com/kawtar-khallouf/winners.git
cd winners
git switch -c BRANCH_winners
git branch --show-current
```

If the branch already exists on GitHub, use `git switch --track origin/BRANCH_winners` instead of `git switch -c`.

## C. Copy these project files into the clone

1. Extract `VeriClaim_HackShield_WINNERS_FINAL.zip`.
2. OPEN the project folder inside the ZIP. Select ALL its contents (including hidden `.gitignore` and `.env.example`).
3. Paste/overwrite those files into your local `winners` folder that `git clone` created. Do NOT delete the `.git` directory from the clone.
4. Verify that `app/`, `tests/`, `scripts/`, `data/`, `contracts/`, `submission/`, `README.md`, `requirements.txt` are directly inside `winners/`, not nested one level down.

Do not commit a secret `.env` file, real claim documents, credentials, or unknown third-party data.

## D. Test and push

```powershell
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/evaluate.py
git status
git add -A
git status
git commit -m "Implement VeriClaim prototype and winners report"
git push -u origin BRANCH_winners
```

GitHub may ask you to authenticate in a browser. Never share your password or personal access token with anyone.

## E. Verify the delivered branch

Visit: https://github.com/kawtar-khallouf/winners/tree/BRANCH_winners

Confirm that you see `app/`, `tests/`, `scripts/`, `results/evaluation.json`, `submission/REPORT_HACKSHIELD_WINNERS.pdf`, and that the browser branch selector says `BRANCH_winners`.

## Important date discrepancy

AXA's initial confirmation email said Fri Dec 11, 2026 **12 PM Moroccan time**, while the follow-up submission email mentioned **midnight**. Submit well before the earlier stated time or ask the organizer for a definitive interpretation.

## Public repo warning

The PDF contains the member email addresses as specifically requested in the challenge submission instructions. Your fork is public according to the GitHub screenshot; understand that these addresses will be visible publicly once pushed.
