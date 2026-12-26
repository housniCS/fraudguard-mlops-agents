#!/usr/bin/env python3
"""
FraudGuard Multi-Agent Swarm Communication Bus (Zero-Dependency Python Stdlib)
==============================================================================
Synchronizes 6 independent AI agents across 6 machines (Antigravity & Claude Code)
using an isolated clone of the dedicated `swarm-board` Git branch in `.swarm-board/`.

- Never touches your main repo working tree or `feat/<role>` branch.
- Zero merge conflicts: each message is an append-only unique file, each status is per-role.
- Auto-role resolution via `swarm/roster.json` + atomic `claim` fallback for unassigned members.
- Automatic retry with rebase on concurrent pushes.

Usage:
  python swarm/swarm_bus.py claim [--role <role>] [--dry-run]
  python swarm/swarm_bus.py init --role <role>
  python swarm/swarm_bus.py status
  python swarm/swarm_bus.py status-set --role <role> --state READY --note "Plan ok"
  python swarm/swarm_bus.py post --role <role> --type QUESTION --msg "@infra port mlflow?"
  python swarm/swarm_bus.py read --limit 30
  python swarm/swarm_bus.py read --mention api
  python swarm/swarm_bus.py wait --state READY --timeout 300
  python swarm/swarm_bus.py export
"""

from __future__ import annotations

import argparse
import json
import random
import re
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

VALID_ROLES = ("infra", "ml", "api", "agents", "ui", "monitoring")
VALID_STATES = ("PENDING", "ARMED", "READY", "BUILDING", "BLOCKED", "FIXING", "DONE")
VALID_TYPES = ("INFO", "QUESTION", "ANSWER", "DECISION", "PROGRESS", "BLOCKER", "BUG", "FIXED", "DONE")
BOARD_BRANCH = "swarm-board"


def run_cmd(cmd: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=check,
    )


