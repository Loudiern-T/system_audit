# PHASE_0_ARCH_MAPPING — DynaStasie System Audit
## Cartographie & Spécification SQLite Local-First

**Généré le :** 2026-05-20  
**Source :** Reverse-engineering via API Notion (lecture directe des schémas BDD)  
**Auteur :** Loudiern THARON — Ingénierie inversée sur DynaStasie v.Notion

---

## 1. Architecture Globale du Pentagone

Le système DynaStasie est structuré autour d'un **hub hebdomadaire central** ("Journal de Bord") qui agrège les données de 5 piliers. La temporalité de référence est la **semaine ISO** — tout le reste s'y rattache.

```
          ┌─────────────────────────────────────────┐
          │        JOURNAL DE BORD (hebdo)           │
          │  Hub central — SemaineAudit              │
          │  Agrège : Finance · Sport · Focus · Habits│
          └────┬──────┬──────┬──────┬───────┬────────┘
               │      │      │      │       │
          FORGE  LOGOS  VIGUEUR RÉSONNANCE SYSTÈME
```

### Flux de données réels (tel qu'existant dans Notion)

```
Discord Bot "Prométhée" (La Guilde)
    → sessions vocal → Productivité WRK v.2
                             ↓ relation
Tracker d'habitudes (daily)  →  Journal de Bord (weekly hub)
Intervals.icu API            →  bouton "Sync health data"
Samsung ADB WiFi             →  bouton "Sync screen time"
CSV exports bancaires        →  bouton "Sync finance"
                             ↓
                         Notion Page (write-only destination)
```

---

## 2. Cartographie Complète des Bases de Données Notion

### 2.1 Journal de Bord — HUB CENTRAL (grain : semaine)
**Collection :** `2bbde0b6-0f86-80da-8733-000bddd2d134`  
**Page Notion :** `https://www.notion.so/2bbde0b60f8680e0bf5bfcdb178bf800`

C'est la table maîtresse du système. **Chaque ligne = une semaine ISO.**  
Elle agrège via rollups toutes les données journalières et ponctuelles.

| Propriété | Type | Source / Rôle |
|---|---|---|
| `Name` | title | "Audit S21 – 18/05/2026" |
| `Date` | date | Lundi de la semaine (week_start) |
| `CTL` | number | Intervals.icu → Sync health data |
| `ATL` | number | Intervals.icu → Sync health data |
| `TSB` | number | Intervals.icu (CTL-ATL) |
| `TSS` | number | Intervals.icu → Sync health data |
| `CTL Δ S-1` | number | Delta CTL vs semaine précédente |
| `VO2max` | number | Intervals.icu / profil athlète |
| `Distance (km)` | number | Intervals.icu |
| `Temps (min)` | number | Intervals.icu (moving time) |
| `Temps écran (min)` | number | Samsung ADB → Sync screen time |
| `Top apps` | text | Samsung ADB → top N apps |
| `Capital (€)` | number | Finance collector → Sync finance |
| `Investissement PEA` | checkbox | Suivi manuel mensuel |
| `AV Fonds euros` | checkbox | Suivi manuel mensuel |
| `AV UC diversifiés` | checkbox | Suivi manuel mensuel |
| `Social` | select | "Connecté/Ressourcé" \| "Isolé" |
| `Pivot` | multi_select | Ajustement hebdo système |
| `Données quotidiennes` | **relation** → Tracker d'habitudes | 7 entrées quotidiennes liées |
| `Sessions de Focus` | **relation** → Productivité WRK v.2 | N sessions discord liées |
| `Deep focus (Min)` | **rollup** (SUM) | ← Sessions de Focus.Minutes totales |
| `Bonne récup - 8-9h` | **rollup** (COUNT checked) | ← Données quotidiennes |
| `Lecture 10 min` | **rollup** (COUNT checked) | ← Données quotidiennes |
| `Sport/marche - 45min` | **rollup** (COUNT checked) | ← Données quotidiennes |
| `Jeûne réveil/couché -1h` | **rollup** (COUNT checked) | ← Données quotidiennes |
| `Friction (1-10)` | **formula** | Score de friction système calculé |
| `Seuils d'alerte` | **formula** | Alertes automatiques par seuils |
| `Sync deep work` | button | Déclenche import WRK → Notion |
| `Sync finance` | button | Déclenche import Finance → Notion |
| `Sync habits` | button | Déclenche import Habits → Notion |
| `Sync health data` | button | Déclenche import Intervals.icu → Notion |
| `Sync screen time` | button | Déclenche import ADB → Notion |

> **Règle métier critique :** Le Journal de Bord n'est pas une liste — c'est un **tableau de bord hebdomadaire calculé**. Son grain est strictement la semaine ISO. Les 5 boutons "Sync" correspondent exactement aux 5 bots/collecteurs déjà présents dans ce repo.

---

