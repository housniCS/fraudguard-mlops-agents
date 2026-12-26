# FraudGuard — Répartition des 6 Agents (`ROLES.md`)

Chaque membre de l'équipe contrôle **1 agent IA** (Antigravity ou Claude Code) sur **sa propre branche Git (`feat/<role>`)** et **son propre périmètre de fichiers**.

> **Règle zéro-conflit :** un agent ne modifie JAMAIS les fichiers d'un autre rôle. S'il a besoin d'une modification ailleurs, il poste un message `@<role>` sur le Swarm Board via `python swarm/swarm_bus.py post`.

---

## 1. `infra` — Coordinateur, Docker Compose, Postgres & Intégration
- **Branche Git :** `feat/infra` (et seul autorisé à merger sur `main` en Phase 3)
- **Fichiers possédés :**
  - `docker-compose.yml`
  - `infra/init.sql` (schéma exact de `docs/CONTRACTS.md`)
  - `infra/shared_auth.py` (module léger réutilisable pour vérification RBAC `X-Caller-Role` + `X-Service-Token`)
  - `infra/wait_for_services.py`
  - `tests/test_e2e_integration.py`
- **Responsabilités :**
  1. Créer `infra/init.sql`, `docker-compose.yml` (avec healthchecks, réseau commun, volume `/shared`, services `postgres`, `mlflow`, `ml`, `api`, `agents`, `monitoring`, `ui`).
  2. Superviser le Swarm Board : arbitrer les questions techniques, valider les `DECISION`, suivre le tableau de statut des 6 agents.
  3. En Phase 3, merger les 6 branches `feat/*` dans `main`, lancer `docker compose up --build`, exécuter le test end-to-end et router les bugs aux rôles concernés.

---

## 2. `ml` — Données PaySim, Modélisation LightGBM/RF, MLflow & Réentraînement
- **Branche Git :** `feat/ml`
- **Fichiers possédés :** `ml/` (`Dockerfile`, `requirements.txt`, `app.py`, `data.py`, `features.py`, `train.py`, `retrain.py`) + `tests/test_ml.py`
- **Responsabilités :**
  1. `ml/data.py` : charge `paysim.csv` si présent, sinon génère de façon déterministe (`seed=42`) un jeu PaySim réaliste (30 000 transactions) découpé chronologiquement en `train_batch.csv`, `stream_normal.csv`, `stream_drift.csv` (avec vraie dérive de distribution & nouveau pattern de fraude).
  2. `ml/features.py` : calcul des 12 features figées dans `CONTRACTS.md` (sans data leakage).
  3. `ml/train.py` : compare LightGBM vs RandomForest sur validation temporelle, log dans MLflow (`FraudGuardModel`) + sauvegarde `/shared/models/v1/model.joblib`.
  4. `ml/retrain.py` : construit un dataset versionné avec les nouveaux retours humains (`transactions_log` où `true_label IS NOT NULL`), entraîne un candidat (`v2`, `v3`...), **évalue le modèle actif ET le candidat sur le MÊME jeu de test temporel exclu de l'entraînement**, enregistre dans MLflow (sans déployer !) et renvoie la comparaison complète.
  5. `ml/app.py` : service FastAPI sur port `8003` avec contrôle RBAC strict (`manager` seul autorisé sur `/train` et `/retrain`, HTTP `403` sinon).

---

## 3. `api` — FastAPI Scoring Temps Réel, Persistance & Déploiement/Rollback
- **Branche Git :** `feat/api`
- **Fichiers possédés :** `api/` (`Dockerfile`, `requirements.txt`, `main.py`, `db.py`, `model_loader.py`, `rbac.py`, `schemas.py`) + `tests/test_api.py`
- **Responsabilités :**
  1. `POST /predict` : calcule les 12 features, score avec le modèle actif, mesure `latency_ms`, insère dans `transactions_log`. Si `fraud_score >= FRAUD_BLOCK_THRESHOLD`, appelle `POST agents:8001/manager/event` (`SUSPICIOUS_TRANSACTION`).
  2. `GET /alerts`, `POST /feedback` (met à jour `agent_alerts` + `transactions_log.true_label` et notifie `agents:8001/manager/event`), `GET /traces`, `GET /audit`, `POST /audit`.
  3. `GET /models/status`, `POST /models/deploy`, `POST /models/rollback` : chargement dynamique du modèle sans redémarrer l'API, conservation de `previous_version`, **RBAC strict en code** (`manager` uniquement $\rightarrow$ `403` pour tout autre rôle + trace dans `audit_logs`).
  4. Initialisation résiliente au démarrage (attend que `v1` soit dispo ou utilise un fallback propre si appelé avant entraînement).

---