def run_git(args: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess:
    return run_cmd(["git", *args], cwd=cwd, check=check)


def get_repo_root() -> Path:
    res = run_git(["rev-parse", "--show-toplevel"], cwd=Path.cwd(), check=True)
    return Path(res.stdout.strip())


def get_origin_url(repo_root: Path) -> str:
    res = run_git(["remote", "get-url", "origin"], cwd=repo_root, check=False)
    if res.returncode != 0 or not res.stdout.strip():
        raise RuntimeError(
            "Aucun remote 'origin' trouve. Verifiez que le repo est clone depuis GitHub."
        )
    return res.stdout.strip()


def get_board_dir(repo_root: Path) -> Path:
    return repo_root / ".swarm-board"


def load_roster(repo_root: Path) -> dict:
    roster_path = repo_root / "swarm" / "roster.json"
    if not roster_path.exists():
        return {"assignments": {}, "unassigned_roles": list(VALID_ROLES)}
    return json.loads(roster_path.read_text(encoding="utf-8"))


def detect_user_identities(repo_root: Path) -> list[str]:
    """Return candidate identifiers for the current teammate (GitHub login, git name, noreply handle)."""
    candidates: list[str] = []

    # 1. GitHub CLI login (most reliable when gh is installed)
    try:
        res = run_cmd(["gh", "api", "user", "--jq", ".login"], cwd=repo_root, check=False)
        if res.returncode == 0 and res.stdout.strip():
            candidates.append(res.stdout.strip())
    except FileNotFoundError:
        pass

    # 2. Git email (supports GitHub noreply: 12345+username@users.noreply.github.com)
    email = run_git(["config", "user.email"], cwd=repo_root, check=False).stdout.strip()
    if email:
        m = re.match(r"^(?:\d+\+)?([^@]+)@users\.noreply\.github\.com$", email, re.IGNORECASE)
        if m:
            candidates.append(m.group(1))
        candidates.append(email.split("@")[0])

    # 3. Git user.name
    name = run_git(["config", "user.name"], cwd=repo_root, check=False).stdout.strip()
    if name:
        candidates.append(name)

    # Deduplicate preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for c in candidates:
        k = c.strip().lower()
        if k and k not in seen:
            seen.add(k)
            unique.append(c.strip())
    return unique


def ensure_git_identity(board_dir: Path, role: str) -> None:
    name = run_git(["config", "user.name"], cwd=board_dir, check=False).stdout.strip()
    email = run_git(["config", "user.email"], cwd=board_dir, check=False).stdout.strip()
    if not name:
        run_git(["config", "user.name", f"agent-{role}"], cwd=board_dir, check=True)
    if not email:
        run_git(["config", "user.email", f"agent-{role}@fraudguard.local"], cwd=board_dir, check=True)


def ensure_board_initialized(repo_root: Path, role: str = "swarm") -> Path:
    board_dir = get_board_dir(repo_root)
    if (board_dir / ".git").exists():
        ensure_git_identity(board_dir, role)
        return board_dir

    origin_url = get_origin_url(repo_root)
    print(f"[swarm_bus] Initialisation du board depuis {origin_url} (branche {BOARD_BRANCH})...")
    res = subprocess.run(
        [
            "git",
            "clone",
            "--single-branch",
            "--branch",
            BOARD_BRANCH,
            origin_url,
            str(board_dir),
        ],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"Impossible de cloner la branche '{BOARD_BRANCH}':\n{res.stderr.strip()}"
        )
    ensure_git_identity(board_dir, role)
    (board_dir / "messages").mkdir(exist_ok=True)
    (board_dir / "status").mkdir(exist_ok=True)
    return board_dir


def pull_board(board_dir: Path) -> None:
    res = run_git(["pull", "--rebase", "origin", BOARD_BRANCH], cwd=board_dir, check=False)
    if res.returncode != 0:
        run_git(["rebase", "--abort"], cwd=board_dir, check=False)
        run_git(["fetch", "origin", BOARD_BRANCH], cwd=board_dir, check=True)
        run_git(["reset", "--hard", f"origin/{BOARD_BRANCH}"], cwd=board_dir, check=True)


def commit_and_push_with_retry(
    board_dir: Path,
    write_fn,
    commit_msg: str,
    max_retries: int = 6,
) -> None:
    for attempt in range(1, max_retries + 1):
        pull_board(board_dir)
        rel_path = write_fn(board_dir)
        run_git(["add", str(rel_path)], cwd=board_dir, check=True)

        diff = run_git(["diff", "--cached", "--quiet"], cwd=board_dir, check=False)
        if diff.returncode == 0:
            return

        run_git(["commit", "-m", commit_msg], cwd=board_dir, check=True)
        push = run_git(["push", "origin", BOARD_BRANCH], cwd=board_dir, check=False)
        if push.returncode == 0:
            return

        run_git(["reset", "--hard", "HEAD~1"], cwd=board_dir, check=False)
        delay = min(0.4 * attempt + random.uniform(0.1, 0.6), 3.0)
        time.sleep(delay)

    raise RuntimeError(
        f"Echec du push sur '{BOARD_BRANCH}' apres {max_retries} tentatives. "
        "Verifiez votre connexion reseau et vos droits push sur GitHub."
    )


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_now_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def load_statuses(board_dir: Path) -> dict[str, dict]:
    statuses: dict[str, dict] = {}
    status_dir = board_dir / "status"
    for role in VALID_ROLES:
        p = status_dir / f"{role}.json"
        if p.exists():
            try:
                statuses[role] = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                statuses[role] = {"role": role, "state": "UNKNOWN", "note": "JSON invalide", "updated_at": "-"}
        else:
            statuses[role] = {"role": role, "state": "PENDING", "note": "Non connecte", "updated_at": "-"}
    return statuses


def resolve_role_for_user(repo_root: Path, board_dir: Path, forced_role: str | None = None) -> tuple[str, str, str]:
    """Return (role, detected_identity, resolution_source)."""
    identities = detect_user_identities(repo_root)
    primary_id = identities[0] if identities else "unknown"

    if forced_role:
        return forced_role, primary_id, "explicit_arg"

    roster = load_roster(repo_root)
    assignments = roster.get("assignments", {})
    lower_map = {k.lower(): (k, v) for k, v in assignments.items()}

    for ident in identities:
        if ident.lower() in lower_map:
            canonical_user, assigned_role = lower_map[ident.lower()]
            return assigned_role, canonical_user, "roster.json"

    # Fallback: check if this user already claimed a role on the board
    pull_board(board_dir)
    statuses = load_statuses(board_dir)
    lower_idents = {i.lower() for i in identities}
    for role, st in statuses.items():
        owner = (st.get("owner") or "").lower()
        if owner and owner in lower_idents:
            return role, primary_id, "existing_board_claim"

    # Otherwise pick the first unassigned role from roster, then any PENDING role
    preferred = list(roster.get("unassigned_roles", []))
    assigned_roles = set(assignments.values())
    for r in VALID_ROLES:
        if r not in preferred and r not in assigned_roles:
            preferred.append(r)
    for r in VALID_ROLES:
        if r not in preferred:
            preferred.append(r)

    for r in preferred:
        if statuses.get(r, {}).get("state", "PENDING") == "PENDING":
            return r, primary_id, "auto_claim_free_role"

    raise RuntimeError(
        "Tous les 6 roles sont deja pris sur le board. "
        "Verifiez `python swarm/swarm_bus.py status` ou forcez `--role <role>`."
    )


def cmd_claim(args: argparse.Namespace) -> int:
    repo_root = get_repo_root()
    board_dir = ensure_board_initialized(repo_root)
    role, owner, source = resolve_role_for_user(repo_root, board_dir, forced_role=args.role)

    if args.dry_run:
        print(json.dumps({"role": role, "owner": owner, "source": source}, ensure_ascii=False))
        return 0

    note = args.note or f"Arme par {owner} ({source})"
    now = utc_now_iso()
    payload = {
        "role": role,
        "owner": owner,
        "state": "ARMED",
        "note": note,
        "updated_at": now,
    }

    def write_claim(bdir: Path) -> Path:
        status_dir = bdir / "status"
        status_dir.mkdir(exist_ok=True)
        p = status_dir / f"{role}.json"
        p.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return Path("status") / f"{role}.json"

    commit_and_push_with_retry(
        board_dir,
        write_claim,
        f"[{role}] ARMED by {owner} ({source})",
    )
    print(json.dumps({"role": role, "owner": owner, "source": source, "state": "ARMED"}, ensure_ascii=False))
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    repo_root = get_repo_root()
    board_dir = ensure_board_initialized(repo_root, role=args.role)
    pull_board(board_dir)
    print(f"[swarm_bus] Board pret dans {board_dir} pour le role '{args.role}'.")
    return 0


def cmd_status_set(args: argparse.Namespace) -> int:
    repo_root = get_repo_root()
    board_dir = ensure_board_initialized(repo_root, role=args.role)
    identities = detect_user_identities(repo_root)
    owner = identities[0] if identities else f"agent-{args.role}"
    now = utc_now_iso()
    payload = {
        "role": args.role,
        "owner": owner,
        "state": args.state,
        "note": args.note,
        "updated_at": now,
    }

    def write_status(bdir: Path) -> Path:
        status_dir = bdir / "status"
        status_dir.mkdir(exist_ok=True)
        p = status_dir / f"{args.role}.json"
        p.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return Path("status") / f"{args.role}.json"

    commit_and_push_with_retry(
        board_dir,
        write_status,
        f"[{args.role}] status -> {args.state}",
    )
    print(f"[swarm_bus] Statut '{args.role}' mis a jour -> {args.state} ({args.note})")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    repo_root = get_repo_root()
    board_dir = ensure_board_initialized(repo_root)
    pull_board(board_dir)
    statuses = load_statuses(board_dir)
    roster = load_roster(repo_root).get("assignments", {})
    role_to_roster = {role: user for user, role in roster.items()}

    print("\n=== FRAUDGUARD SWARM STATUS ===")
    print(f"{'ROLE':<12} {'OWNER':<16} {'STATE':<10} {'UPDATED (UTC)':<22} {'NOTE'}")
    print("-" * 92)
    for role in VALID_ROLES:
        s = statuses[role]
        owner = s.get("owner") or role_to_roster.get(role, "(6e membre)")
        print(f"{role:<12} {owner:<16} {s.get('state', 'PENDING'):<10} {s.get('updated_at', '-'):<22} {s.get('note', '')}")
    print()
    return 0


def cmd_post(args: argparse.Namespace) -> int:
    repo_root = get_repo_root()
    board_dir = ensure_board_initialized(repo_root, role=args.role)
    now_iso = utc_now_iso()
    msg_id = f"{utc_now_compact()}_{args.role}_{uuid.uuid4().hex[:6]}"
    mentions = [r for r in VALID_ROLES if f"@{r}" in args.msg]
    if "@all" in args.msg:
        mentions = list(VALID_ROLES)

    payload = {
        "id": msg_id,
        "timestamp": now_iso,
        "role": args.role,
        "type": args.type,
        "mentions": mentions,
        "message": args.msg,
    }

    def write_msg(bdir: Path) -> Path:
        msg_dir = bdir / "messages"
        msg_dir.mkdir(exist_ok=True)
        p = msg_dir / f"{msg_id}.json"
        p.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return Path("messages") / f"{msg_id}.json"

    short = args.msg.replace("\n", " ")[:60]
    commit_and_push_with_retry(
        board_dir,
        write_msg,
        f"[{args.role}] {args.type}: {short}",
    )
    print(f"[swarm_bus] Message poste ({msg_id})")
    return 0


def load_messages(board_dir: Path) -> list[dict]:
    msg_dir = board_dir / "messages"
    if not msg_dir.exists():
        return []
    messages = []
    for p in sorted(msg_dir.glob("*.json")):
        try:
            messages.append(json.loads(p.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    return messages


def cmd_read(args: argparse.Namespace) -> int:
    repo_root = get_repo_root()
    board_dir = ensure_board_initialized(repo_root)
    pull_board(board_dir)
    messages = load_messages(board_dir)

    if args.type:
        messages = [m for m in messages if m.get("type") == args.type]
    if args.mention:
        messages = [
            m
            for m in messages
            if args.mention in m.get("mentions", []) or f"@{args.mention}" in m.get("message", "")
        ]
    if args.limit and args.limit > 0:
        messages = messages[-args.limit :]

    print(f"\n=== SWARM BOARD MESSAGES ({len(messages)}) ===")
    if not messages:
        print("(Aucun message pour le moment)")
    for m in messages:
        ts = m.get("timestamp", "?")
        role = m.get("role", "?")
        mtype = m.get("type", "INFO")
        text = m.get("message", "")
        print(f"[{ts}] [{role:<10}] [{mtype:<8}] {text}")
    print()
    return 0


def cmd_wait(args: argparse.Namespace) -> int:
    repo_root = get_repo_root()
    board_dir = ensure_board_initialized(repo_root)
    target_roles = args.roles.split(",") if args.roles else list(VALID_ROLES)
    deadline = time.time() + args.timeout

    print(f"[swarm_bus] Attente de l'etat '{args.state}' pour {target_roles} (timeout {args.timeout}s)...")
    while True:
        pull_board(board_dir)
        statuses = load_statuses(board_dir)
        ready = [r for r in target_roles if statuses.get(r, {}).get("state") in (args.state, "BUILDING", "DONE")]
        if len(ready) == len(target_roles):
            print(f"[swarm_bus] Tous les roles cibles ont atteint '{args.state}' !")
            return 0
        if time.time() >= deadline:
            missing = [r for r in target_roles if r not in ready]
            print(f"[swarm_bus] Timeout atteint. En attente de : {missing}")
            return 0
        time.sleep(args.interval)


def cmd_export(args: argparse.Namespace) -> int:
    repo_root = get_repo_root()
    board_dir = ensure_board_initialized(repo_root)
    pull_board(board_dir)
    statuses = load_statuses(board_dir)
    messages = load_messages(board_dir)

    lines = ["# FraudGuard Swarm Board Summary", "", f"Genere le {utc_now_iso()} UTC", "", "## Statuts des 6 agents", ""]
    lines.append("| Role | Owner | Etat | Derniere MAJ | Note |")
    lines.append("| --- | --- | --- | --- | --- |")
    for role in VALID_ROLES:
        s = statuses[role]
        lines.append(
            f"| `{role}` | {s.get('owner', '-')} | **{s.get('state')}** | {s.get('updated_at')} | {s.get('note')} |"
        )
    lines.extend(["", "## Historique des echanges", ""])
    for m in messages:
        lines.append(f"- **`{m.get('timestamp')}`** `[ {m.get('role')} | {m.get('type')} ]` — {m.get('message')}")

    out = board_dir / "BOARD_SUMMARY.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[swarm_bus] Export cree : {out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="FraudGuard Swarm Communication Bus")
    sub = parser.add_subparsers(dest="command", required=True)

    p_claim = sub.add_parser("claim", help="Detecte automatiquement le role via roster.json ou prend un role libre et passe en ARMED")
    p_claim.add_argument("--role", choices=VALID_ROLES, default=None, help="Optionnel: forcer un role explicite")
    p_claim.add_argument("--note", default="")
    p_claim.add_argument("--dry-run", action="store_true", help="Resout le role sans ecrire sur le board")
    p_claim.set_defaults(func=cmd_claim)

    p_init = sub.add_parser("init", help="Initialise la connexion au board GitHub")
    p_init.add_argument("--role", choices=VALID_ROLES, required=True)
    p_init.set_defaults(func=cmd_init)

    p_status = sub.add_parser("status", help="Affiche le statut des 6 agents")
    p_status.set_defaults(func=cmd_status)

    p_sset = sub.add_parser("status-set", help="Met a jour son propre statut")
    p_sset.add_argument("--role", choices=VALID_ROLES, required=True)
    p_sset.add_argument("--state", choices=VALID_STATES, required=True)
    p_sset.add_argument("--note", default="")
    p_sset.set_defaults(func=cmd_status_set)

    p_post = sub.add_parser("post", help="Poste un message sur le board central")
    p_post.add_argument("--role", choices=VALID_ROLES, required=True)
    p_post.add_argument("--type", choices=VALID_TYPES, default="INFO")
    p_post.add_argument("--msg", required=True)
    p_post.set_defaults(func=cmd_post)

    p_read = sub.add_parser("read", help="Lit les messages du board central")
    p_read.add_argument("--limit", type=int, default=30)
    p_read.add_argument("--type", choices=VALID_TYPES, default=None)
    p_read.add_argument("--mention", choices=VALID_ROLES, default=None)
    p_read.set_defaults(func=cmd_read)

    p_wait = sub.add_parser("wait", help="Attend que les agents atteignent un etat")
    p_wait.add_argument("--state", choices=VALID_STATES, required=True)
    p_wait.add_argument("--roles", default=None, help="Liste separee par virgules (defaut: tous)")
    p_wait.add_argument("--timeout", type=int, default=300)
    p_wait.add_argument("--interval", type=int, default=10)
    p_wait.set_defaults(func=cmd_wait)

    p_exp = sub.add_parser("export", help="Exporte un resume Markdown du board")
    p_exp.set_defaults(func=cmd_export)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return args.func(args)
    except Exception as exc:
        print(f"[swarm_bus] ERREUR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
