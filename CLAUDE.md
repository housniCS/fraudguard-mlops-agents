# FraudGuard — Workspace Agent Rules (Claude Code)

Ce dépôt héberge le projet **FraudGuard (Détection de fraude bancaire temps réel — ML, MLOps & Multi-Agents, Polytech Lyon 5A)**, construit en parallèle par **6 agents IA** (5 Antigravity + 1 Claude Code) synchronisés via GitHub.

## Commandes d'équipe
- **`/arm <role>`** (`infra` | `ml` | `api` | `agents` | `ui` | `monitoring`) : charge le rôle, bascule sur `feat/<role>`, se connecte au board central (`python swarm/swarm_bus.py init --role <role>`), passe en statut `ARMED` et attend `begin`.
- **`begin` (ou `/begin`)** : démarre les 3 phases du build coordonné (Handshake $\rightarrow$ Build parallèle isolé $\rightarrow$ Intégration & Smoke Tests) en suivant `docs/SWARM_PROTOCOL.md` et `.agents/skills/arm/SKILL.md`.

## Règles non négociables
1. **Source de vérité** : respecte à la lettre `docs/CONTRACTS.md` (ports, schéma Postgres, endpoints REST, features, matrice RBAC `X-Caller-Role` + `X-Service-Token`).
2. **Isolation de fichiers** : modifie uniquement ton périmètre dans `docs/ROLES.md` et travaille sur `feat/<role>`.
3. **Bus central** : utilise `python swarm/swarm_bus.py read/post/status/status-set` pour communiquer avec les 5 autres agents sur les autres machines.
4. **Sécurité en code** : aucun appel direct entre agents spécialistes ; tout passe par le Manager avec vérifications RBAC en code (`403 Forbidden` + `audit_logs`).