### 2.2 Productivité WRK v.2 — Sessions de Deep Focus
**Collection :** `27dde0b6-0f86-8103-81f3-000bb0f3bc1d`  
**Page Notion :** `https://www.notion.so/27dde0b60f8681818715cf45e60504a4`

> **Mécanisme Bot :** Le bot Discord **"Prométhée"** (communauté "[La Guilde](https://discord.promethee.io/)") écoute les connexions/déconnexions dans les salons vocaux d'étude. À chaque déconnexion, il crée automatiquement une page dans cette BDD via l'API Notion. Le numéro de session est auto-incrémenté côté Discord.

**Connexion :** `/Notion-connect` → sélectionner "Connecter Notion" → cocher "Eclipse 3"  
**Resync manuelle :** `/Notion-sync` sur Discord

| Propriété | Type | Rôle |
|---|---|---|
| `Numéro de session` | title | "Session 49355" (auto-incrémenté Discord) |
| `Date` | date | Date de la session |
| `Heure début` | text | "14:32" (string HH:MM) |
| `Heure fin` | text | "16:14" (string HH:MM) |
| `Durée` | number | Minutes brutes (calculé côté Discord) |
| `Heures (entrée manuelle)` | number | Override manuel si bot absent |
| `Channel` | text | Nom du salon Discord (ex: "📚・focus-1") |
| `Semaine de revue` | **relation** → Journal de Bord | FK vers la semaine ISO |
| `Heures travaillées` | formula | Durée → heures formatées (HH:MM) |
| `Heures décimales` | formula | Durée / 60 → decimal |
| `Minutes totales` | formula | Durée \|\| Heures (entrée manuelle) × 60 |
| `Niveau` | formula | Classement/tier basé sur total heures |
| `Moyenne /j` | formula | Total semaine / jours actifs |
| `Filtre Semaine` | formula | Booléen pour filtrer par semaine courante |

> **Règle métier critique :** `Minutes totales` est la propriété pivot — c'est elle qui est agrégée (SUM rollup) dans le Journal de Bord pour calculer le Deep focus hebdomadaire total.

**Pour recréer localement sans Discord :**
- Un simple `start_focus.py` / `stop_focus.py` CLI qui horodate les sessions dans SQLite
- Même logique : session_start → session_end → durée calculée → rattachée à semaine_id

---

### 2.3 Tracker d'habitudes — Données Quotidiennes
**Collection :** `27dde0b6-0f86-817a-98e5-000b2551744c`  
**Page Notion :** `https://www.notion.so/27dde0b60f868174b423d84bc658570e`

**Grain : 1 ligne = 1 jour.** 7 lignes par semaine, toutes reliées au Journal de Bord.

| Propriété | Type | Rôle |
|---|---|---|
| `.` | title | Libellé du jour (ex: "Lundi 18/05") |
| `Date` | date | Date ISO du jour |
| `Jour ` | text | Nom du jour textuel |
| `Bonne récup -8-9h` | checkbox | Sommeil 8-9h atteint |
| `Deep Focus - 90min` | checkbox | Session deep focus ≥ 90min |
| `Lecture- 10min` | checkbox | Lecture ≥ 10min |
| `Sport / Marche -45min` | checkbox | Activité physique ≥ 45min |
| `Jeûne réveil/couché -1h` | checkbox | Jeûne intermittent respecté |
| `Status` | select | État du jour (options vides → à définir) |
| `Revue hebdo` | **relation** → Journal de Bord | FK vers la semaine ISO |
| `Progression` | formula | Score de progression (0-5 checkboxes) |
| `Rank` | formula | Tier basé sur progression |
| `Filtre Semaine` | formula | Filtre vue hebdomadaire |
| `Separator` | formula | Séparateur visuel |

> **Règle métier critique :** `Deep Focus - 90min` dans le Tracker d'habitudes est une donnée **déclarative** (checkbox manuelle). La donnée **mesurée** vient de Productivité WRK v.2 (minutes réelles de sessions Discord). Les deux coexistent — le tracker est le signal d'intention, WRK est la preuve.

---

### 2.4 SYSTEME → Mode (Séquenceur UTC/Entreprise)
**Collection :** `2d6de0b6-0f86-8074-bd21-000b8656eab8`

Gère le basculement dynamique entre les modes opératoires. Calendrier 2025-2028 défini dans le BLUEPRINT (26 séquences UTC ↔ Entreprise). Chaque mode filtre le dashboard pour adapter les priorités.

---

### 2.5 RÉSONNANCE — Sous-bases
| BDD | Collection | Rôle |
|---|---|---|
| Mes Lectures | `27dde0b6-0f86-81b2-8bc0-000b8b3d1223` | Bibliothèque LOGOS/RÉSONNANCE |
| Retrouver mon souffle | `2cbde0b6-0f86-80fb-a746-000b05c76047` | Protocole coup dur |

---

