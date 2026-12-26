# FraudGuard — Contrats d'Interface Figés (`CONTRACTS.md`)

> **SOURCE DE VÉRITÉ ABSOLUE.** Aucun des 6 agents ne doit modifier un nom de champ, un endpoint, un port ou un nom de table sans accord explicite sur le Swarm Board (`DECISION` validée par `infra`).

---

## 1. Architecture & Ports (`docker-compose.yml`)

| Service Docker | Port hôte / conteneur | Propriétaire | Rôle |
| --- | --- | --- | --- |
| `postgres` | `5432:5432` | `infra` | Base de données traces, alertes, audit RBAC, rapports |
| `mlflow` | `5000:5000` | `infra` | Tracking des expériences & Model Registry (`FraudGuardModel`) |
| `api` | `8000:8000` | `api` | API FastAPI de scoring temps réel, logs, feedback, déploiement/rollback |
| `agents` | `8001:8001` | `agents` | Système multi-agents LangGraph (Manager + Analyste LLM + HITL + PolicyGuard) |
| `monitoring` | `8002:8002` | `monitoring` | Service Evidently (dérive, qualité, perf, latence/erreurs) |
| `ml` | `8003:8003` | `ml` | Service Données & Modélisation (dataset PaySim, train, retrain, compare) |
| `ui` | `8501:8501` | `ui` | Dashboard Streamlit (flux live, alertes HITL, audit, monitoring, simulateur) |

**Healthcheck obligatoire sur chaque service HTTP (`api`, `agents`, `monitoring`, `ml`) :**
- `GET /health` $\rightarrow$ `200 OK` avec `{"status": "ok", "service": "<name>"}`

---

## 2. Contrôle d'Accès Technique — RBAC en Code (Slide 6 du cours)

> **Exigence clé du cours :** *"Des contrôles techniques vérifient les autorisations, y compris celles du manager. Un prompt seul ne garantit pas l'isolation."*

Chaque appel inter-services envoie **2 headers HTTP** :
- `X-Caller-Role`: un parmi `manager`, `analyst`, `hitl`, `monitoring`, `ml`, `api`, `ui`
- `X-Service-Token`: le token correspondant dans `.env` (`TOKEN_<ROLE>`)

### Matrice d'autorisations strictement vérifiée par le code (HTTP `403 Forbidden` sinon)

| Action / Endpoint | Rôle(s) autorisé(s) | Rôles explicitement refusés (`403`) |
| --- | --- | --- |
| `POST api:8000/predict` | `ui`, `api`, `manager` | — |
| `GET api:8000/traces` | `monitoring`, `manager`, `ui`, `ml` | `analyst`, `hitl` |
| `POST api:8000/feedback` | `ui`, `hitl`, `manager` | `monitoring`, `ml`, `analyst` |
| `POST api:8000/models/deploy` | **`manager` UNIQUEMENT** (après validation des critères) | `ml`, `monitoring`, `analyst`, `hitl`, `ui` |
| `POST api:8000/models/rollback` | **`manager` UNIQUEMENT** | `ml`, `monitoring`, `analyst`, `hitl` |
| `POST ml:8003/train` | **`manager` UNIQUEMENT** | `monitoring`, `analyst`, `hitl`, `ui` |
| `POST ml:8003/retrain` | **`manager` UNIQUEMENT** | `monitoring`, `analyst`, `hitl`, `ui` |
| `POST agents:8001/manager/event` | `api`, `monitoring`, `ui` | `analyst`, `hitl`, `ml` |
| `POST monitoring:8002/monitoring/run` | `manager`, `ui` | `analyst`, `hitl`, `ml` |

**Règle d'or :**
- **Aucun appel direct entre agents/services spécialistes** : `monitoring` n'appelle jamais `ml` ni `api/models/deploy`. `ml` n'appelle jamais `api/models/deploy`. Tout passe par `agents:8001/manager/event` !
- **Chaque vérification (autorisée OU refusée)** est enregistrée dans la table `audit_logs` via `POST api:8000/audit` ou insertion DB directe.

---

## 3. Schéma des Données & Features ML (PaySim + Dérive)

Les données suivent un découpage **strictement chronologique** (`step` = heure simulée) :
- **Lot 1 (`train_batch.csv`)** : `step` 1 à 200 (entraînement initial + validation temporelle)
- **Lot 2 (`stream_normal.csv`)** : `step` 201 à 260 (flux temps réel normal)
- **Lot 3 (`stream_drift.csv`)** : `step` 261 à 320 (flux avec **dérive simulée** : montants plus élevés, hausse des transactions nocturnes et nouveaux appareils, nouveau motif de fraude `CASH_OUT` fractionné)

