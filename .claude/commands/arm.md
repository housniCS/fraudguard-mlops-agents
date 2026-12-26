# `/arm` — FraudGuard 6-Agent Distributed Swarm

Role requested: `$ARGUMENTS`

Follow this exact procedure immediately:

1. Validate the role argument (`$ARGUMENTS`) is one of: `infra`, `ml`, `api`, `agents`, `ui`, `monitoring`.
   - If empty or invalid, ask the user which of the 6 roles they are taking and stop.
2. Read in parallel:
   - `docs/CONTRACTS.md`
   - `docs/ROLES.md`
   - `docs/SWARM_PROTOCOL.md`
3. Prepare your dedicated Git branch:
   - `git fetch origin`
   - `git checkout -B feat/<role> origin/main` (or `git checkout feat/<role>` if continuing existing work)
4. Connect to the shared Swarm Board:
   - `python swarm/swarm_bus.py init --role <role>`
   - `python swarm/swarm_bus.py status-set --role <role> --state ARMED --note "Arme (Claude Code) et pret pour begin"`
   - `python swarm/swarm_bus.py status`
5. **STOP HERE — DO NOT CODE YET.**
   Summarize your assigned role, branch `feat/<role>`, owned files, and current swarm board status, then say:
   **"Je suis armé. Tape `begin` quand toute l'équipe est prête !"**