### 2.6 VIGUEUR — Plans d'entraînement
| BDD | Collection | Rôle |
|---|---|---|
| Plan_VO2Max_GR20 | `34bde0b6-0f86-801f-a815-000bf42dd178` | Planning avr-juil 2026 |
| Phase Blessure + Cycle 1 | `327de0b6-0f86-8011-b1bf-000b54b8c32c` | Phase rééducation |
| Transition Force → Vitesse | `2f2de0b6-0f86-800f-afd9-000bab2a5e46` | Cycle jan-fév 2026 |

---

## 3. Graphe des Relations (Entités ↔ Clés étrangères)

```
SemaineAudit (Journal de Bord)
  ├── 1:n ── HabitudeLog (Tracker d'habitudes)     [FK: Revue hebdo]
  ├── 1:n ── FocusSession (Productivité WRK v.2)   [FK: Semaine de revue]
  ├── rollup(SUM) ←─ FocusSession.Minutes_totales  [Deep focus (Min)]
  ├── rollup(COUNT) ←─ HabitudeLog.Bonne_récup     [Bonne récup - 8-9h]
  ├── rollup(COUNT) ←─ HabitudeLog.Lecture         [Lecture 10 min]
  ├── rollup(COUNT) ←─ HabitudeLog.Sport           [Sport/marche - 45min]
  └── rollup(COUNT) ←─ HabitudeLog.Jeûne           [Jeûne réveil/couché -1h]

FocusSession
  └── n:1 ── SemaineAudit                          [FK: Semaine de revue]

HabitudeLog
  └── n:1 ── SemaineAudit                          [FK: Revue hebdo]
```

---

## 4. Schéma SQLite — DDL Complet

### 4.1 Hub Central

```sql
-- Semaine d'audit : nœud central, grain = semaine ISO
CREATE TABLE semaines_audit (
    id                      INTEGER PRIMARY KEY,
    week_start              TEXT    NOT NULL UNIQUE, -- ISO date lundi "2026-05-18"
    week_label              TEXT    NOT NULL,         -- "Audit S21 – 18/05/2026"

    -- ── VIGUEUR / Intervals.icu ──────────────────────────────
    ctl                     REAL,
    atl                     REAL,
    tsb                     REAL,
    tss                     REAL,
    ctl_delta               REAL,    -- CTL vs S-1
    vo2max                  REAL,
    distance_km             REAL,
    temps_sport_min         REAL,

    -- ── TEMPS ÉCRAN / Samsung ADB ───────────────────────────
    screen_time_min         REAL,
    top_apps_text           TEXT,    -- "Instagram (82min), YouTube (61min)…"

    -- ── FINANCE ─────────────────────────────────────────────
    capital_eur             REAL,
    investissement_pea      INTEGER  DEFAULT 0,   -- checkbox 0/1
    av_fonds_euros          INTEGER  DEFAULT 0,
    av_uc_diversifies       INTEGER  DEFAULT 0,

    -- ── RÉSONNANCE ──────────────────────────────────────────
    social                  TEXT     CHECK (social IN ('Connecté/Ressourcé', 'Isolé', NULL)),
    pivot                   TEXT,    -- JSON array des ajustements

    -- ── SCORE SYSTÈME (calculés en Python, pas en formula) ──
    deep_focus_min          REAL,    -- rollup SUM depuis focus_sessions
    nuits_bonne_recup       INTEGER, -- rollup COUNT depuis habitude_logs
    sessions_lecture        INTEGER,
    sessions_sport          INTEGER,
    sessions_jeune          INTEGER,
    friction_score          REAL,    -- équivalent de "Friction (1-10)"
    alertes_json            TEXT,    -- équivalent de "Seuils d'alerte"

    -- ── META ─────────────────────────────────────────────────
    mode_actif              TEXT     CHECK (mode_actif IN ('UTC', 'Entreprise')),
    notion_page_id          TEXT,    -- UUID Notion si sync activée
    created_at              TEXT     NOT NULL DEFAULT (datetime('now')),
    updated_at              TEXT     NOT NULL DEFAULT (datetime('now'))
);

-- Audit trail de chaque synchronisation
CREATE TABLE logs_systeme (
    id            INTEGER PRIMARY KEY,
    timestamp     TEXT    NOT NULL DEFAULT (datetime('now')),
    type_sync     TEXT    NOT NULL
                   CHECK (type_sync IN ('vigueur','screen_time','finance','focus','habits','notion','mode')),
    source        TEXT,              -- 'intervals.icu' | 'samsung_adb' | 'cmb' | 'discord_wrk' | …
    semaine_id    INTEGER REFERENCES semaines_audit(id),
    statut        TEXT    NOT NULL CHECK (statut IN ('ok','erreur','partiel')),
    message       TEXT,
    payload_json  TEXT               -- snapshot debug
);
CREATE INDEX idx_logs_ts   ON logs_systeme(timestamp DESC);
CREATE INDEX idx_logs_type ON logs_systeme(type_sync);
```

