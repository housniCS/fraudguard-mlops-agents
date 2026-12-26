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

## 2. Ce qui reste à faire AVANT la séance en salle ⏳

### A. Attribution automatique des rôles sur `/arm` (décision à trancher à la reprise)
Actuellement, chaque membre tape `/arm <role>` (ex. `/arm ml`). Pour que tout le monde tape simplement **`/arm`** sans avoir à choisir :

- **Solution recommandée (Hybride `roster.json` + fallback `claim`) :**
  1. Ajouter un fichier `swarm/roster.json` qui mappe chaque pseudo GitHub $\rightarrow$ son rôle pré-attribué (ex. `housniCS -> infra`, le collègue sous Claude Code $\rightarrow$ `agents` ou `ml`, etc.).
  2. Ajouter une commande `python swarm/swarm_bus.py claim` en fallback : si un poste n'est pas reconnu dans `roster.json`, le bus lui réserve automatiquement et atomiquement le prochain rôle libre sur `swarm-board` (impossible que 2 personnes prennent le même rôle).
  3. Mettre à jour `/arm` (Antigravity + Claude Code) pour appeler automatiquement cette détection quand aucun `<role>` n'est précisé.

### B. Inviter les 5 collègues comme collaborateurs sur GitHub
Pour qu'ils puissent pusher sur leurs branches `feat/<role>` et écrire sur `swarm-board` :
- Soit via GitHub : **Settings $\rightarrow$ Collaborators $\rightarrow$ Add people**
- Soit directement en CLI avec leurs pseudos GitHub :
  ```bash
  gh api -X PUT repos/housniCS/fraudguard-mlops-agents/collaborators/<PSEUDO> -f permission=push
  ```
- *(Optionnel)* Passer le repo en privé si souhaité :
  ```bash
  gh repo edit housniCS/fraudguard-mlops-agents --visibility private
  ```

### C. Clé API LLM (optionnel mais mieux pour la démo)
Préparer 1 clé gratuite **Gemini API** (`GEMINI_API_KEY`) ou **Groq** (`GROQ_API_KEY`) à mettre dans `.env` sur la machine qui fera la démo (sinon un fallback en français fonctionne automatiquement sans clé).

---

## 3. Comment reprendre la conversation sans rien perdre

Quand tu rouvres le projet, dis simplement à l'agent :

> *"Lis `STATUS.md`. Voici les pseudos GitHub de mes 5 collègues : [liste] (et [pseudo] est sur Claude Code). Mets en place l'attribution automatique `/arm` (`roster.json` + fallback `claim`), ajoute-les comme collaborateurs sur GitHub et push."*

*(Ou si tu ne connais pas encore leurs pseudos : « Lis `STATUS.md` et ajoute le mode auto-claim sur `/arm` sans `roster.json` ».)*

---

## 4. Rappel du déroulé le jour J (4h en salle)

1. Chacun clone : `git clone https://github.com/housniCS/fraudguard-mlops-agents.git`
2. Chacun ouvre le dossier dans Antigravity (ou Claude Code) et tape **`/arm`** (ou `/arm <role>`).
3. Vérification que les 6 sont `ARMED` : `python swarm/swarm_bus.py status`
4. Tous ensemble : **`begin`**
5. Fin de Phase 3 : `docker compose up --build -d` puis `python swarm/run_checks.py` $\rightarrow$ démo prête sur `http://localhost:8501`.
