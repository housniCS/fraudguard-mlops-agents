# FraudGuard — Protocole Multi-Agents Inter-Machines (`SWARM_PROTOCOL.md`)

Ce protocole orchestre **6 agents IA indépendants** (Antigravity + Claude Code) lancés sur **6 machines différentes**, communiquant via un **bus central synchronisé sur GitHub** (branche dédiée `swarm-board`, zéro conflit Git).

---

## Commandes Utilisateur (Identiques sur Antigravity et Claude Code)

1. **Armement :** chaque coéquipier tape dans son éditeur IA :
   ```text
   /arm <role>
   ```
   où `<role>` ∈ `{infra, ml, api, agents, ui, monitoring}`.
   - L'agent charge `docs/CONTRACTS.md`, `docs/ROLES.md` et `docs/SWARM_PROTOCOL.md`.
   - L'agent bascule sur sa branche `feat/<role>` (depuis `main`).
   - L'agent initialise le bus (`python swarm/swarm_bus.py init --role <role>`) et passe son statut à `ARMED`.
   - **L'agent s'arrête et attend la commande `begin`.**

2. **Top départ synchronisé :** les 6 membres tapent en même temps :
   ```text
   begin
   ```
   Les 6 agents exécutent alors les 3 phases ci-dessous de manière autonome et coordonnée.

---

## Utilisation du Bus Central (`swarm/swarm_bus.py`)

Le bus utilise un clone isolé de la branche `swarm-board` dans `.swarm-board/` (ignoré par Git). **Il ne touche jamais à votre branche de code `feat/<role>`.**

| Commande | Utilité |
| --- | --- |
| `python swarm/swarm_bus.py init --role <role>` | Initialise la connexion au board partagé |
| `python swarm/swarm_bus.py status` | Affiche le tableau de bord temps réel des 6 agents |
| `python swarm/swarm_bus.py status-set --role <role> --state <STATE> --note "..."` | Met à jour son statut (`ARMED`, `READY`, `BUILDING`, `BLOCKED`, `DONE`, `FIXING`) |
| `python swarm/swarm_bus.py read --limit 30` | Lit les derniers messages du board (toujours `git pull` avant) |
| `python swarm/swarm_bus.py post --role <role> --type <TYPE> --msg "..."` | Poste un message (`INFO`, `QUESTION`, `ANSWER`, `DECISION`, `PROGRESS`, `BLOCKER`, `BUG`, `DONE`) |
| `python swarm/swarm_bus.py wait --state READY --timeout 300` | Attend que tous les agents aient atteint un état donné (ou timeout) |
| `python swarm/swarm_bus.py export` | Génère un récapitulatif Markdown lisible dans `.swarm-board/BOARD_SUMMARY.md` |

---

## Déroulé des 3 Phases (Session 4h — Objectif Build en 1h30)

### Phase 1 — Handshake & Alignement (0 à 10 min)
1. Chaque agent lit le board (`swarm_bus.py read`), vérifie ses interfaces dans `docs/CONTRACTS.md`.
2. Si une ambiguïté existe sur un endpoint, un champ ou un port, il poste `--type QUESTION --msg "@infra @<role> ..."` et lit les réponses.
3. Dès que son plan est clair, il passe son statut à `READY` et poste son plan d'implémentation en 3 lignes.
4. `infra` vérifie que les questions sont résolues, poste `DECISION: GO_PHASE_2` dès que les agents sont `READY` (ou après 5–10 min max, sans bloquer indéfiniment).

### Phase 2 — Build Parallèle Isolé (10 à 75 min)
1. Chaque agent passe en `BUILDING`.
2. **Règle d'isolation stricte :**
   - Travaille **uniquement** sur sa branche `feat/<role>`.
   - Modifie **uniquement** les fichiers de son périmètre (`docs/ROLES.md`).
   - Ne modifie **jamais** `docs/CONTRACTS.md` sans une `DECISION` validée par `infra`.
3. **Boucle de communication obligatoire :**
   - Tous les **2–3 fichiers créés** (ou toutes les ~10 min), exécute `python swarm/swarm_bus.py read` pour voir si un autre agent l'a mentionné (`@<role>`) ou si une `DECISION` a été publiée, et répond immédiatement.
   - Poste un message `PROGRESS` à mi-parcours et quand ses endpoints/modules clés sont prêts.
4. **Auto-vérification avant `DONE` :**
   - Exécute ses tests unitaires locaux (`pytest tests/test_<role>.py`).
   - Vérifie que son `Dockerfile` et `requirements.txt` sont propres et complets.
   - Commit et push sur `origin feat/<role>`.
   - Passe son statut à `DONE` et poste `--type DONE --msg "Branche feat/<role> pushée, tests OK."`.

### Phase 3 — Intégration, Docker Compose & Démo End-to-End (75 à 120 min)
1. Dès que les branches sont pushées (`status` montre `DONE`), **`infra`** :
   - Merge `feat/infra`, `feat/ml`, `feat/api`, `feat/agents`, `feat/monitoring`, `feat/ui` dans `main`.
   - Lance `docker compose up --build -d` et `python swarm/run_checks.py`.
   - Si un service échoue, poste `--type BUG --msg "@<role> <log exact de l'erreur>"`.
2. Les autres agents vérifient le board (`read`). S'ils reçoivent un `BUG` les concernant :
   - Passent en `FIXING`, corrigent sur `feat/<role>`, testent, push, et répondent `FIXED` sur le board.
3. Une fois `run_checks.py` 100 % vert, `infra` poste `DECISION: DEMO_READY` et valide le scénario de démo complet :
   1. Préparation données + Entraînement `v1` via Manager $\rightarrow$ MLflow
   2. Envoi du flux normal $\rightarrow$ prédictions + alertes + explications LLM sur Streamlit
   3. Validation humaine (Fraude confirmée / Faux positif) $\rightarrow$ feedback stocké
   4. Test sécurité `403 Forbidden` (agent non autorisé) visible dans l'onglet Audit
   5. Envoi du flux dérivé (`stream_drift.csv`) $\rightarrow$ Evidently détecte la dérive $\rightarrow$ alerte au Manager $\rightarrow$ réentraînement `v2` $\rightarrow$ comparaison temporelle $\rightarrow$ promotion (ou refus tracé) + démonstration du Rollback !

---

## Règles de Qualité (Communes aux 6 Agents)
- **Python 3.11** dans tous les Dockerfiles (`python:3.11-slim`).
- **Zéro secret en dur** : tout passe par variables d'environnement (`os.getenv`) alignées sur `.env.example`.
- **Résilience** : timeouts HTTP explicites (`timeout=15`), gestion propre des erreurs, fallback LLM si clé absente, retry de connexion Postgres au démarrage.
- **Clarté** : code simple, modulaire, typé (Pydantic), facile à expliquer à l'oral devant le professeur.