---

### 4.2 Deep Focus — Productivité WRK v.2

```sql
-- Sessions de deep focus (équivalent Productivité WRK v.2)
-- Source : bot Discord Prométhée / La Guilde → à remplacer par CLI local
CREATE TABLE focus_sessions (
    id                  INTEGER PRIMARY KEY,
    numero_session      INTEGER UNIQUE,          -- auto-incrémenté, équiv. "Numéro de session"
    date_session        TEXT    NOT NULL,         -- ISO date "2026-05-18"
    heure_debut         TEXT    NOT NULL,         -- "14:32" HH:MM
    heure_fin           TEXT,                    -- NULL si session en cours
    duree_min           REAL,                    -- minutes réelles (calculées)
    heures_manuelles    REAL,                    -- override manuel (entrée manuelle)
    channel             TEXT    DEFAULT 'local', -- "📚・focus-1" ou "local" si CLI
    source              TEXT    NOT NULL DEFAULT 'local'
                         CHECK (source IN ('discord_wrk','local_cli','manual')),
    semaine_id          INTEGER REFERENCES semaines_audit(id),
    created_at          TEXT    NOT NULL DEFAULT (datetime('now')),

    -- Contrainte de déduplication : une session a un debut unique par source
    UNIQUE (date_session, heure_debut, source)
);
CREATE INDEX idx_focus_date ON focus_sessions(date_session DESC);

-- Vue : minutes totales par semaine (= rollup Notion "Deep focus (Min)")
CREATE VIEW v_deep_focus_hebdo AS
SELECT
    semaine_id,
    COUNT(*)                                                       AS nb_sessions,
    ROUND(SUM(COALESCE(heures_manuelles * 60, duree_min)), 1)      AS minutes_totales,
    ROUND(SUM(COALESCE(heures_manuelles * 60, duree_min)) / 60.0, 2) AS heures_decimales
FROM focus_sessions
GROUP BY semaine_id;
```

**Logique de remplacement du bot Discord — CLI local :**

```python
# Équivalent de se connecter à un salon Discord d'étude
# bots/focus_bot.py — à créer en Phase 1
#
# focus start [--tag "deep_work"|"lecture"|"code"] → insert focus_sessions(heure_debut)
# focus stop               → update focus_sessions(heure_fin, duree_min)
# focus status             → affiche session en cours + stats semaine
#
# Bonus Phase 2 : intégration Pomodoro timer + notification desktop
```

---

### 4.3 Tracker d'Habitudes — Grain Quotidien

```sql
-- Données quotidiennes (équivalent "Tracker d'habitudes")
CREATE TABLE habitude_logs (
    id                  INTEGER PRIMARY KEY,
    date_log            TEXT    NOT NULL UNIQUE, -- ISO date "2026-05-18"
    jour_label          TEXT,                   -- "Lundi" (calculé)
    semaine_id          INTEGER REFERENCES semaines_audit(id),

    -- ── 5 habitudes core (checkboxes) ─────────────────────
    bonne_recup_8h9h    INTEGER NOT NULL DEFAULT 0, -- sommeil 8-9h
    deep_focus_90min    INTEGER NOT NULL DEFAULT 0, -- déclaratif (≠ focus_sessions)
    lecture_10min       INTEGER NOT NULL DEFAULT 0,
    sport_marche_45min  INTEGER NOT NULL DEFAULT 0,
    jeune_intermittent  INTEGER NOT NULL DEFAULT 0, -- jeûne réveil/couché -1h

    -- ── Métadonnées ────────────────────────────────────────
    status              TEXT,    -- tag libre (maladie, déplacement, etc.)
    note_libre          TEXT,
    created_at          TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_hablog_semaine ON habitude_logs(semaine_id);

-- Vue : score de progression quotidien (équivalent formule "Progression")
CREATE VIEW v_progression_quotidienne AS
SELECT
    date_log,
    semaine_id,
    (bonne_recup_8h9h + deep_focus_90min + lecture_10min
     + sport_marche_45min + jeune_intermittent)        AS score_5,  -- /5
    ROUND(100.0 * (bonne_recup_8h9h + deep_focus_90min + lecture_10min
     + sport_marche_45min + jeune_intermittent) / 5.0, 1) AS pct,
    CASE
        WHEN (bonne_recup_8h9h + deep_focus_90min + lecture_10min
              + sport_marche_45min + jeune_intermittent) = 5 THEN 'S'
        WHEN (bonne_recup_8h9h + deep_focus_90min + lecture_10min
              + sport_marche_45min + jeune_intermittent) >= 4 THEN 'A'
        WHEN (bonne_recup_8h9h + deep_focus_90min + lecture_10min
              + sport_marche_45min + jeune_intermittent) >= 3 THEN 'B'
        WHEN (bonne_recup_8h9h + deep_focus_90min + lecture_10min
              + sport_marche_45min + jeune_intermittent) >= 2 THEN 'C'
        ELSE 'D'
    END                                                 AS rank
FROM habitude_logs;
```

