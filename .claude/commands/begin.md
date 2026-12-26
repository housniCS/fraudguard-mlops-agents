# `/begin` — Start Coordinated 6-Agent Build

You are already armed with your role (`feat/<role>`). Execute the full 3-phase protocol in `docs/SWARM_PROTOCOL.md` and `.agents/skills/arm/SKILL.md` autonomously:

1. **Phase 1 (Handshake)**:
   - Run `python swarm/swarm_bus.py read --limit 30` and `python swarm/swarm_bus.py status`.
   - Post your 3-line plan (`--type INFO`) and set status to `READY`.
   - Answer/resolve any contract questions with `@infra` or teammates.
   - Wait briefly (`python swarm/swarm_bus.py wait --state READY --timeout 180`), then move to Phase 2.
2. **Phase 2 (Parallel Build)**:
   - Set status to `BUILDING`.
   - Build ONLY your owned files (`docs/ROLES.md`), strictly matching `docs/CONTRACTS.md`.
   - Every 2–3 files, run `python swarm/swarm_bus.py read --limit 20` and reply to any `@<role>` mentions.
   - Run your unit tests (`pytest tests/test_<role>.py`), commit and push `feat/<role>`, set status to `DONE`, and notify `@infra`.
3. **Phase 3 (Integration)**:
   - If `infra`: merge all 6 `feat/*` branches into `main`, run `docker compose up --build -d` and `python swarm/run_checks.py`, dispatch `BUG` messages on the board until all checks pass, then post `DEMO_READY`.
   - If specialist (`ml`, `api`, `agents`, `ui`, `monitoring`): check `python swarm/swarm_bus.py read --mention <role>` for any `BUG` reported by `infra`, fix, push, and reply `FIXED`.
