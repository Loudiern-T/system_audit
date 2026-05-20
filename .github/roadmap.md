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

### 🎓 CONTEXTE FINANCIER — PLAN ALTERNANCE

#### Revenus mensuels

| Source | Montant |
|---|---|
| Salaire net | 1 109,64 € |
| APL | 178,00 € |
| Prime d'activité | 201,51 € |
| Action logement | 100,00 € |
| Tickets restaurants | 189,00 € |
| **Total** | **1 778,15 €** |

#### Budget mensuel

| Catégorie | Montant | % |
|---|---|---|
| Logement (loyer 350 + charges 50) | 400,00 € | 22,5 % |
| Vie quotidienne (courses 320 + resto 50 + loisirs 30) | 400,00 € | 22,5 % |
| Abonnements (Basic Fit 34,55 + Claude Code 9 + Strava 2,50) | 46,05 € | 2,6 % |
| Transports | 100,00 € | 5,6 % |
| Investissements | 832,10 € | 46,8 % |
| **Total** | **1 778,15 €** | **100 %** |

> 1 mois de dépenses = **946 €**

#### Investissements mensuels

| Enveloppe | Montant | Détail |
|---|---|---|
| PEA Fortuneo — ETF monde | 582,40 € | Capitalisation dividendes, ETF CAC recommandé |
| AV Linxea Suravenir 2 | 249,70 € | 50 % fonds euros / 50 % UC (world + émergents + high yield) |

*Conseil Alexandre : AV en 50/50 fonds euros / UC diversifiés (pas ETF — même risque que PEA + frais AV). Bonus PAB fonds euros optimisé.*

#### Matelas de sécurité — Cible 6 000 €

| Poche | Montant | Rôle |
|---|---|---|
| CMB Livret Jeune | 1 600 € | 1 mois de dépenses (946 €) + surplus |
| Revolut | 1 892 € | 2 mois de dépenses |
| LEP / AV | 2 508 € | Dernier recours — virement en attente (LEP vide au 2026-05-19) |

*Conseil Alexandre : 3 000 € de tréso liquide trop faible pour le profil risque PEA → objectif doublé à 6 000 €.*

#### Deadlines

| Date | Objectif |
|---|---|
| ~~1 mars 2026~~ | ~~6 000 € de fonds propres — validé~~ |
| 1 mars 2027 | 500 € restants équipement triathlon (cale vélo, tunique, capteurs puissance, casque) |

---

### ⏳ PHASE 3 : LE MODULE FINANCE (FINARY LOCAL) — EN COURS

L'objectif est de créer un outil d'agrégation patrimoniale gratuit, sécurisé et local.

#### Décision d'architecture finale (arrêtée le 2026-05-19)

API directe Arkéa écartée : le portail exige un TPP identifier (agrément ACPR), réservé aux sociétés financières régulées — hors de portée pour un usage personnel.
GoCardless Bank Account Data écarté : fermé aux nouveaux comptes depuis juillet 2025.

**Architecture retenue : parseurs CSV locaux, 100% sans friction.**

| Source | Mode | Format | Déclencheur |
|---|---|---|---|
| CMB (comptes courants) | 📋 Export manuel → `data/inbox/cmb/` | `.csv` | Hebdomadaire |
| Fortuneo (PEA) | 📋 Export manuel → `data/inbox/fortuneo/` | `.csv` | Hebdomadaire |
| Revolut (comptes + pockets) | 📋 Export manuel → `data/inbox/revolut/` | `.csv` | Hebdomadaire |
| Linxea (AV Suravenir 2) | 📊 Export XLSX → `data/inbox/linxea/` | `.xlsx` | Mensuel |

#### Snapshot patrimoine (2026-05-19)

| Source | Solde | Détail |
|---|---|---|
| CMB Compte Chèques | 709,83 € | — |
| CMB Livret Jeune | 1 600,00 € | — |
| CMB LEP | 0,00 € | Virement 2 508 € en attente |
| Revolut Compte courant | 2 511,65 € | — |
| Revolut Épargne | 1 892,05 € | — |
| Revolut Pockets | 227,16 € | — |
| Linxea AV | 105,70 € | ETF World 45,24 € (PV +4,97 €) + Fonds euros 60,46 € |
| PEA Fortuneo | — | À renseigner dans `fortuneo/soldes.yaml` |
| **Net Worth partiel** | **7 046,39 €** | Hors PEA Fortuneo |

#### Tâches (implémentation pas à pas)

* **3.1 ✅ Structure `data/inbox/`** — dossiers `cmb/`, `fortuneo/`, `revolut/`, `linxea/` + `soldes.yaml` par source.
* **3.2 ✅ `core/finance_collector.py`** — collecteur complet toutes sources :
  * CMB : 3 CSV (Chèques, Livret Jeune, LEP) + `soldes.yaml`. Format `;` guillemets, décimales `,`.
  * Revolut : CSV unique multi-produit (Current/Deposit/Savings). Balances extraites de la colonne `Balance`, transferts internes dédupliqués.
  * Linxea : XLSX export → valorisation ligne par ligne (parts × cotation, PV, perf YTD).
  * Fortuneo : CSV cash PEA + `soldes.yaml` pour valeur liquidative (à renseigner manuellement).
  * Catégorisation : `data/categories.yaml` — Revenus / Fixes / Variables / Épargne / Virements internes.
  * Solde net distingue dépenses réelles vs allocations Revolut internes.
* **3.3 ✅ `data/categories.yaml`** — règles de catégorisation des transactions.
* **3.4 ✅ `core/finance_viz.py`** — Sankey mensuel plotly : *Revenus → Budget → Dépenses & Épargne*. Palette Finary. Export HTML local.
* **3.5 ✅ `core/finance_viz.py` → Notion + Docker** — Net Worth + répartition (CMB / Revolut / PEA / AV Linxea) dans l'Audit Hebdomadaire.
  * `GET /finance` — dashboard Sankey servi directement par le Docker webhook (plus de `xdg-open`).
  * `GET /finance/refresh` — régénère le HTML puis le sert.
  * `GET /sync-finance` — pousse 5 métriques Notion : Net Worth, Liquidités CMB, Revolut, PEA Fortuneo, AV Linxea.
  * `pyyaml`, `plotly`, `openpyxl` ajoutés à `requirements.txt` (manquaient dans le container Docker).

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