## 4. `agents` — Système Multi-Agents LangGraph, LLM & Sécurité (PolicyGuard)
- **Branche Git :** `feat/agents`
- **Fichiers possédés :** `agents/` (`Dockerfile`, `requirements.txt`, `main.py`, `graph.py`, `manager.py`, `analyst.py`, `hitl.py`, `policy_guard.py`, `llm_client.py`) + `tests/test_agents.py`
- **Responsabilités :**
  1. **Graphe LangGraph en étoile** : seul le **Manager** route vers `analyst`, `hitl` ou les services techniques (`ml`, `api`, `monitoring`). Zéro appel direct entre agents spécialistes.
  2. **`policy_guard.py`** : vérifie techniquement par le code les permissions de chaque outil et de chaque appel (y compris les actions du Manager : interdiction de déployer si `candidate_f1 < active_f1 + MIN_F1_IMPROVEMENT` ou si `eval_samples` insuffisant). Journalise chaque décision dans `audit_logs`.
  3. **`analyst.py` (LLM)** : reçoit uniquement le dossier de la transaction suspecte (pas d'accès DB/deploy), génère une explication claire en français (ex. *"Montant inhabituel de 18 500 € à 3h du matin depuis un nouvel appareil..."*), un niveau de risque et une action recommandée.
  4. **`hitl.py` (LLM)** : prépare la fiche de validation opérateur et analyse le commentaire humain (`CONFIRMED_FRAUD` / `FALSE_POSITIVE`) pour en extraire un motif structuré.
  5. **`llm_client.py`** : supporte Gemini / Groq / OpenAI via `.env` + **fallback français structuré** automatique si aucune clé API n'est fournie (garantit 0 crash en démo).
  6. Endpoints `POST /manager/event`, `GET /manager/policies`, `POST /security/test-unauthorized` sur port `8001`.

---

## 5. `ui` — Interface Streamlit (HITL, Audit, Modèles) & Simulateur de Flux
- **Branche Git :** `feat/ui`
- **Fichiers possédés :** `ui/` (`Dockerfile`, `requirements.txt`, `app.py`, `simulator.py`, `api_client.py`) + `tests/test_ui.py`
- **Responsabilités :**
  1. **`ui/app.py` (Streamlit port `8501`)** organisé en 4 onglets propres et visuels pour la démo devant le prof :
     - **Flux & Simulateur Live** : boutons pour lancer un lot de transactions normales (`stream_normal.csv`) ou dérivées (`stream_drift.csv`), jauge en direct, KPIs (volume, taux de blocage, latence moyenne, modèle actif).
     - **Alertes & Validation Humaine (HITL)** : file des alertes `PENDING` avec score, features anormales, **explication LLM en français**, champ commentaire, boutons **« Fraude confirmée »** et **« Faux positif »**.
     - **Monitoring & Évolution Modèle** : bouton « Lancer analyse Evidently », affichage du statut de dérive, rapport HTML Evidently intégré, historique des versions MLflow (`model_registry_events` incluant les candidats refusés et leur motif), bouton **Rollback**.
     - **Gouvernance & Sécurité Agents** : affichage des logs `audit_logs`, matrice RBAC, et bouton démo **« Tester un accès non autorisé (403) »** pour montrer au prof l'isolation technique en direct !
  2. **`ui/simulator.py`** : script réutilisable (appelable depuis Streamlit ou CLI) qui rejoue `stream_normal.csv` ou `stream_drift.csv` vers `POST api:8000/predict` à vitesse réglable.

---

## 6. `monitoring` — Evidently (Dérive, Qualité, Perf, Latence) & Alerting
- **Branche Git :** `feat/monitoring`
- **Fichiers possédés :** `monitoring/` (`Dockerfile`, `requirements.txt`, `main.py`, `drift.py`, `metrics.py`) + `tests/test_monitoring.py`
- **Responsabilités :**
  1. Lit les traces **en lecture seule** via `GET api:8000/traces` (avec header `X-Caller-Role: monitoring`).
  2. Calcule avec **Evidently** (et fallback scipy/KS si besoin pour robustesse de version) :
     - **Qualité des données** (taux de valeurs manquantes, types invalides),
     - **Dérive des données** (`drift_share`, liste des features dérivantes vs `train_batch.csv`),
     - **Performances ML** sur les transactions ayant un `true_label` (`current_f1`, précision, rappel),
     - **Fonctionnement technique** (`avg_latency_ms`, `error_rate`).
  3. Génère le rapport HTML `/shared/reports/latest_drift_report.html` et enregistre la synthèse dans `monitoring_reports`.
  4. Si `drift_detected` ou dégradation de performance : notifie `POST agents:8001/manager/event` (`DRIFT_ALERT`) — **n'appelle jamais `ml` ni `api/models/deploy`**.
  5. Expose `POST /monitoring/run`, `GET /monitoring/latest`, `GET /monitoring/report/html` sur port `8002`.
