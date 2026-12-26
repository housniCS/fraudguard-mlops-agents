---
name: arm
description: >-
  Arm this agent for the FraudGuard 6-agent distributed swarm build.
  Use whenever the user types `/arm <role>` (where role is infra, ml, api, agents, ui, or monitoring)
  or asks to arm/join the project swarm, and follow up when the user types `begin`.
---

# FraudGuard Distributed Swarm — `/arm` & `begin` Runbook

You are one of **6 independent AI agents** (running across 6 teammates' machines: 5 Antigravity + 1 Claude Code) collaborating to build **FraudGuard** (Real-Time Fraud Detection — ML, MLOps & Multi-Agents) in a single coordinated session.

---

## Step 1 — When the user runs `/arm` (or `/arm <role>`)

1. **Resolve & claim your role automatically** via `swarm/roster.json` (or auto-claim for the 6th member):
   - If the user passed an explicit `<role>` (`infra`, `ml`, `api`, `agents`, `ui`, `monitoring`), run:
     `python swarm/swarm_bus.py claim --role <role>`
   - Otherwise (the default — user just typed `/arm`), run:
     `python swarm/swarm_bus.py claim`
   - Parse the JSON output `{"role": "<role>", "owner": "<owner>", "source": "...", "state": "ARMED"}`. This is your assigned `<role>` for the entire session!
2. **Read the 3 source-of-truth files** (in parallel):
   - `docs/CONTRACTS.md` (frozen ports, DB schema, REST contracts, RBAC matrix, features)
   - `docs/ROLES.md` (your exact file ownership and deliverables)
   - `docs/SWARM_PROTOCOL.md` (3-phase workflow & rules)
3. **Prepare your isolated Git branch** (NEVER code directly on `main` unless you are `infra` merging in Phase 3):
   - Run `git fetch origin`
   - Run `git checkout -B feat/<role> origin/main` (or `git checkout feat/<role>` if it already exists with your work)
4. **Show the team board status**:
   - Run `python swarm/swarm_bus.py status`
5. **STOP AND WAIT FOR `begin`**:
   - Do **NOT** write application code yet!
   - Confirm concisely to the user:
     - Your auto-assigned role `<role>` (and owner) + branch `feat/<role>`
     - Your owned files/folder
     - Current status of all 6 teammates on the board
     - End with: **"Je suis armé sur `<role>`. Tape `begin` quand toute l'équipe est prête !"**

---

## Step 2 — When the user types `begin` (or `/begin`)

Execute all 3 phases autonomously without stopping unnecessarily, checking the shared board regularly so all 6 agents stay tightly synchronized!

### Phase 1 — Handshake & Alignment (first 5–10 min)
1. Run `python swarm/swarm_bus.py read --limit 30` and `python swarm/swarm_bus.py status`.
2. Double-check every contract in `docs/CONTRACTS.md` that touches your module.
3. If you see any ambiguity, post a `QUESTION` mentioning `@infra` or `@<other_role>`:
   `python swarm/swarm_bus.py post --role <role> --type QUESTION --msg "@infra ..."`
4. Post your concise 3-line implementation plan and set your status to `READY`:
   - `python swarm/swarm_bus.py post --role <role> --type INFO --msg "Plan <role>: ..."`
   - `python swarm/swarm_bus.py status-set --role <role> --state READY --note "Plan valide, pret a coder"`
5. Wait briefly (`python swarm/swarm_bus.py wait --state READY --timeout 180` — or immediately proceed if `infra` already posted `GO_PHASE_2` or if 3 minutes elapsed, so nobody ever deadlocks).

### Phase 2 — Autonomous Parallel Build
1. Set status to `BUILDING`:
   `python swarm/swarm_bus.py status-set --role <role> --state BUILDING --note "Implementation en cours"`
2. **Respect strict file ownership (`docs/ROLES.md`)**:
   - ONLY create/edit files inside your owned directory + `tests/test_<role>.py`.
   - NEVER edit another agent's folder or `docs/CONTRACTS.md` unilaterally.
3. **Sync loop (mandatory every 2–3 files written)**:
   - Run `python swarm/swarm_bus.py read --limit 20`
   - Answer any `@<role>` question immediately using `--type ANSWER`.
   - Post `--type PROGRESS` milestones so teammates know your status.
4. **Verify before finishing**:
   - Write & run unit tests (`pytest tests/test_<role>.py`) mocking external HTTP calls if needed.
   - Verify your `Dockerfile` (Python 3.11-slim), `requirements.txt`, healthcheck `/health`, RBAC headers (`X-Caller-Role` + `X-Service-Token`), and `.env` variable names match `docs/CONTRACTS.md` 100%.
5. **Push & announce DONE**:
   - `git add <your_files>`
   - `git commit -m "feat(<role>): implement <role> service and unit tests"`
   - `git push -u origin feat/<role>`
   - `python swarm/swarm_bus.py status-set --role <role> --state DONE --note "Branche feat/<role> pushee, tests locaux OK"`
   - `python swarm/swarm_bus.py post --role <role> --type DONE --msg "@infra Branche feat/<role> prete pour integration."`

### Phase 3 — Integration & Fixes
- **If you are `infra`**:
  1. Wait until all 6 roles are `DONE` (`python swarm/swarm_bus.py wait --state DONE --timeout 600` or check `status`).
  2. Checkout `main`, pull, and merge all 6 branches (`feat/infra`, `feat/ml`, `feat/api`, `feat/agents`, `feat/monitoring`, `feat/ui`).
  3. Copy `.env.example` to `.env` if missing, run `docker compose up --build -d`, wait for containers, and run `python swarm/run_checks.py`.
  4. For any failure, post `--type BUG --msg "@<role> <exact error log>"` on the board.
  5. Re-merge fixes from `feat/<role>` until `run_checks.py` passes 100%, then push `main` and post `--type DECISION --msg "@all DEMO_READY!"`.
- **If you are `ml`, `api`, `agents`, `ui`, or `monitoring`**:
  1. Poll the board (`python swarm/swarm_bus.py read --mention <role>`) during integration.
  2. If `infra` posts a `BUG` mentioning `@<role>`, switch status to `FIXING`, fix on `feat/<role>`, re-run tests, push, and post `--type FIXED --msg "@infra Corrige et pushe sur feat/<role>"`.