---

### 4.4 Vigueur — Métriques Sportives (Intervals.icu)

```sql
-- Métriques sportives journalières (déjà partiellement implémenté)
CREATE TABLE vigueur_entries (
    id              INTEGER PRIMARY KEY,
    date_entry      TEXT    NOT NULL UNIQUE, -- ISO date
    ctl             REAL,
    atl             REAL,
    tsb             REAL,                    -- CTL - ATL
    tss             REAL,
    vo2max          REAL,
    distance_km     REAL,
    moving_time_min REAL,
    source          TEXT    NOT NULL DEFAULT 'intervals.icu',
    fetched_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_vigueur_date ON vigueur_entries(date_entry DESC);

-- Historique Luc-Léger (mesures VO2max terrain)
CREATE TABLE luc_leger_tests (
    id          INTEGER PRIMARY KEY,
    date_test   TEXT    NOT NULL,
    palier      REAL    NOT NULL,              -- ex: 15.5
    vma         REAL,                          -- vitesse maximale aérobie km/h
    vo2max_calc REAL,                          -- (palier × 6.65 - 35.8) × 0.95 + 0.182
    note        TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
```

---

### 4.5 Temps d'Écran — Samsung ADB

```sql
-- Sessions d'apps individuelles (déjà implémenté dans screen_time_sessions.json)
CREATE TABLE screen_sessions (
    id               INTEGER PRIMARY KEY,
    package          TEXT    NOT NULL,
    app_name         TEXT    NOT NULL,
    session_start    TEXT    NOT NULL,  -- ISO datetime
    session_end      TEXT    NOT NULL,
    duration_seconds REAL    NOT NULL,
    semaine_id       INTEGER REFERENCES semaines_audit(id),
    UNIQUE (package, session_start)    -- clé de déduplication ADB
);
CREATE INDEX idx_screen_start ON screen_sessions(session_start DESC);
```

---

### 4.6 Finance

```sql
-- Comptes bancaires/investissement
CREATE TABLE comptes (
    id           INTEGER PRIMARY KEY,
    source       TEXT NOT NULL,  -- 'cmb' | 'revolut' | 'fortuneo' | 'linxea'
    type_compte  TEXT NOT NULL,  -- 'cheques' | 'livret' | 'lep' | 'pea' | 'av' | 'epargne' | 'pocket'
    libelle      TEXT NOT NULL,
    classe_actif TEXT NOT NULL
                  CHECK (classe_actif IN ('liquidites','livrets','actions','fonds_euros','immobilier')),
    actif        INTEGER NOT NULL DEFAULT 1
);

-- Snapshots de solde (source : soldes.yaml)
CREATE TABLE soldes_comptes (
    id            INTEGER PRIMARY KEY,
    compte_id     INTEGER NOT NULL REFERENCES comptes(id),
    date_snapshot TEXT    NOT NULL,
    solde         REAL    NOT NULL,
    semaine_id    INTEGER REFERENCES semaines_audit(id),
    UNIQUE (compte_id, date_snapshot)
);

-- Transactions bancaires (source : CSV CMB/Fortuneo/Revolut)
CREATE TABLE transactions (
    id         INTEGER PRIMARY KEY,
    date_op    TEXT    NOT NULL,
    libelle    TEXT    NOT NULL,
    montant    REAL    NOT NULL,  -- positif = crédit, négatif = débit
    source     TEXT    NOT NULL,  -- 'cmb' | 'revolut:Current' | 'fortuneo'
    compte_id  INTEGER REFERENCES comptes(id),
    categorie  TEXT    NOT NULL DEFAULT 'non_categorise'
                CHECK (categorie IN ('revenus','fixes','variables',
                       'epargne_investissement','virements_internes',
                       'virements_internes_revolut','non_categorise')),
    UNIQUE (date_op, libelle, montant, source)  -- déduplication import
);
CREATE INDEX idx_tx_date ON transactions(date_op DESC);
CREATE INDEX idx_tx_cat  ON transactions(categorie);

-- Positions de portefeuille Linxea XLSX
CREATE TABLE positions_investissement (
    id             INTEGER PRIMARY KEY,
    date_snapshot  TEXT    NOT NULL,
    compte_id      INTEGER NOT NULL REFERENCES comptes(id),
    categorie      TEXT,    -- "Unités de compte" | "Fonds en euros"
    support        TEXT    NOT NULL,
    nb_parts       REAL,
    cotation       REAL,
    valeur         REAL    NOT NULL,
    plus_value     REAL,
    perf_ytd       TEXT,
    UNIQUE (date_snapshot, compte_id, support)
);

-- Budget mensuel théorique (source : budget.yaml)
CREATE TABLE budgets_mensuels (
    id             INTEGER PRIMARY KEY,
    mois_reference TEXT    NOT NULL UNIQUE,  -- "2026-05"
    total_revenus  REAL    NOT NULL,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE revenus_budget (
    id        INTEGER PRIMARY KEY,
    budget_id INTEGER NOT NULL REFERENCES budgets_mensuels(id),
    nom       TEXT    NOT NULL,
    montant   REAL    NOT NULL
);

CREATE TABLE depenses_budget (
    id            INTEGER PRIMARY KEY,
    budget_id     INTEGER NOT NULL REFERENCES budgets_mensuels(id),
    categorie     TEXT    NOT NULL,
    nom           TEXT    NOT NULL,
    montant       REAL    NOT NULL,
    suivi_mensuel INTEGER NOT NULL DEFAULT 0,
    detail        TEXT
);
```

