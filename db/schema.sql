-- DynaStasie — SQLite Schema v1
-- Source : PHASE_0_ARCH_MAPPING.md
-- Grain central : semaine ISO (lundi)
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- ─────────────────────────────────────────────────────────────────
-- HUB CENTRAL
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS semaines_audit (
    id                      INTEGER PRIMARY KEY,
    week_start              TEXT    NOT NULL UNIQUE, -- ISO "2026-05-18"
    week_label              TEXT    NOT NULL,        -- "Audit S21 – 18/05/2026"

    -- VIGUEUR / Intervals.icu
    ctl                     REAL,
    atl                     REAL,
    tsb                     REAL,
    tss                     REAL,
    ctl_delta               REAL,
    vo2max                  REAL,
    distance_km             REAL,
    temps_sport_min         REAL,

    -- TEMPS ÉCRAN / Samsung ADB
    screen_time_min         REAL,
    top_apps_text           TEXT,

    -- FINANCE
    capital_eur             REAL,
    investissement_pea      INTEGER DEFAULT 0,
    av_fonds_euros          INTEGER DEFAULT 0,
    av_uc_diversifies       INTEGER DEFAULT 0,

    -- RÉSONNANCE
    social                  TEXT CHECK (social IN ('Connecté/Ressourcé','Isolé',NULL)),
    pivot                   TEXT,

    -- ROLLUPS calculés (cascade depuis focus_sessions + habitude_logs)
    deep_focus_min          REAL,
    nuits_bonne_recup       INTEGER,
    sessions_lecture        INTEGER,
    sessions_sport          INTEGER,
    sessions_jeune          INTEGER,
    friction_score          REAL,   -- score semaine 0-100 (100=parfait)
    hrv_delta_s1            REAL,   -- delta HRV médiane vs semaine précédente
    alertes_json            TEXT,

    -- META
    mode_actif              TEXT CHECK (mode_actif IN ('UTC','Entreprise')),
    notion_page_id          TEXT,
    created_at              TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at              TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS logs_systeme (
    id            INTEGER PRIMARY KEY,
    timestamp     TEXT    NOT NULL DEFAULT (datetime('now')),
    type_sync     TEXT    NOT NULL
                   CHECK (type_sync IN ('vigueur','screen_time','finance','focus','habits','notion','mode')),
    source        TEXT,
    semaine_id    INTEGER REFERENCES semaines_audit(id),
    statut        TEXT    NOT NULL CHECK (statut IN ('ok','erreur','partiel')),
    message       TEXT,
    payload_json  TEXT
);
CREATE INDEX IF NOT EXISTS idx_logs_ts   ON logs_systeme(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_logs_type ON logs_systeme(type_sync);

-- ─────────────────────────────────────────────────────────────────
-- FOCUS — Productivité WRK v.2 (remplace bot Discord Prométhée)
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS focus_sessions (
    id                  INTEGER PRIMARY KEY,
    numero_session      INTEGER UNIQUE,
    date_session        TEXT    NOT NULL,
    heure_debut         TEXT    NOT NULL,
    heure_fin           TEXT,
    duree_min           REAL,
    heures_manuelles    REAL,
    channel             TEXT    DEFAULT 'local',
    source              TEXT    NOT NULL DEFAULT 'local'
                         CHECK (source IN ('discord_wrk','local_cli','manual')),
    semaine_id          INTEGER REFERENCES semaines_audit(id),
    created_at          TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (date_session, heure_debut, source)
);
CREATE INDEX IF NOT EXISTS idx_focus_date ON focus_sessions(date_session DESC);

CREATE VIEW IF NOT EXISTS v_deep_focus_hebdo AS
SELECT
    semaine_id,
    COUNT(*)                                                           AS nb_sessions,
    ROUND(SUM(COALESCE(heures_manuelles * 60, duree_min)), 1)         AS minutes_totales,
    ROUND(SUM(COALESCE(heures_manuelles * 60, duree_min)) / 60.0, 2) AS heures_decimales
FROM focus_sessions
GROUP BY semaine_id;

-- ─────────────────────────────────────────────────────────────────
-- HABITUDES — Tracker quotidien (grain : jour)
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS habitude_logs (
    id                  INTEGER PRIMARY KEY,
    date_log            TEXT    NOT NULL UNIQUE,
    jour_label          TEXT,
    semaine_id          INTEGER REFERENCES semaines_audit(id),

    bonne_recup_8h9h    INTEGER NOT NULL DEFAULT 0,
    deep_focus_90min    INTEGER NOT NULL DEFAULT 0,
    lecture_10min       INTEGER NOT NULL DEFAULT 0,
    sport_marche_45min  INTEGER NOT NULL DEFAULT 0,
    jeune_intermittent  INTEGER NOT NULL DEFAULT 0,

    status              TEXT,
    note_libre          TEXT,
    created_at          TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_hablog_semaine ON habitude_logs(semaine_id);

CREATE VIEW IF NOT EXISTS v_progression_quotidienne AS
SELECT
    date_log,
    semaine_id,
    (bonne_recup_8h9h + deep_focus_90min + lecture_10min
     + sport_marche_45min + jeune_intermittent)                           AS score_5,
    ROUND(100.0 * (bonne_recup_8h9h + deep_focus_90min + lecture_10min
     + sport_marche_45min + jeune_intermittent) / 5.0, 1)                AS pct,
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
    END                                                                   AS rank
FROM habitude_logs;

-- ─────────────────────────────────────────────────────────────────
-- VIGUEUR — Intervals.icu
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS vigueur_entries (
    id              INTEGER PRIMARY KEY,
    date_entry      TEXT    NOT NULL UNIQUE,
    ctl             REAL,
    atl             REAL,
    tsb             REAL,
    tss             REAL,
    vo2max          REAL,
    distance_km     REAL,
    moving_time_min REAL,
    hrv             REAL,
    rhr             REAL,
    sleep_min       REAL,
    steps           INTEGER,
    source          TEXT    NOT NULL DEFAULT 'intervals.icu',
    fetched_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_vigueur_date ON vigueur_entries(date_entry DESC);

CREATE TABLE IF NOT EXISTS luc_leger_tests (
    id          INTEGER PRIMARY KEY,
    date_test   TEXT    NOT NULL,
    palier      REAL    NOT NULL,
    vma         REAL,
    vo2max_calc REAL,
    note        TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ─────────────────────────────────────────────────────────────────
-- TEMPS ÉCRAN — Samsung ADB
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS screen_sessions (
    id               INTEGER PRIMARY KEY,
    package          TEXT    NOT NULL,
    app_name         TEXT    NOT NULL,
    session_start    TEXT    NOT NULL,
    session_end      TEXT    NOT NULL,
    duration_seconds REAL    NOT NULL,
    semaine_id       INTEGER REFERENCES semaines_audit(id),
    UNIQUE (package, session_start)
);
CREATE INDEX IF NOT EXISTS idx_screen_start ON screen_sessions(session_start DESC);

-- ─────────────────────────────────────────────────────────────────
-- FINANCE
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS comptes (
    id           INTEGER PRIMARY KEY,
    source       TEXT NOT NULL,
    type_compte  TEXT NOT NULL,
    libelle      TEXT NOT NULL,
    classe_actif TEXT NOT NULL
                  CHECK (classe_actif IN ('liquidites','livrets','actions','fonds_euros','immobilier')),
    actif        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS soldes_comptes (
    id            INTEGER PRIMARY KEY,
    compte_id     INTEGER NOT NULL REFERENCES comptes(id),
    date_snapshot TEXT    NOT NULL,
    solde         REAL    NOT NULL,
    semaine_id    INTEGER REFERENCES semaines_audit(id),
    UNIQUE (compte_id, date_snapshot)
);

CREATE TABLE IF NOT EXISTS transactions (
    id         INTEGER PRIMARY KEY,
    date_op    TEXT    NOT NULL,
    libelle    TEXT    NOT NULL,
    montant    REAL    NOT NULL,
    source     TEXT    NOT NULL,
    compte_id  INTEGER REFERENCES comptes(id),
    categorie  TEXT    NOT NULL DEFAULT 'non_categorise'
                CHECK (categorie IN ('revenus','fixes','variables',
                       'epargne_investissement','virements_internes',
                       'virements_internes_revolut','non_categorise')),
    UNIQUE (date_op, libelle, montant, source)
);
CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(date_op DESC);
CREATE INDEX IF NOT EXISTS idx_tx_cat  ON transactions(categorie);

CREATE TABLE IF NOT EXISTS positions_investissement (
    id             INTEGER PRIMARY KEY,
    date_snapshot  TEXT    NOT NULL,
    compte_id      INTEGER NOT NULL REFERENCES comptes(id),
    categorie      TEXT,
    support        TEXT    NOT NULL,
    nb_parts       REAL,
    cotation       REAL,
    valeur         REAL    NOT NULL,
    plus_value     REAL,
    perf_ytd       TEXT,
    UNIQUE (date_snapshot, compte_id, support)
);

CREATE TABLE IF NOT EXISTS budgets_mensuels (
    id             INTEGER PRIMARY KEY,
    mois_reference TEXT    NOT NULL UNIQUE,
    total_revenus  REAL    NOT NULL,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS revenus_budget (
    id        INTEGER PRIMARY KEY,
    budget_id INTEGER NOT NULL REFERENCES budgets_mensuels(id),
    nom       TEXT    NOT NULL,
    montant   REAL    NOT NULL
);

CREATE TABLE IF NOT EXISTS depenses_budget (
    id            INTEGER PRIMARY KEY,
    budget_id     INTEGER NOT NULL REFERENCES budgets_mensuels(id),
    categorie     TEXT    NOT NULL,
    nom           TEXT    NOT NULL,
    montant       REAL    NOT NULL,
    suivi_mensuel INTEGER NOT NULL DEFAULT 0,
    detail        TEXT
);

-- ─────────────────────────────────────────────────────────────────
-- FORGE & LOGOS
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS sequences_mode (
    id          INTEGER PRIMARY KEY,
    numero      INTEGER NOT NULL,
    lieu        TEXT    NOT NULL CHECK (lieu IN ('UTC','Entreprise')),
    date_debut  TEXT    NOT NULL,
    date_fin    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS objectifs (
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

CREATE TABLE IF NOT EXISTS taches (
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
CREATE INDEX IF NOT EXISTS idx_taches_priorite ON taches(priorite, statut);

CREATE TABLE IF NOT EXISTS bibliotheque (
    id             INTEGER PRIMARY KEY,
    titre          TEXT    NOT NULL,
    auteur         TEXT,
    type_ressource TEXT CHECK (type_ressource IN ('livre','article','cours','video','podcast','autre')),
    statut         TEXT    NOT NULL DEFAULT 'backlog'
                    CHECK (statut IN ('backlog','en_cours','termine','abandonne')),
    date_debut     TEXT,
    date_fin       TEXT,
    note_perso     TEXT,
    lien           TEXT,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS cours_utc (
    id         INTEGER PRIMARY KEY,
    semestre   TEXT    NOT NULL,
    code       TEXT    NOT NULL,
    intitule   TEXT    NOT NULL,
    type_uv    TEXT,
    credits    INTEGER,
    note       TEXT,
    UNIQUE (semestre, code)
);

-- ─────────────────────────────────────────────────────────────────
-- AUDIT NARRATIF — Template hebdo Sections II–VI
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_narrative (
    id                   INTEGER PRIMARY KEY,
    semaine_id           INTEGER NOT NULL UNIQUE REFERENCES semaines_audit(id),
    -- II — ÉTAT DU SYSTÈME (STASIE)
    jauge_energie        INTEGER CHECK (jauge_energie BETWEEN 1 AND 10),
    alerte_rouge         INTEGER NOT NULL DEFAULT 0,  -- 0=NON, 1=OUI
    correction_immediate TEXT,
    -- III — PENTAGONE (réflexions par pilier)
    pentagone_vigueur    TEXT,   -- Force / Endurance / FMIR / Santé
    pentagone_logos      TEXT,   -- GPA / Veille / Huberman
    pentagone_forge      TEXT,   -- Orchestration / Nano-Sentry / Winnove
    pentagone_resonance  TEXT,   -- Service invisible / Relations / Mémoire
    pentagone_systeme    TEXT,   -- Capture & Planification / Audit habits
    -- IV — L'OMBRE (Anti-Soi)
    ombre_mediocrite     TEXT,   -- Tâche critique reportée ?
    ombre_consommateur   TEXT,   -- Écran créatif ou passif ?
    ombre_menteur        TEXT,   -- Intégrité du journal ?
    -- V — ALIGNEMENT
    alignement_fmir      TEXT,   -- Statut dossier CIRFA / FMIR
    -- VI — PLAN DE BATAILLE
    plan_priorite_unique TEXT,   -- The One Thing
    plan_ajustement_algo TEXT,   -- Ajustement friction S passée
    created_at           TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at           TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ─────────────────────────────────────────────────────────────────
-- RÉSONNANCE
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS feedback_hebdo (
    id           INTEGER PRIMARY KEY,
    semaine_id   INTEGER NOT NULL UNIQUE REFERENCES semaines_audit(id),
    score_global INTEGER CHECK (score_global BETWEEN 1 AND 10),
    wins         TEXT,
    blocages     TEXT,
    ajustement   TEXT,
    elan         INTEGER CHECK (elan BETWEEN 1 AND 5),
    created_at   TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS logs_coup_dur (
    id           INTEGER PRIMARY KEY,
    date_log     TEXT    NOT NULL DEFAULT (date('now')),
    contexte     TEXT,
    emotion      TEXT,
    action_prise TEXT,
    lecon        TEXT,
    semaine_id   INTEGER REFERENCES semaines_audit(id)
);

-- ─────────────────────────────────────────────────────────────────
-- VUES SQL — Query Layer (équivalent formules Notion)
-- ─────────────────────────────────────────────────────────────────
-- Score semaine 0-100 (100 = semaine parfaite, 9 critères équipondérés)
-- Remplace v_friction_hebdo (ancienne échelle 0-8 pénalités)
DROP VIEW IF EXISTS v_friction_hebdo;
DROP VIEW IF EXISTS v_score_semaine;
CREATE VIEW v_score_semaine AS
WITH
week_habits AS (
    SELECT
        semaine_id,
        COALESCE(SUM(lecture_10min),      0) AS lectures,
        COALESCE(SUM(sport_marche_45min), 0) AS seances
    FROM habitude_logs
    GROUP BY semaine_id
),
week_vigueur AS (
    SELECT
        sa.id                                       AS semaine_id,
        COALESCE(SUM(ve.moving_time_min), 0)        AS entrainement_min,
        COALESCE(SUM(ve.steps),           0)        AS pas_total,
        AVG(ve.sleep_min)                           AS sleep_moy,
        AVG(ve.hrv)                                 AS hrv_moy
    FROM semaines_audit sa
    LEFT JOIN vigueur_entries ve
        ON ve.date_entry >= sa.week_start
        AND ve.date_entry < date(sa.week_start, '+7 days')
    GROUP BY sa.id
),
prev_vigueur AS (
    SELECT
        sa.id       AS semaine_id,
        AVG(ve.hrv) AS hrv_moy_prev
    FROM semaines_audit sa
    LEFT JOIN vigueur_entries ve
        ON ve.date_entry >= date(sa.week_start, '-7 days')
        AND ve.date_entry <  sa.week_start
    GROUP BY sa.id
),
week_ecran AS (
    -- Brawl Stars + Snapchat uniquement, seuil 210 min/semaine
    SELECT
        sa.id AS semaine_id,
        ROUND(COALESCE(SUM(ss.duration_seconds), 0) / 60.0, 1) AS screen_distraction_min
    FROM semaines_audit sa
    LEFT JOIN screen_sessions ss
        ON substr(ss.session_start, 1, 10) >= sa.week_start
        AND substr(ss.session_start, 1, 10) < date(sa.week_start, '+7 days')
        AND ss.package IN ('com.supercell.brawlstars', 'com.snapchat.android')
    GROUP BY sa.id
)
SELECT
    sa.id,
    sa.week_start,
    -- métriques brutes (utiles pour l'affichage)
    COALESCE(wh.lectures,              0) AS lectures,
    COALESCE(wh.seances,               0) AS seances,
    COALESCE(sa.deep_focus_min,        0) AS deep_focus_min,
    COALESCE(wv.entrainement_min,      0) AS entrainement_min,
    COALESCE(wv.pas_total,             0) AS pas_total,
    COALESCE(we.screen_distraction_min,0) AS screen_distraction_min,
    sa.ctl_delta,
    wv.sleep_moy,
    wv.hrv_moy,
    pv.hrv_moy_prev,
    sa.social,
    -- seuils binaires (1 = critère validé)
    CASE WHEN COALESCE(wh.lectures, 0) > 6                                              THEN 1 ELSE 0 END AS ok_lecture,
    CASE WHEN COALESCE(wh.seances,  0) >= 6                                             THEN 1 ELSE 0 END AS ok_seances,
    CASE WHEN sa.social = 'Connecté/Ressourcé'                                          THEN 1 ELSE 0 END AS ok_social,
    CASE WHEN COALESCE(sa.deep_focus_min,   0) > 630                                    THEN 1 ELSE 0 END AS ok_deep_focus,
    CASE WHEN COALESCE(wv.entrainement_min, 0) >= 420                                   THEN 1 ELSE 0 END AS ok_entrainement,
    CASE WHEN COALESCE(wv.pas_total,        0) >= 70000                                 THEN 1 ELSE 0 END AS ok_pas,
    CASE WHEN COALESCE(we.screen_distraction_min, 0) <= 210                             THEN 1 ELSE 0 END AS ok_ecran,
    CASE WHEN COALESCE(sa.ctl_delta, 0) > 0                                             THEN 1 ELSE 0 END AS ok_ctl_delta,
    CASE WHEN COALESCE(wv.sleep_moy, 0) >= 450
             AND (pv.hrv_moy_prev IS NULL
                  OR COALESCE(wv.hrv_moy, 0) > COALESCE(pv.hrv_moy_prev, 0))           THEN 1 ELSE 0 END AS ok_sommeil_hrv,
    -- score final 0-100
    ROUND(100.0 * (
        CASE WHEN COALESCE(wh.lectures, 0) > 6                                          THEN 1 ELSE 0 END +
        CASE WHEN COALESCE(wh.seances,  0) >= 6                                         THEN 1 ELSE 0 END +
        CASE WHEN sa.social = 'Connecté/Ressourcé'                                      THEN 1 ELSE 0 END +
        CASE WHEN COALESCE(sa.deep_focus_min,   0) > 630                                THEN 1 ELSE 0 END +
        CASE WHEN COALESCE(wv.entrainement_min, 0) >= 420                               THEN 1 ELSE 0 END +
        CASE WHEN COALESCE(wv.pas_total,        0) >= 70000                             THEN 1 ELSE 0 END +
        CASE WHEN COALESCE(we.screen_distraction_min, 0) <= 210                         THEN 1 ELSE 0 END +
        CASE WHEN COALESCE(sa.ctl_delta, 0) > 0                                         THEN 1 ELSE 0 END +
        CASE WHEN COALESCE(wv.sleep_moy, 0) >= 450
                 AND (pv.hrv_moy_prev IS NULL
                      OR COALESCE(wv.hrv_moy, 0) > COALESCE(pv.hrv_moy_prev, 0))       THEN 1 ELSE 0 END
    ) / 9.0, 1) AS score_semaine
FROM semaines_audit sa
LEFT JOIN week_habits  wh ON wh.semaine_id = sa.id
LEFT JOIN week_vigueur wv ON wv.semaine_id = sa.id
LEFT JOIN prev_vigueur pv ON pv.semaine_id = sa.id
LEFT JOIN week_ecran   we ON we.semaine_id = sa.id;

DROP VIEW IF EXISTS v_vigueur_hebdo;
CREATE VIEW v_vigueur_hebdo AS
SELECT
    sa.id,
    sa.week_start,
    sa.week_label,
    AVG(ve.ctl)              AS ctl_moy,
    AVG(ve.atl)              AS atl_moy,
    AVG(ve.tsb)              AS tsb_moy,
    SUM(ve.tss)              AS tss_total,
    MAX(ve.vo2max)           AS vo2max,
    SUM(ve.distance_km)      AS distance_km,
    SUM(ve.moving_time_min)  AS moving_time_min,
    AVG(ve.hrv)              AS hrv_moy,
    AVG(ve.rhr)              AS rhr_moy,
    AVG(ve.sleep_min)        AS sleep_moy,
    sa.screen_time_min,
    sa.deep_focus_min
FROM semaines_audit sa
LEFT JOIN vigueur_entries ve
    ON ve.date_entry >= sa.week_start
    AND ve.date_entry < date(sa.week_start, '+7 days')
GROUP BY sa.id
ORDER BY sa.week_start DESC;

-- ─────────────────────────────────────────────────────────────────
-- POWENS — Open Banking tokens (chiffrés Fernet en production)
-- ─────────────────────────────────────────────────────────────────
-- ─────────────────────────────────────────────────────────────────
-- CALENDRIER — Événements importés (ICS / CSV)
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS evenements_calendrier (
    id          INTEGER PRIMARY KEY,
    titre       TEXT    NOT NULL,
    date_debut  TEXT    NOT NULL,  -- ISO "2026-06-01"
    date_fin    TEXT,
    source      TEXT    NOT NULL DEFAULT 'import'
                        CHECK (source IN ('ics','csv','manual')),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(titre, date_debut, source)
);
CREATE INDEX IF NOT EXISTS idx_events_cal_date ON evenements_calendrier(date_debut);

-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS powens_credentials (
    id              INTEGER PRIMARY KEY,
    access_token    TEXT    NOT NULL,  -- chiffré Fernet en prod, brut en sandbox
    connection_ids  TEXT    NOT NULL DEFAULT '[]',  -- JSON array des id_connection Powens
    expires_at      TEXT,
    last_sync       TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ─────────────────────────────────────────────────────────────────
-- RÉSONNANCE — Audits trimestriel & annuel
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_trimestriel (
    id                  INTEGER PRIMARY KEY,
    saison              TEXT    NOT NULL
                         CHECK (saison IN ('Hiver','Printemps','Été','Automne')),
    annee               INTEGER NOT NULL,
    p1_accomplissements TEXT,
    p1_burnout          TEXT,
    p1_energie          TEXT,
    p2_direction        TEXT,
    p2_piliers          TEXT,
    p2_intentions       TEXT,
    p3_concretisation   TEXT,
    p3_frictions        TEXT,
    p3_echelle          TEXT,
    p4_solutions        TEXT,
    p4_non_negotiable   TEXT,
    created_at          TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at          TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(saison, annee)
);

CREATE TABLE IF NOT EXISTS audit_annuel (
    id          INTEGER PRIMARY KEY,
    annee       INTEGER NOT NULL UNIQUE,
    date_audit  TEXT,
    theme1      TEXT,
    theme2      TEXT,
    theme3      TEXT,
    theme4      TEXT,
    conclusion  TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ─────────────────────────────────────────────────────────────────
-- RÉSONNANCE — Notes pour trop tard
-- ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS npt_personnes (
    id          INTEGER PRIMARY KEY,
    prenom      TEXT    NOT NULL,
    nom         TEXT    NOT NULL DEFAULT '',
    liens       TEXT    NOT NULL DEFAULT '',  -- comma-separated: "Famille,Amis"
    etat        TEXT    NOT NULL DEFAULT 'En vie et proche'
                        CHECK (etat IN ('En vie et proche', 'En vie et distant', 'Mort')),
    proximite   INTEGER,                      -- 0–100
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS npt_notes (
    id          INTEGER PRIMARY KEY,
    personne_id INTEGER NOT NULL REFERENCES npt_personnes(id) ON DELETE CASCADE,
    date_note   TEXT,                         -- ISO "2026-05-23", NULL si non daté
    contenu     TEXT    NOT NULL,
    source      TEXT    NOT NULL DEFAULT 'manual'
                        CHECK (source IN ('manual', 'notion')),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_npt_notes_personne ON npt_notes(personne_id, date_note DESC);

CREATE VIEW IF NOT EXISTS v_net_worth_actuel AS
SELECT
    c.source, c.libelle, c.classe_actif,
    sc.solde, sc.date_snapshot
FROM soldes_comptes sc
JOIN comptes c ON sc.compte_id = c.id
WHERE sc.date_snapshot = (
    SELECT MAX(date_snapshot) FROM soldes_comptes sc2
    WHERE sc2.compte_id = sc.compte_id
) AND c.actif = 1;

CREATE VIEW IF NOT EXISTS v_habitudes_hebdo AS
SELECT
    sa.id,
    sa.week_start,
    COUNT(hl.id)                    AS jours_loggues,
    SUM(hl.bonne_recup_8h9h)        AS nuits_ok,
    SUM(hl.deep_focus_90min)        AS focus_ok,
    SUM(hl.lecture_10min)           AS lecture_ok,
    SUM(hl.sport_marche_45min)      AS sport_ok,
    SUM(hl.jeune_intermittent)      AS jeune_ok,
    ROUND(100.0 * (
        COALESCE(SUM(hl.bonne_recup_8h9h), 0) +
        COALESCE(SUM(hl.deep_focus_90min), 0) +
        COALESCE(SUM(hl.lecture_10min), 0) +
        COALESCE(SUM(hl.sport_marche_45min), 0) +
        COALESCE(SUM(hl.jeune_intermittent), 0)
    ) / (5.0 * NULLIF(COUNT(hl.id), 0)), 1) AS taux_global_pct
FROM semaines_audit sa
LEFT JOIN habitude_logs hl ON hl.semaine_id = sa.id
GROUP BY sa.id
ORDER BY sa.week_start DESC;
