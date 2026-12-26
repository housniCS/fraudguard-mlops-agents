# FraudGuard — Détection de Fraude Bancaire Temps Réel (ML, MLOps & Agents IA)

Projet **Machine Learning & MLOps (5A Big Data — Polytech Lyon)** conçu pour être **buildé en one-shot par 6 coéquipiers / 6 agents IA en parallèle** (Antigravity + Claude Code) via un bus de communication centralisé sur GitHub.

📄 **Cahier des charges & Architecture complète :** [`docs/Projet_FraudGuard_MLOps_Agents.pdf`](docs/Projet_FraudGuard_MLOps_Agents.pdf)  
📐 **Contrats d'interface figés :** [`docs/CONTRACTS.md`](docs/CONTRACTS.md)  
👥 **Répartition des 6 rôles :** [`docs/ROLES.md`](docs/ROLES.md)  
🤝 **Protocole Multi-Agents :** [`docs/SWARM_PROTOCOL.md`](docs/SWARM_PROTOCOL.md)

---

## Démarrage rapide le jour J (Session en salle)

### 0. Prérequis (1 minute par personne)
```bash
git clone https://github.com/housniCS/fraudguard-mlops-agents.git
cd fraudguard-mlops-agents
cp .env.example .env
```
*(Chacun ouvre le dossier dans **Antigravity** ou **Claude Code**.)*

### 1. S'armer automatiquement (`/arm`)
Les rôles sont **pré-attribués** dans [`swarm/roster.json`](swarm/roster.json) ! Chaque membre ouvre le dossier dans **Antigravity** ou **Claude Code** et tape simplement **`/arm`** (sans argument) :

| Membre (GitHub) | Rôle auto-attribué | Périmètre |
| --- | --- | --- |
| `housniCS` | `infra` | Coordinateur, `docker-compose.yml`, Postgres `init.sql`, merges & tests E2E |
| `Alex7896` | `ml` | Données PaySim + dérive, LightGBM/RF, MLflow, réentraînement & comparaison |
| `andre-dac` | `api` | FastAPI scoring temps réel, persistance, feedback, deploy/rollback + RBAC |
| `Majriche` | `agents` | LangGraph : Manager central, Analyste LLM, HITL + PolicyGuard en code |
| `quentintintind` | `ui` | Streamlit (flux live, alertes HITL, monitoring, audit RBAC) + simulateur |
| *(6e membre — auto-claim)* | `monitoring` | Evidently (dérive, qualité, perf ML, latence/erreurs) + alertes au Manager |

*(Un membre peut toujours forcer un rôle avec `/arm <role>` si besoin.)*
Chaque agent détecte son rôle, se met sur `feat/<role>`, se connecte au board GitHub (`swarm-board`), s'affiche **`ARMED`** et attend.

### 2. Top départ synchronisé (`begin`)
Quand les 6 agents affichent `ARMED` (vérifiable avec `python swarm/swarm_bus.py status`), **tout le monde tape en même temps** :

```text
begin
```

Les 6 agents vont alors :
1. **S'aligner (Phase 1)** via le bus central (`swarm/swarm_bus.py`),
2. **Coder en parallèle sans conflit (Phase 2)** chacun dans son dossier/branche, tout en répondant aux questions `@role` sur le board,
3. **Tout intégrer et valider (Phase 3)** via `docker compose up --build` et `python swarm/run_checks.py`.

---

## Commandes utiles du Swarm Board (pour suivre en direct)

```bash
# Voir l'état en direct des 6 agents
python swarm/swarm_bus.py status

# Lire les échanges entre agents
python swarm/swarm_bus.py read --limit 40

# Générer un résumé Markdown lisible
python swarm/swarm_bus.py export
```

---

## Lancer la démo une fois buildée

```bash
docker compose up --build -d
python swarm/run_checks.py
```
- **Interface Streamlit (Démo live)** : http://localhost:8501
- **Swagger FastAPI** : http://localhost:8000/docs
- **MLflow Tracking & Registry** : http://localhost:5000
