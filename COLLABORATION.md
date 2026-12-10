# Collaboration & GitHub submission — corrected organizer instructions

**This file reflects the organizer's clarification email of December 9, 2026.**
The older starter text requiring `Write` permission on the organizer's central
repository was superseded. **Do NOT ask for central write access**.

1. Visit https://github.com/BendaoudHamza/HackShield-Graduate-Hackathon-2026-Data-AI-Challenge and press **Fork**. One fork per team is sufficient.
2. The fork owner may add teammates as collaborators in their **own fork** under **Settings → Collaborators**.
3. Create a branch named exactly `BRANCH_<Registered-Squad-Name>`, with spaces replaced by dashes. Example: `BRANCH_Data-Wizards`.
4. Work on this branch in the fork, commit the application source, test outputs, README and the final PDF report, and push before the deadline specified by the organizer.
5. The reviewers will inspect the team fork and its correct branch directly. Do not push to the central repository.

```powershell
git clone https://github.com/<YOUR-ACCOUNT>/HackShield-Graduate-Hackathon-2026-Data-AI-Challenge.git
cd HackShield-Graduate-Hackathon-2026-Data-AI-Challenge
git switch -c BRANCH_<YOUR-REGISTERED-SQUAD-NAME>
# copy implementation into this local clone
git add .
git commit -m "VeriClaim implementation and report"
git push -u origin BRANCH_<YOUR-REGISTERED-SQUAD-NAME>
```

Replace all placeholders; ensure the branch name uses the same squad name as at registration.
Do not include `.env`, API credentials, real private claim data, or unauthorized datasets.

**Deadline from email:** December 11, 2026 at midnight. The source email does not clarify the time zone or whether midnight is the beginning or end of December 11. Resolve the ambiguity with organizers; submit early.