### Objet `TransactionInput` (JSON)

```json
{
  "transaction_id": "tx_000123",
  "step": 215,
  "tx_type": "TRANSFER",
  "amount": 18500.50,
  "oldbalance_org": 20000.0,
  "newbalance_orig": 1499.50,
  "oldbalance_dest": 0.0,
  "newbalance_dest": 18500.50,
  "hour_of_day": 3,
  "is_new_device": true,
  "country_mismatch": true,
  "tx_count_last_1h": 5,
  "true_label": null
}
```

- `tx_type` ∈ `{"PAYMENT", "TRANSFER", "CASH_OUT", "DEBIT", "CASH_IN"}`
- `true_label` : optionnel (`0`, `1`, ou `null`). Utilisé uniquement en simulation/évaluation différée (jamais utilisé comme feature d'inférence !).

### Features exactes utilisées par le modèle ML (ordre figé)

1. `amount` (float)
2. `oldbalance_org` (float)
3. `newbalance_orig` (float)
4. `oldbalance_dest` (float)
5. `newbalance_dest` (float)
6. `balance_diff_orig` = `oldbalance_org - newbalance_orig - amount` (float)
7. `balance_diff_dest` = `newbalance_dest - oldbalance_dest - amount` (float)
8. `hour_of_day` (int, 0–23)
9. `is_new_device` (int, 0/1)
10. `country_mismatch` (int, 0/1)
11. `tx_count_last_1h` (int)
12. `tx_type_encoded` (int : `PAYMENT=0, TRANSFER=1, CASH_OUT=2, DEBIT=3, CASH_IN=4`)

---

## 4. Schéma PostgreSQL (`infra/init.sql`)

```sql
CREATE TABLE IF NOT EXISTS transactions_log (
    transaction_id   VARCHAR(64) PRIMARY KEY,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    step             INTEGER NOT NULL,
    tx_type          VARCHAR(20) NOT NULL,
    amount           DOUBLE PRECISION NOT NULL,
    features_json    JSONB NOT NULL,
    fraud_score      DOUBLE PRECISION NOT NULL,
    is_flagged       BOOLEAN NOT NULL,
    decision         VARCHAR(32) NOT NULL, -- 'ALLOW' | 'BLOCK_REVIEW'
    model_version    VARCHAR(64) NOT NULL,
    latency_ms       DOUBLE PRECISION NOT NULL,
    true_label       INTEGER NULL          -- 0 | 1 | NULL
);

CREATE TABLE IF NOT EXISTS agent_alerts (
    alert_id           SERIAL PRIMARY KEY,
    transaction_id     VARCHAR(64) NOT NULL REFERENCES transactions_log(transaction_id),
    created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fraud_score        DOUBLE PRECISION NOT NULL,
    risk_level         VARCHAR(16) NOT NULL, -- 'MEDIUM' | 'HIGH' | 'CRITICAL'
    llm_explanation    TEXT NOT NULL,
    recommended_action VARCHAR(64) NOT NULL,
    status             VARCHAR(32) NOT NULL DEFAULT 'PENDING', -- 'PENDING' | 'CONFIRMED_FRAUD' | 'FALSE_POSITIVE'
    human_verdict      VARCHAR(32) NULL,
    human_comment      TEXT NULL,
    resolved_at        TIMESTAMP NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    log_id        SERIAL PRIMARY KEY,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    actor         VARCHAR(32) NOT NULL,
    action        VARCHAR(64) NOT NULL,
    target        VARCHAR(64) NOT NULL,
    allowed       BOOLEAN NOT NULL,
    reason        TEXT NOT NULL,
    payload_json  JSONB NULL
);

CREATE TABLE IF NOT EXISTS model_registry_events (
    event_id          SERIAL PRIMARY KEY,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    candidate_version VARCHAR(64) NOT NULL,
    active_version    VARCHAR(64) NOT NULL,
    candidate_f1      DOUBLE PRECISION NOT NULL,
    active_f1         DOUBLE PRECISION NOT NULL,
    candidate_pr_auc  DOUBLE PRECISION NOT NULL,
    active_pr_auc     DOUBLE PRECISION NOT NULL,
    promoted          BOOLEAN NOT NULL,
    decision_reason   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS monitoring_reports (
    report_id         SERIAL PRIMARY KEY,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    drift_detected    BOOLEAN NOT NULL,
    drift_share       DOUBLE PRECISION NOT NULL,
    avg_latency_ms    DOUBLE PRECISION NOT NULL,
    error_rate        DOUBLE PRECISION NOT NULL,
    labeled_count     INTEGER NOT NULL,
    current_f1        DOUBLE PRECISION NULL,
    summary_json      JSONB NOT NULL,
    html_report_path  TEXT NULL
);
```

---

## 5. Contrats REST API entre Services

### A. Service `api` (`http://api:8000`)

1. **`POST /predict`**
   - Body : `TransactionInput`
   - Action : score avec le modèle actif, enregistre dans `transactions_log` (avec `latency_ms` et `model_version`). Si `fraud_score >= FRAUD_BLOCK_THRESHOLD`, notifie `POST agents:8001/manager/event` (`event_type: "SUSPICIOUS_TRANSACTION"`).
   - Réponse `200` :
     ```json
     {
       "transaction_id": "tx_000123",
       "fraud_score": 0.91,
       "is_flagged": true,
       "decision": "BLOCK_REVIEW",
       "model_version": "v1",
       "latency_ms": 14.2,
       "alert_id": 42
     }
     ```
2. **`GET /alerts?status=PENDING&limit=50`**
   - Retourne la liste des alertes (jointure `agent_alerts` + `transactions_log`).
3. **`POST /feedback`**
   - Body : `{"alert_id": 42, "transaction_id": "tx_000123", "verdict": "CONFIRMED_FRAUD", "comment": "Carte volée confirmée"}`
   - Met à jour `agent_alerts` (`status`, `human_verdict`, `human_comment`, `resolved_at`), met à jour `true_label` (`1` si `CONFIRMED_FRAUD`, `0` si `FALSE_POSITIVE`) dans `transactions_log`, et notifie `POST agents:8001/manager/event` (`event_type: "HUMAN_FEEDBACK"`).
4. **`GET /traces?limit=500`**
   - Retourne les dernières traces (`transactions_log`) + métriques techniques (`total_requests`, `error_count`, `avg_latency_ms`, `active_model_version`).
5. **`GET /models/status`**
   - Retourne `{"active_version": "v1", "previous_version": null, "loaded_at": "...", "history": [...]}` (depuis `model_registry_events`).
6. **`POST /models/deploy`** *(RBAC : `manager` uniquement)*
   - Body : `{"model_version": "v2", "mlflow_run_id": "...", "reason": "F1 +0.06 sur validation temporelle"}`
   - Charge le modèle depuis MLflow (ou artifact partagé), bascule le modèle actif, garde `previous_version` pour rollback, journalise dans `audit_logs`.
7. **`POST /models/rollback`** *(RBAC : `manager` uniquement)*
   - Body : `{"reason": "Dégradation post-déploiement"}`
   - Revient à `previous_version`, journalise dans `audit_logs`.
8. **`GET /audit?limit=100`**
   - Retourne les logs d'audit RBAC et décisions du Manager (`audit_logs`).
9. **`POST /audit`**
   - Permet aux autres services (`agents`, `monitoring`, `ml`) d'enregistrer un événement d'audit.

---

### B. Service `agents` (`http://agents:8001`) — LangGraph

Architecture stricte en étoile : **Manager** (superviseur central) $\leftrightarrow$ **Agent Analyste** (LLM) & **Agent HITL** (LLM) & **Appels contrôlés** vers `ml`, `api`, `monitoring`.

1. **`POST /manager/event`**
   - Body générique :
     ```json
     {
       "event_type": "SUSPICIOUS_TRANSACTION | HUMAN_FEEDBACK | DRIFT_ALERT | MANUAL_RETRAIN | ROLLBACK_REQUEST",
       "payload": {}
     }
     ```
   - Comportements attendus :
     - `SUSPICIOUS_TRANSACTION` : Manager $\rightarrow$ Agent Analyste (génère `llm_explanation`, `risk_level`, `recommended_action` en français clair) $\rightarrow$ Agent HITL (prépare le message opérateur) $\rightarrow$ enregistre l'alerte dans `agent_alerts` $\rightarrow$ retourne `{alert_id, risk_level, llm_explanation, recommended_action}`.
     - `HUMAN_FEEDBACK` : Manager $\rightarrow$ Agent HITL (analyse le retour humain, extrait les motifs) $\rightarrow$ log dans `audit_logs` $\rightarrow$ vérifie si le nombre de nouveaux retours atteint le seuil pour suggérer une vérification monitoring.
     - `DRIFT_ALERT` : Manager évalue la gravité (`drift_share >= DRIFT_SHARE_THRESHOLD` ou `current_f1` en baisse) + volume de données labellisées (`>= MIN_LABELED_FOR_RETRAIN`) $\rightarrow$ vérifie ses droits via `PolicyGuard` $\rightarrow$ appelle `POST ml:8003/retrain` $\rightarrow$ compare `candidate_f1` vs `active_f1` sur le même jeu d'évaluation temporel $\rightarrow$ si `candidate_f1 >= active_f1 + MIN_F1_IMPROVEMENT`, appelle `POST api:8000/models/deploy`, sinon conserve le modèle actif et enregistre le motif du refus dans `model_registry_events` !
     - `ROLLBACK_REQUEST` : Manager vérifie la policy et appelle `POST api:8000/models/rollback`.
2. **`GET /manager/policies`**
   - Retourne la matrice de permissions active (utile pour la démo et l'affichage dans Streamlit).
3. **`POST /security/test-unauthorized`**
   - Endpoint de démo pratique : simule une tentative d'action interdite (ex. `monitoring` tentant d'appeler `api:8000/models/deploy`), démontre le `403 Forbidden` en direct et l'enregistre dans `audit_logs`.

---

### C. Service `ml` (`http://ml:8003`)

1. **`POST /prepare-data`** *(RBAC : `manager` ou `ml`)*
   - Génère/charge le dataset PaySim et écrit les 3 splits chronologiques dans le volume partagé `/shared/data/` (`train_batch.csv`, `stream_normal.csv`, `stream_drift.csv`).
2. **`POST /train`** *(RBAC : `manager` uniquement)*
   - Entraîne LightGBM + RandomForest (baseline), compare sur un split temporel strict, enregistre dans MLflow (`FraudGuardModel`), retourne `{model_version, mlflow_run_id, metrics: {f1, precision, recall, pr_auc}}`.
3. **`POST /retrain`** *(RBAC : `manager` uniquement)*
   - Body : `{"include_feedback": true, "active_model_version": "v1"}`
   - Construit un nouveau jeu de données versionné (batch initial + nouvelles données labellisées/feedback), entraîne un **candidat**, évalue **à la fois le modèle actif ET le candidat sur le MÊME jeu de test temporel exclu de leur entraînement**, enregistre le candidat dans MLflow (sans le déployer !), et retourne :
     ```json
     {
       "candidate_version": "v2",
       "mlflow_run_id": "...",
       "active_version": "v1",
       "candidate_f1": 0.89,
       "active_f1": 0.74,
       "candidate_pr_auc": 0.93,
       "active_pr_auc": 0.79,
       "eval_samples": 1200,
       "should_promote": true
     }
     ```

---

### D. Service `monitoring` (`http://monitoring:8002`)

1. **`POST /monitoring/run`** *(RBAC : `manager`, `ui`)*
   - Lit `GET api:8000/traces` (en lecture seule !).
   - Compare la distribution courante à la référence (`/shared/data/train_batch.csv`) via **Evidently** (`DataDriftPreset` / calculs statistiques KS & PSI si version Evidently varie).
   - Calcule qualité des données (valeurs nulles), dérive (`drift_share`, features dérivantes), performances ML sur les traces ayant un `true_label` (`current_f1`), et métriques techniques (`avg_latency_ms`, `error_rate`).
   - Sauvegarde dans `monitoring_reports` (+ rapport HTML dans `/shared/reports/`).
   - Si `drift_detected` ou baisse de performance : envoie `POST agents:8001/manager/event` avec `event_type: "DRIFT_ALERT"` (NE réentraîne PAS et NE déploie PAS directement !).
2. **`GET /monitoring/latest`**
   - Retourne le dernier rapport JSON + métriques.
3. **`GET /monitoring/report/html`**
   - Retourne le dernier rapport HTML Evidently (affichable directement dans Streamlit).

---

### E. Volume Docker partagé (`/shared`)

Monté sur `ml`, `api`, `monitoring`, `ui` :
- `/shared/data/train_batch.csv`
- `/shared/data/stream_normal.csv`
- `/shared/data/stream_drift.csv`
- `/shared/models/<version>/model.joblib` (+ `metadata.json`) — miroir local rapide en plus de MLflow pour garantir un chargement instantané en démo.
- `/shared/reports/latest_drift_report.html`