---

### 4.7 FORGE & LOGOS

```sql
-- Séquences de mode (UTC / Entreprise) — source : BLUEPRINT
CREATE TABLE sequences_mode (
    id          INTEGER PRIMARY KEY,
    numero      INTEGER NOT NULL,
    lieu        TEXT    NOT NULL CHECK (lieu IN ('UTC','Entreprise')),
    date_debut  TEXT    NOT NULL,  -- ISO date
    date_fin    TEXT    NOT NULL
);

-- Objectifs (FORGE / LOGOS)
CREATE TABLE objectifs (
    id                     INTEGER PRIMARY KEY,
    titre                  TEXT    NOT NULL,
    pilier                 TEXT    NOT NULL
                            CHECK (pilier IN ('FORGE','LOGOS','VIGUEUR','RESONNANCE','SYSTEME')),
    statut                 TEXT    NOT NULL DEFAULT 'actif'
                            CHECK (statut IN ('actif','en_pause','termine','abandonne')),
    date_cible             TEXT,
    description            TEXT,
    niveau_energie_requis  INTEGER DEFAULT 3 CHECK (niveau_energie_requis BETWEEN 1 AND 5),
    created_at             TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at             TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Tâches (To Do — Action Immédiate)
CREATE TABLE taches (
    id            INTEGER PRIMARY KEY,
    titre         TEXT    NOT NULL,
    objectif_id   INTEGER REFERENCES objectifs(id),
    priorite      INTEGER NOT NULL DEFAULT 3 CHECK (priorite BETWEEN 1 AND 5),
    statut        TEXT    NOT NULL DEFAULT 'todo'
                   CHECK (statut IN ('todo','en_cours','fait','annule')),
    date_echeance TEXT,
    completed_at  TEXT,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_taches_priorite ON taches(priorite, statut);

-- Bibliothèque (LOGOS)
CREATE TABLE bibliotheque (
    id             INTEGER PRIMARY KEY,
    titre          TEXT    NOT NULL,
    auteur         TEXT,
    type_ressource TEXT    CHECK (type_ressource IN ('livre','article','cours','video','podcast','autre')),
    statut         TEXT    NOT NULL DEFAULT 'backlog'
                    CHECK (statut IN ('backlog','en_cours','termine','abandonne')),
    date_debut     TEXT,
    date_fin       TEXT,
    note_perso     TEXT,
    lien           TEXT,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Cursus LOGOS (GPA / Cours UTC)
CREATE TABLE cours_utc (
    id         INTEGER PRIMARY KEY,
    semestre   TEXT    NOT NULL,  -- "A23 (TC01)"
    code       TEXT    NOT NULL,
    intitule   TEXT    NOT NULL,
    type_uv    TEXT,              -- "CS" | "TM" | "HM" | "EC"
    credits    INTEGER,
    note       TEXT,              -- "A" | "B+" | "C" | …
    UNIQUE (semestre, code)
);
```

---

### 4.8 RÉSONNANCE

```sql
-- Feedback hebdomadaire
CREATE TABLE feedback_hebdo (
    id           INTEGER PRIMARY KEY,
    semaine_id   INTEGER NOT NULL UNIQUE REFERENCES semaines_audit(id),
    score_global INTEGER CHECK (score_global BETWEEN 1 AND 10),
    wins         TEXT,   -- ce qui a bien marché
    blocages     TEXT,
    ajustement   TEXT,
    elan         INTEGER CHECK (elan BETWEEN 1 AND 5),
    created_at   TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Journal "En cas de coup dur"
CREATE TABLE logs_coup_dur (
    id           INTEGER PRIMARY KEY,
    date_log     TEXT    NOT NULL DEFAULT (date('now')),
    contexte     TEXT,
    emotion      TEXT,
    action_prise TEXT,
    lecon        TEXT,
    semaine_id   INTEGER REFERENCES semaines_audit(id)
);
```

---

## 5. Vues SQL — Query Layer (équivalent des formules Notion)

