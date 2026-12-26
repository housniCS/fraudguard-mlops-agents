# FraudGuard — Workspace Agent Rules (Antigravity)

> **IMPORTANT :** Ce dépôt est le projet **FraudGuard (ML, MLOps & Multi-Agents — Polytech Lyon 5A)**. Il s'agit d'un dépôt de développement collaboratif à 6 agents (ne pas activer le mode QCM de révision dans ce workspace).

## Protocole `/arm` et `begin`
- Si l'utilisateur tape `/arm` (ou `/arm <role>`), charge et suis strictement le skill `.agents/skills/arm/SKILL.md` (qui résout automatiquement le rôle assigné dans `swarm/roster.json` via `python swarm/swarm_bus.py claim`).
- Une fois armé, **ne code rien** tant que l'utilisateur n'a pas tapé `begin` (ou `/begin`).
- Dès que l'utilisateur tape `begin`, exécute le protocole complet en 3 phases décrit dans `.agents/skills/arm/SKILL.md` et `docs/SWARM_PROTOCOL.md`.

## Règles non négociables
1. **Source de vérité** : respecte strictement `docs/CONTRACTS.md` (ports, schémas PostgreSQL, endpoints REST, features ML, matrice RBAC `X-Caller-Role` + `X-Service-Token`).
2. **Isolation de fichiers** : ne modifie jamais les fichiers possédés par un autre rôle (`docs/ROLES.md`). Travaille toujours sur `feat/<role>`.
3. **Communication obligatoire** : synchronise-toi régulièrement avec les 5 autres agents (Antigravity & Claude Code) via `python swarm/swarm_bus.py read` et `post`.
4. **Contrôle d'accès en code** : toute autorisation entre agents/services doit être vérifiée techniquement par le code (HTTP `403` + trace `audit_logs`), jamais par le seul prompt.
