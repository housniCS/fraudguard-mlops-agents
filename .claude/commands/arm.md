# `/arm` — FraudGuard 6-Agent Distributed Swarm

Optional role override: `$ARGUMENTS`

Follow this exact procedure immediately:

1. **Resolve & claim your assigned role automatically** (`swarm/roster.json` + auto-claim fallback for the 6th member):
   - If `$ARGUMENTS` is non-empty (`infra`, `ml`, `api`, `agents`, `ui`, or `monitoring`), run:
     `python swarm/swarm_bus.py claim --role $ARGUMENTS`
   - Otherwise (default — user just typed `/arm`), run:
     `python swarm/swarm_bus.py claim`
   - Parse the JSON output to get your `<role>` (and confirm `state == "ARMED"`).
2. Read in parallel:
   - `docs/CONTRACTS.md`
   - `docs/ROLES.md`
   - `docs/SWARM_PROTOCOL.md`
3. Prepare your dedicated Git branch:
   - `git fetch origin`
   - `git checkout -B feat/<role> origin/main` (or `git checkout feat/<role>` if continuing existing work)
4. Display the live team board:
   - `python swarm/swarm_bus.py status`
5. **STOP HERE — DO NOT CODE YET.**
   Summarize your assigned role `<role>`, branch `feat/<role>`, owned files, and current swarm board status, then say:
   **"Je suis armé sur `<role>`. Tape `begin` quand toute l'équipe est prête !"**