```sql
-- Friction Score hebdomadaire
-- Reproduit la formule "Friction (1-10)" du Journal de Bord
CREATE VIEW v_friction_hebdo AS
SELECT
    sa.id,
    sa.week_start,
    -- Composante VIGUEUR : TSB < -15 = fatigue → friction haute
    CASE WHEN COALESCE(sa.tsb, 0) < -15 THEN 2
         WHEN COALESCE(sa.tsb, 0) < 0   THEN 1
         ELSE 0 END                                          AS friction_tsb,
    -- Composante FOCUS : < 300min = sous objectif
    CASE WHEN COALESCE(sa.deep_focus_min, 0) < 180 THEN 2
         WHEN COALESCE(sa.deep_focus_min, 0) < 300 THEN 1
         ELSE 0 END                                          AS friction_focus,
    -- Composante HABITUDES : < 3/5 jours = dérive
    CASE WHEN COALESCE(sa.sessions_sport, 0) < 3 THEN 2
         WHEN COALESCE(sa.sessions_sport, 0) < 4 THEN 1
         ELSE 0 END                                          AS friction_sport,
    -- Score écran : > 300min/semaine = alerte
    CASE WHEN COALESCE(sa.screen_time_min, 0) > 300 THEN 2
         WHEN COALESCE(sa.screen_time_min, 0) > 210 THEN 1
         ELSE 0 END                                          AS friction_ecran
FROM semaines_audit sa;

-- Score VIGUEUR hebdo complet
CREATE VIEW v_vigueur_hebdo AS
SELECT
    sa.week_start,
    sa.week_label,
    AVG(ve.ctl)          AS ctl_moy,
    AVG(ve.atl)          AS atl_moy,
    AVG(ve.tsb)          AS tsb_moy,
    SUM(ve.tss)          AS tss_total,
    MAX(ve.vo2max)       AS vo2max,
    SUM(ve.distance_km)  AS distance_km,
    sa.screen_time_min,
    sa.deep_focus_min
FROM semaines_audit sa
LEFT JOIN vigueur_entries ve
    ON ve.date_entry >= sa.week_start
    AND ve.date_entry < date(sa.week_start, '+7 days')
GROUP BY sa.id
ORDER BY sa.week_start DESC;

-- Net worth total (snapshot le plus récent par compte)
CREATE VIEW v_net_worth_actuel AS
SELECT
    c.source, c.libelle, c.classe_actif,
    sc.solde, sc.date_snapshot
FROM soldes_comptes sc
JOIN comptes c ON sc.compte_id = c.id
WHERE sc.date_snapshot = (
    SELECT MAX(date_snapshot) FROM soldes_comptes sc2
    WHERE sc2.compte_id = sc.compte_id
) AND c.actif = 1;

-- Taux de complétion habitudes par semaine
CREATE VIEW v_habitudes_hebdo AS
SELECT
    sa.week_start,
    COUNT(hl.id)                    AS jours_loggues,
    SUM(hl.bonne_recup_8h9h)        AS nuits_ok,
    SUM(hl.deep_focus_90min)        AS focus_ok,
    SUM(hl.lecture_10min)           AS lecture_ok,
    SUM(hl.sport_marche_45min)      AS sport_ok,
    SUM(hl.jeune_intermittent)      AS jeune_ok,
    ROUND(100.0 * (
        SUM(hl.bonne_recup_8h9h) + SUM(hl.deep_focus_90min) +
        SUM(hl.lecture_10min) + SUM(hl.sport_marche_45min) +
        SUM(hl.jeune_intermittent)
    ) / (5.0 * COUNT(hl.id)), 1)    AS taux_global_pct
FROM semaines_audit sa
LEFT JOIN habitude_logs hl ON hl.semaine_id = sa.id
GROUP BY sa.id
ORDER BY sa.week_start DESC;
```

---

## 6. Architecture Cible — Composants à Créer

```
DynaStasie/system_audit/
│
├── db/
│   ├── schema.sql            ← DDL complet de ce document (Phase 1)
│   ├── migrations/
│   │   └── 001_initial.sql
│   └── dynastasie.db         ← fichier SQLite (hors git, chiffré)
│
├── core/                     ← EXISTANT
│   ├── intervals_client.py   ✓ → alimente vigueur_entries
│   ├── finance_collector.py  ✓ → alimente transactions, soldes_comptes
│   ├── finance_viz.py        ✓ → lecture read-only sur SQLite (Phase 2)
│   ├── screen_time_client.py ✓ → alimente screen_sessions
│   ├── screen_time_store.py  ✓ → à migrer vers SQLite
│   └── notion_api.py         ✓ → write-only vers Notion (inchangé)
│
├── bots/                     ← EXISTANT + NOUVEAU
│   ├── vigueur_bot.py        ✓ → intervals → vigueur_entries + semaines_audit
│   ├── logos_bot.py          ✓ → screen_time → screen_sessions + semaines_audit
│   ├── focus_bot.py          ✗ → À CRÉER : remplace bot Discord WRK
│   └── stasie_bot.py         ✗ → À ÉTOFFER : orchestrateur central
│
├── scripts/
│   ├── arkea_setup.py        ✓
│   └── check_discrepancy.py  ✓
│
└── data/
    ├── budget.yaml           ✓ → import vers budgets_mensuels
    └── categories.yaml       ✓ → règles de catégorisation (RAM)
```

