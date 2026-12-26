# FraudGuard — Point d'Avancement & Reprise (`STATUS.md`)

> **Dernière mise à jour :** 26 décembre 2026  
> **Dépôt GitHub :** https://github.com/housniCS/fraudguard-mlops-agents (`main` + `swarm-board`)  
> **Objectif :** Démarrer le projet ML, MLOps & Multi-Agents (Polytech Lyon 5A) et le construire en une session de 4h à **6 étudiants / 6 agents IA** (5 Antigravity + 1 Claude Code).

---

## 1. Ce qui est DÉJÀ fait et vérifié ✅

- **Cohérence vérifiée** avec le sujet du prof ([`Projet_ML_MLOps_Agents (1).pdf`](Projet_ML_MLOps_Agents%20(1).pdf)) :
  - Séparation stricte des 3 agents LLM (`Manager`, `Analyste Fraude`, `HITL`) et des 4 services techniques (`Données`, `Modélisation`, `Monitoring`, `Déploiement`).
  - Topologie en étoile (aucun appel direct entre agents spécialistes) + **contrôles RBAC vérifiés par le code** (`X-Caller-Role` + `X-Service-Token`, HTTP `403` + `audit_logs`).
  - Évaluation temporelle sans *data leakage*, comparaison candidat vs actif sur le même jeu de test exclu, motif de refus archivé et rollback.
- **PDF de cadrage généré (4 pages, vérifié visuellement)** : [`docs/Projet_FraudGuard_MLOps_Agents.pdf`](docs/Projet_FraudGuard_MLOps_Agents.pdf).
- **Contrats et documentation d'équipe figés** :
  - [`docs/CONTRACTS.md`](docs/CONTRACTS.md) — ports, 12 features PaySim, schéma PostgreSQL, endpoints REST, matrice RBAC.
  - [`docs/ROLES.md`](docs/ROLES.md) — périmètre de fichiers et branche `feat/<role>` par agent (zéro conflit Git).
  - [`docs/SWARM_PROTOCOL.md`](docs/SWARM_PROTOCOL.md) — protocole en 3 phases (Handshake $\rightarrow$ Build parallèle $\rightarrow$ Intégration).
  - [`.env.example`](.env.example) — variables partagées (Postgres, MLflow, LLM Gemini/Groq + fallback FR, tokens RBAC).
- **Bus de communication inter-machines opérationnel et testé sur GitHub** :
  - [`swarm/swarm_bus.py`](swarm/swarm_bus.py) — Python stdlib uniquement, synchronisé via la branche dédiée `swarm-board` (clonée dans `.swarm-board/`, sans jamais toucher à `feat/<role>`).
  - [`swarm/run_checks.py`](swarm/run_checks.py) — script de vérification end-to-end (Phase 3).
- **Commandes `/arm` et `begin` prêtes pour les deux outils** :
  - **Antigravity (5 postes) :** [`.agents/skills/arm/SKILL.md`](.agents/skills/arm/SKILL.md) + [`AGENTS.md`](AGENTS.md)
  - **Claude Code (1 poste) :** [`.claude/commands/arm.md`](.claude/commands/arm.md) + [`.claude/commands/begin.md`](.claude/commands/begin.md) + [`CLAUDE.md`](CLAUDE.md)
- **Repo GitHub créé et pushé** sous `housniCS/fraudguard-mlops-agents` (`main` + `swarm-board`).

---

## 2. Attribution des rôles (CONFIGURÉE ✅) & Ce qu'il reste à faire ⏳

### A. Roster d'équipe (`swarm/roster.json`) + Auto-`/arm` opérationnel ✅
Chacun tape simplement **`/arm`** (sans argument) puis **`begin`** :

| Membre (GitHub) | Rôle assigné | Raison du choix | Invité sur GitHub |
| --- | --- | --- | --- |
| `housniCS` | **`infra`** | Propriétaire du repo, coordination Docker Compose, Postgres, merges & E2E | Owner |
| `Alex7896` | **`ml`** | Expérience ML en commun (`TP_1_ML_2311`) — PaySim, LightGBM/RF, MLflow | Invité (`push`) |
| `andre-dac` | **`api`** | FastAPI scoring temps réel, DB logging, feedback, deploy/rollback + RBAC | Invité (`push`) |
| `Majriche` | **`agents`** | Expérience Multi-Agents (`SMA_projet`) — LangGraph Manager, Analyste LLM, HITL, PolicyGuard | Invité (`push`) |
| `quentintintind` | **`ui`** | Dashboard Streamlit 4 onglets (HITL, Audit, Monitoring) + simulateur de flux | Invité (`push`) |
| *(6e membre — TBD)* | **`monitoring`** | Auto-attribué au `/arm` via `claim` (ou ajout de son pseudo dès réception) — Evidently | En attente du pseudo |

### B. Ce qu'il reste à faire dès que le 6e membre donne son pseudo ⏳
1. Ajouter son pseudo GitHub dans `swarm/roster.json` (`"<PSEUDO>": "monitoring"`) et l'inviter sur GitHub :
   ```bash
   gh api -X PUT repos/housniCS/fraudguard-mlops-agents/collaborators/<PSEUDO> -f permission=push
   ```
2. *(Optionnel)* Mettre 1 clé gratuite **Gemini API** (`GEMINI_API_KEY`) ou **Groq** (`GROQ_API_KEY`) dans `.env` sur la machine de démo (sinon fallback FR automatique).
3. *(Optionnel)* Passer le repo en privé si souhaité : `gh repo edit housniCS/fraudguard-mlops-agents --visibility private`.

---

## 3. Comment reprendre la conversation sans rien perdre

Quand le 6e membre te donne son pseudo GitHub, dis simplement à l'agent :

> *"Lis `STATUS.md`. Le 6e membre est `<PSEUDO>`. Ajoute-le sur le rôle `monitoring` dans `swarm/roster.json`, invite-le sur GitHub et push."*

---

## 4. Rappel du déroulé le jour J (4h en salle)

1. Chacun clone : `git clone https://github.com/housniCS/fraudguard-mlops-agents.git`
2. Chacun ouvre le dossier dans Antigravity (ou Claude Code) et tape **`/arm`** (ou `/arm <role>`).
3. Vérification que les 6 sont `ARMED` : `python swarm/swarm_bus.py status`
4. Tous ensemble : **`begin`**
5. Fin de Phase 3 : `docker compose up --build -d` puis `python swarm/run_checks.py` $\rightarrow$ démo prête sur `http://localhost:8501`.
