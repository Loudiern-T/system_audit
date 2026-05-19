# ROADMAP V2 : AGENT SYSTEM_AUDIT (MVP + EXTENSIONS)

**Projet :** Suivi systémique de la santé (Suunto via Intervals.icu), de la connaissance (Veille IA) et du patrimoine (Finance locale).

**Objectif :** Centraliser et automatiser l'alimentation d'un dashboard Notion de pilotage de vie, en remplaçant les calculs physiologiques manuels par des données physiologiques fiables et pré-calculées, et en intégrant un agrégateur financier 100% local (alternative à Finary).

**ÉTAT D'AVANCEMENT GLOBAL :**

* ✅ **Terminé :** Architecture de base, authentification, intégration Notion, Stasie (Santé numérique).
* ✅ **Terminé :** Phase 1 — Refonte collecteur santé (`intervals_client.py`, nouveau `vigueur_bot.py`, archivage Strava).
* ✅ **Terminé :** Phase 2 — Veille Stratégique (Logos) — gérée intégralement sur Make.com (scénario `5340087`).
* ⏳ **En cours :** Phase 3 — Module Finance (agrégateur patrimonial local).

---

## CONTEXTE TECHNIQUE ACTUALISÉ

* **Sources de données Santé :** API Intervals.icu (Synchronisée en arrière-plan avec la montre Suunto).
* **Sources de données Finance :** API Open Banking gratuite (ex: GoCardless/Nordigen API) ou connecteurs de parsing CSV locaux pour les banques.
* **Génération Graphique :** Bibliothèque Python `plotly` ou `matplotlib` (pour les diagrammes Sankey).
* **Destination :** Base de données Notion (Propriétés de l'Audit Hebdomadaire) + Fichiers HTML/Images locaux pour les graphes financiers complexes.

---

## DÉCOUPAGE LOGIQUE (PHASES)

### ✅ PHASE 1 : REFONTE DU COLLECTEUR SANTÉ (PASSERELLE INTERVALS.ICU)

L'objectif est de s'appuyer sur l'agrégateur Intervals.icu pour récupérer directement les métriques physiologiques calculées (Firstbeat/Suunto) sans la complexité d'une validation de partenariat chez Suunto.

* **1.1 Implémentation du Client Santé :** Création de `intervals_client.py`. Utilisation de l'authentification HTTP Basic avec les identifiants définis (`ATHLETE_ID` et `API_KEY`). Récupération du endpoint `/wellness` ou `/events` pour extraire : **CTL** (Fitness), **ATL** (Fatigue), **TSB** (Form) et **VO2max**.
* **1.2 Nettoyage du code hérité :** Suppression ou archivage définitif de `fitness_math.py` et désactivation de la logique d'authentification OAuth2 liée à Strava.
* **1.3 Mise à jour du Mapping Notion :** Adapter `notion_api.py` pour injecter directement les quatre métriques clés prêtes à l'emploi dans le bloc "Pentagone Vigueur" de l'Audit Hebdomadaire.

### ✅ PHASE 2 : MODULE LOGOS (VEILLE STRATÉGIQUE) — GÉRÉ SUR MAKE.COM

La veille est entièrement automatisée via Make.com, sans code Python dans ce dépôt.

* **Architecture :** Scénario Make.com `5340087` — exécution hebdomadaire (vendredi 20h).
* **Pipeline :** Gmail trigger → HTML-to-text → `claude-haiku-4-5` (résumé 3 points, priorité, opportunité) → Notion DB Logos.
* **Sources surveillées :** Snowball (finance), Rundown AI (tech), Rundown Robotics (tech), Polytechnique Insights (science), Extraterrien Podcast (santé).
* **Base Notion cible :** `346de0b6-0f86-806c-aa98-000be44489d1`
* **Ajout de source :** modifier le filtre `q` du module Gmail + le `if()` du champ `Source` dans le module Notion du scénario Make.com.

### ⏳ PHASE 3 : LE MODULE FINANCE (FINARY LOCAL) — EN COURS

L'objectif est de créer un outil d'agrégation patrimoniale gratuit, sécurisé et local.

#### Décision d'architecture (arrêtée le 2026-05-19)

| Source | Mode | Raison |
|---|---|---|
| CMB (comptes courants) | ✅ API GoCardless (automatique) | PSD2 natif, supporté |
| Fortuneo (PEA) | ✅ API GoCardless (automatique) | PSD2 natif, supporté |
| Revolut (comptes + pockets) | 📋 CSV manuel | API PSD2 réservée aux TPP licenciés (eIDAS) |
| Linxea (AV Suravenir 2) | ✍️ Saisie manuelle | Courtier sans API, PDF uniquement |

La Sankey mensuelle est la cible principale — Revolut et Linxea sont mis à jour manuellement lors de la collecte hebdomadaire.

#### Tâches

* **3.1 `finance_collector.py`**
  * **CMB + Fortuneo** (même groupe Arkéa) : portail Arkéa PSD2 (developer.arkea.com) — sandbox gratuit immédiat, production sur demande d'accès personnel. GoCardless Bank Account Data écarté (fermé aux nouveaux comptes depuis juillet 2025). Plan B : parseurs CSV/OFX si l'accès prod Arkéa est refusé.
  * Parser CSV Revolut : lecture des exports déposés dans `data/inbox/revolut/`.
  * Saisie manuelle Linxea : fichier YAML `data/inbox/linxea_valuation.yaml` mis à jour à la main (valeur AV + date).
* **3.2 Catégorisation :** Logique de tagging des transactions (Revenus, Fixes, Variables, Épargne) via un dictionnaire de règles dans `data/categories.yaml`.
* **3.3 `finance_viz.py` :** Diagramme de Sankey mensuel (plotly) — flux *Revenus → Budget (CMB/Revolut) → Dépenses & Épargne (PEA, AV, Pockets)*. Export HTML dans `data/inbox/`.
* **3.4 Injection Notion :** Net Worth total + répartition (Liquidités / Actions / Fonds Euros) dans l'Audit Hebdomadaire. Sankey intégré via lien fichier local ou image uploadée.

---

## INSTRUCTIONS POUR L'AGENT (PROCHAIN PROMPT SUGGÉRÉ)

"Bonjour, l'agent **system_audit** entame son **PIVOT SANTE (PHASE 1)**. Nous abandonnons l'idée de l'API Suunto directe au profit de la passerelle Intervals.icu.
J'ai configuré mon fichier `.env` avec les variables `INTERVALS_ATHLETE_ID="i588082"` et `INTERVALS_API_KEY="70bzxkrymm8xvz48u5da182p3"`.

Aide-moi à coder le script complet `intervals_client.py` en respectant la règle d'**atomicité**. Le script doit interroger l'API HTTP Basic d'Intervals.icu, intercepter les potentielles erreurs de connexion, et extraire un dictionnaire propre contenant le CTL, l'ATL, le TSB et la VO2max la plus récente pour mon compte."

---

## RÈGLES DE DÉVELOPPEMENT SPÉCIFIQUES V2

* **Confidentialité Financière :** Les données bancaires brutes (CSV, identifiants API) ne doivent jamais quitter l'environnement local. Aucune synchronisation cloud des fichiers bruts.
* **Modularité :** Le système de santé (désormais basé sur Intervals.icu), le système de veille et le système financier doivent être des modules complètement indépendants qui se rejoignent uniquement au moment de la publication sur Notion.
* **Principe de réalité :** Privilégier des API d'accès simples (comme l'authentification par clé d'Intervals.icu) ou des imports robustes de fichiers CSV/JSON déposés dans un dossier spécifique (`/data/inbox`) pour contourner les barrières des API d'entreprises fermées.

---

## RÈGLES DE DÉVELOPPEMENT GÉNÉRALES

* **Atomicité :** Chaque phase doit être testable indépendamment (un script = une fonction précise).
* **Sécurité :** Aucune clé API ou identifiant (ex: `INTERVALS_API_KEY`, `ATHLETE_ID`) ne doit être écrit en dur dans le code ; utilisation stricte du fichier `.env`.
* **Robustesse :** Gestion propre des erreurs de connexion (API timeouts, codes HTTP d'erreur) avec des blocs d'exception appropriés.