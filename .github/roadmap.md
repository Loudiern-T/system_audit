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
| Linxea (AV Suravenir 2) | ✍️ `data/inbox/linxea_valuation.yaml` | YAML | Manuel |

#### Tâches (implémentation pas à pas)

* **3.1 ✅ Structure `data/inbox/`** — dossiers sources + fichiers d'exemple.
* **3.2 ⏳ `core/finance_collector.py`** — parseurs CSV CMB, Fortuneo, Revolut + lecteur YAML Linxea. Un parseur à la fois, validé avec un vrai export avant le suivant.
  * **Format CMB (analysé)** : séparateur `;`, guillemets, décimales `,`, colonnes `Date operation;Date valeur;Libelle;Debit;Credit`. 3 comptes : Compte Chèques, Livret Jeune, LEP (vide — virement 2508€ en attente au 2026-05-19).
* **3.3 `data/categories.yaml`** — règles de catégorisation des transactions (Revenus / Fixes / Variables / Épargne).
* **3.4 `core/finance_viz.py`** — Sankey mensuel plotly : *Revenus → Budget → Dépenses & Épargne*. Export HTML local.
* **3.5 Injection Notion** — Net Worth + répartition (Liquidités / Actions / Fonds Euros) dans l'Audit Hebdomadaire.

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