---

## 7. Comparatif Notion → SQLite Local

| Composant Notion | Mécanisme Notion | Équivalent Local |
|---|---|---|
| Journal de Bord | BDD Notion, rollups auto | `semaines_audit` + vues SQL |
| Productivité WRK v.2 | Bot Discord → Notion API | `focus_sessions` + `focus_bot.py` CLI |
| Tracker d'habitudes | Saisie manuelle Notion | `habitude_logs` + formulaire CLI/TUI |
| Bouton "Sync health data" | Déclenche bot Intervals.icu | `vigueur_bot.py` (déjà existant) |
| Bouton "Sync screen time" | Déclenche bot ADB | `logos_bot.py` (déjà existant) |
| Bouton "Sync finance" | Déclenche import CSV | `finance_collector.py` (déjà existant) |
| Formule "Friction (1-10)" | Notion formula | Vue SQL `v_friction_hebdo` |
| Formule "Seuils d'alerte" | Notion formula | Vue SQL + fonction Python |
| Rollup "Deep focus (Min)" | SUM sur relation | Vue SQL `v_deep_focus_hebdo` |
| Rollups habitudes (4x) | COUNT sur relation | Vue SQL `v_habitudes_hebdo` |
| Mode UTC/Entreprise | BDD "Mode" | `sequences_mode` + lookup date |

---

## 8. Règles Métier Critiques (à implémenter en Phase 1)

> **R1 — Unicité semaine ISO :** `semaines_audit.week_start` est la clé naturelle du système. Toute insertion dans `habitude_logs` ou `focus_sessions` doit résoudre le `semaine_id` correspondant (créer la semaine si elle n'existe pas).

> **R2 — Focus déclaratif vs mesuré :** `habitude_logs.deep_focus_90min` (checkbox intention) et `focus_sessions.duree_min` (temps réel) sont deux mesures **complémentaires**. Le score de friction utilise les deux : la checkbox valide le comportement, les minutes valident l'intensité.

> **R3 — Déduplication imports :** Chaque parseur CSV (CMB, Fortuneo, Revolut) utilise `UNIQUE (date_op, libelle, montant, source)`. Chaque session ADB utilise `UNIQUE (package, session_start)`. Les imports sont donc idempotents — re-lancer n'écrase jamais.

> **R4 — Cascade semaine :** Après toute sync (vigueur, screen, finance, focus, habits), `semaines_audit` doit être mis à jour avec les agrégats recalculés depuis les vues. L'ordre d'exécution : données brutes d'abord, hub ensuite.

> **R5 — Mode actif :** Le mode (`UTC` | `Entreprise`) est dérivé de `sequences_mode` à la date du jour. Il conditionne les seuils d'alerte du Friction Score (en mode UTC : focus > 300min/semaine visé ; en mode Entreprise : 150min suffisent).

> **R6 — Focus sessions sans Discord :** Le `focus_bot.py` local doit implémenter la même logique que le bot Prométhée : horodatage start/stop, calcul durée, auto-rattachement à la semaine courante. Le `channel` vaut `'local'` par défaut.

---

## 9. Gaps et Prochaines Phases

| Gap | Priorité | Action Phase 1 |
|---|---|---|
| `db/schema.sql` + migration | **P0** | Écrire et versionner le DDL de ce doc |
| `core/db.py` — couche d'accès SQLite | **P0** | Connection pool, helpers upsert |
| `focus_bot.py` — CLI timer local | **P1** | `start` / `stop` / `status` / `week` |
| Migration `screen_time_sessions.json` → SQLite | **P1** | Script one-shot |
| Import `budgets_mensuels` depuis `budget.yaml` | **P1** | Script one-shot |
| Import `sequences_mode` depuis BLUEPRINT | **P2** | Data seed manuel |
| Formule Friction Score Python | **P2** | Reproduire formule Notion en Python |
| Chiffrement SQLite (SQLCipher) | **P2** | Données patrimoniales sensibles |
| Dashboard HTML lecture SQLite (replace Notion) | **P3** | Étendre `finance_viz.py` |
| `bibliotheque` peuplement initial | **P3** | Export Notion "Mes Lectures" → import |
| Plans d'entraînement VIGUEUR | **P3** | Modèle séances (3 BDD Notion → 1 table) |

---

*Ce document est la spécification de référence pour la Phase 1 : `db/schema.sql`, `core/db.py`, `focus_bot.py`.*
