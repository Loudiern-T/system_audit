# 📜 PHASE_1_BACKEND_STREAMLIT — DynaStasie System Audit

## Spécification de l'Architecture Physique & Implémentation du MVP

**Date :** 2026-05-20

**Statut :** Spécification de Référence pour Claude Code / Agent de Dev

**Frameworks :** Python 3.11, SQLite, Streamlit, Plotly

---

## 1. Refactoring de la Structure du Repo (Cible Phase 1)

Nous réorganisons l'arborescence pour séparer la base de données, les collecteurs (Inputs), la logique métier (Core), et les interfaces (Outputs).

```text
system_audit/
├── db/
│   ├── schema.sql             # Le DDL SQLite complet (Existant)
│   └── database.db            # Le fichier SQLite local (Ignoré par Git)
├── src/
│   ├── database/
│   │   ├── __init__.py
│   │   └── connection.py      # Context Manager et helpers SQL pures
│   ├── collectors/            # Centralisation des connecteurs d'entrée (Inputs)
│   │   ├── finance_collector.py
│   │   ├── intervals_client.py
│   │   └── screen_time_client.py
│   ├── core/                  # Logique métier pure (Calculs, Vues, Business Rules)
│   │   ├── focus_manager.py   # Logique Start/Stop/Stats du Focus local
│   │   ├── habit_manager.py   # Gestion du tracker quotidien
│   │   ├── finance_engine.py  # Moteur de calcul Net Worth et catégories
│   │   └── system_engine.py   # Calcul des semaines, Friction Score, Cascades
│   ├── app/                   # Interface Utilisateur (Outputs)
│   │   ├── views/             # Pages Streamlit modulaires
│   │   │   ├── dashboard.py   # Le Pentagone (Vue Hub)
│   │   │   ├── vigueur.py     # Graphiques Intervals.icu
│   │   │   ├── finance.py     # Graphiques Sankey et Patrimoine
│   │   │   └── focus_habits.py# Formulaires de saisie et Chrono Focus
│   │   └── ui_main.py         # Point d'entrée Streamlit
│   └── app_api.py             # STUB : Prêt pour FastAPI (Sera implémenté en Phase 4)
├── bots/                      # Orchestrateurs (Inchangés pour compatibilité Notion)
│   ├── vigueur_bot.py
│   └── stasie_bot.py
├── data/                      # Stockage des fichiers de configuration locaux
│   ├── budget.yaml
│   ├── categories.yaml
│   └── sequences_mode.json    # Seed des alternances UTC/Entreprise
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── main.py                    # Orchestrateur CLI global

```

---

## 2. Couche d'Accès Données Scalable (`src/database/connection.py`)

Ce module encapsule SQLite. Si tu passes à PostgreSQL plus tard, seule la fonction `get_db_connection` sera modifiée.

```python
import sqlite3
import os
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).parents[2] / "db" / "database.db"
SCHEMA_PATH = Path(__file__).parents[2] / "db" / "schema.sql"

def init_db():
    """Initialise la base de données si elle n'existe pas."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not DB_PATH.exists():
        with sqlite3.connect(DB_PATH) as conn:
            with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
                conn.executescript(f.read())
        print("[DB] Initialisation de database.db réussie.")

@contextmanager
def db_session():
    """Context Manager pour gérer proprement les transactions et connexions."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Permet d'accéder aux colonnes par leur nom
    conn.execute("PRAGMA foreign_keys = ON;")  # Force l'intégrité relationnelle
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

```

---

## 3. Moteur Logique & Résolution de la Semaine ISO (`src/core/system_engine.py`)

Conformément à la **Règle Métier R1**, tout événement doit être rattaché à sa semaine ISO (Lundi). Ce module gère la création automatique de la semaine hub.

```python
from datetime import datetime, timedelta
from src.database.connection import db_session

def get_or_create_week_id(date_str: str) -> int:
    """
    Prend une date ISO 'YYYY-MM-DD', calcule le lundi de cette semaine,
    et retourne l'ID de la ligne correspondante dans semaines_audit.
    Créé la ligne si elle n'existe pas.
    """
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    # Trouver le lundi de la semaine correspondante
    monday = date_obj - timedelta(days=date_obj.weekday())
    week_start_str = monday.strftime("%Y-%m-%d")
    week_label = f"Audit S{monday.strftime('%V')} – {monday.strftime('%d/%m/%Y')}"
    
    with db_session() as conn:
        # 1. Vérifier si elle existe
        row = conn.execute(
            "SELECT id FROM semaines_audit WHERE week_start = ?", (week_start_str,)
        ).fetchone()
        
        if row:
            return row["id"]
            
        # 2. Résoudre le mode opérationnel (R5 - UTC ou Entreprise) depuis la table sequences_mode
        mode = conn.execute(
            """SELECT lieu FROM sequences_mode 
               WHERE ? BETWEEN date_debut AND date_fin""", (week_start_str,)
        ).fetchone()
        mode_actif = mode["lieu"] if mode else "UTC"

        # 3. Créer la semaine
        cursor = conn.execute(
            """INSERT INTO semaines_audit (week_start, week_label, mode_actif) 
               VALUES (?, ?, ?)""", (week_start_str, week_label, mode_actif)
        )
        return cursor.lastrowid

def trigger_cascade_week(week_id: int):
    """
    Applique la Règle Métier R4 (Cascade). Recalcule les rollups 
    (Focus, Habitudes) et met à jour la table centrale semaines_audit.
    """
    with db_session() as conn:
        # Calcul du Deep Focus cumulé (SUM)
        focus = conn.execute(
            "SELECT minutes_totales FROM v_deep_focus_hebdo WHERE semaine_id = ?", (week_id,)
        ).fetchone()
        df_min = focus["minutes_totales"] if focus else 0.0

        # Calcul des comptes d'habitudes (COUNT checked)
        habits = conn.execute(
            """SELECT 
                SUM(bonne_recup_8h9h) as recup,
                SUM(lecture_10min) as lecture,
                SUM(sport_marche_45min) as sport,
                SUM(jeune_intermittent) as jeune
               FROM habitude_logs WHERE semaine_id = ?""", (week_id,)
        ).fetchone()
        
        recup = habits["recup"] if habits["recup"] else 0
        lecture = habits["lecture"] if habits["lecture"] else 0
        sport = habits["sport"] if habits["sport"] else 0
        jeune = habits["jeune"] if habits["jeune"] else 0

        # Mise à jour du hub central
        conn.execute(
            """UPDATE semaines_audit 
               SET deep_focus_min = ?,
                   nuits_bonne_recup = ?,
                   sessions_lecture = ?,
                   sessions_sport = ?,
                   sessions_jeune = ?,
                   updated_at = datetime('now')
               WHERE id = ?""",
            (df_min, recup, lecture, sport, jeune, week_id)
        )
        
        # Recalcul dynamique du Friction Score local
        friction = conn.execute(
            # On prend la logique de la vue SQL v_friction_hebdo
            "SELECT (friction_tsb + friction_focus + friction_sport + friction_ecran) as score FROM v_friction_hebdo WHERE id = ?", (week_id,)
        ).fetchone()
        
        if friction:
            conn.execute("UPDATE semaines_audit SET friction_score = ? WHERE id = ?", (friction["score"], week_id))

```

---

## 4. Remplacement du Bot Discord : Tracker de Focus Local (`src/core/focus_manager.py`)

Ce script implémente la **Règle Métier R6**. Il permet d'ouvrir et fermer des sessions de Deep work directement en CLI ou via l'interface Streamlit.

```python
import datetime
from src.database.connection import db_session
from src.core.system_engine import get_or_create_week_id, trigger_cascade_week

def start_focus_session(channel: str = "local"):
    """Démarre une session de deep work s'il n'y en a pas déjà une active."""
    now = datetime.datetime.now()
    date_session = now.strftime("%Y-%m-%d")
    heure_debut = now.strftime("%H:%M")
    week_id = get_or_create_week_id(date_session)
    
    with db_session() as conn:
        active = conn.execute("SELECT id FROM focus_sessions WHERE heure_fin IS NULL").fetchone()
        if active:
            return False, "Une session est déjà en cours."
            
        # Résoudre le numéro de session incrémental local
        max_num = conn.execute("SELECT MAX(numero_session) as max_num FROM focus_sessions").fetchone()
        next_num = (max_num["max_num"] if max_num["max_num"] else 0) + 1

        conn.execute(
            """INSERT INTO focus_sessions (numero_session, date_session, heure_debut, channel, source, semaine_id) 
               VALUES (?, ?, ?, ?, 'local_cli', ?)""",
            (next_num, date_session, heure_debut, channel, week_id)
        )
    return True, f"Session #{next_num} démarrée à {heure_debut}."

def stop_focus_session():
    """Ferme la session de focus active et déclenche les cascades de recalcul."""
    now = datetime.datetime.now()
    heure_fin = now.strftime("%H:%M")
    
    with db_session() as conn:
        active = conn.execute("SELECT id, date_session, heure_debut, semaine_id FROM focus_sessions WHERE heure_fin IS NULL").fetchone()
        if not active:
            return False, "Aucune session active à arrêter."
            
        # Calculer la durée
        fmt = "%H:%M"
        tdelta = datetime.datetime.strptime(heure_fin, fmt) - datetime.datetime.strptime(active["heure_debut"], fmt)
        duree_min = max(round(tdelta.seconds / 60.0, 1), 1.0) # minimum 1 minute

        conn.execute(
            "UPDATE focus_sessions SET heure_fin = ?, duree_min = ? WHERE id = ?",
            (heure_fin, duree_min, active["id"])
        )
        week_id = active["semaine_id"]
        
    # Lancement du recalcul automatique de la semaine
    trigger_cascade_week(week_id)
    return True, f"Session arrêtée. Durée : {duree_min} min. Calcul de la semaine mis à jour."

```

---

## 5. L'Interface UI Scalable (`src/app/ui_main.py`)

L'application utilise une structure par onglets indépendants. Les données financières et sportives sont extraites via des requêtes SQL pures exécutant les vues créées en Phase 0.

```python
import streamlit as st
from src.database.connection import init_db, db_session
from src.core.focus_manager import start_focus_session, stop_focus_session
import datetime

# Initialisation de la page
st.set_page_config(page_title="DynaStasie OS", layout="wide", initial_sidebar_state="expanded")
init_db()

st.title("🦅 DYNASTASIE OS — Système de Pilotage Local")
st.markdown("---")

# 1. Barre Latérale — Statut de la Semaine Courante & Séquenceur
today_str = datetime.date.today().strftime("%Y-%m-%d")
with db_session() as conn:
    current_week = conn.execute(
        "SELECT * FROM semaines_audit WHERE ? BETWEEN week_start AND date(week_start, '+7 days')", (today_str,)
    ).fetchone()

with st.sidebar:
    st.header("⚡ ÉTAT DU SYSTÈME")
    if current_week:
        st.subheader(f"{current_week['week_label']}")
        st.metric("Mode Opérationnel", f"⚙️ {current_week['mode_actif']}")
        st.metric("Score de Friction", f"🔥 {current_week['friction_score'] if current_week['friction_score'] else 0} / 10")
        st.progress(int(max(0, 10 - (current_week['friction_score'] or 0)) * 10))
    else:
        st.warning("Aucune semaine d'audit active créée pour cette date.")

# 2. Onglets Principaux (Le Pentagone)
tab_hub, tab_vigueur, tab_finance, tab_focus = st.tabs([
    "🏛️ Le Hub (Pentagone)", 
    "🏃 Vigueur (Performance)", 
    "📈 Forge & Finance", 
    "⏱️ Temps de Focus & Habitudes"
])

# ── ONGLET : HUB CENTRAL ──
with tab_hub:
    st.header("Vue d'Ensemble Hebdomadaire")
    if current_week:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Deep Focus Total", f"{current_week['deep_focus_min'] or 0:.1f} Min")
        col2.metric("Nuits Récupération (8-9h)", f"🛌 {current_week['nuits_bonne_recup'] or 0} / 7j")
        col3.metric("Entraînements Sport", f"🏋️ {current_week['sessions_sport'] or 0} sessions")
        col4.metric("VO2 Max Athlète", f"🫀 {current_week['vo2max'] or 0:.1f}")
        
        st.markdown("### 🔍 Alertes & Dérives Système")
        # Parsing des alertes JSON stockées en base
        if current_week['alertes_json']:
            st.error(current_week['alertes_json'])
        else:
            st.success("Intégrité du système validée. Aucun signal de médiocrité détecté.")

# ── ONGLET : VIGUEUR (INTERVALS.ICU DATA) ──
with tab_vigueur:
    st.header("Analyse de la Fatigue et de la Forme")
    with db_session() as conn:
        # Lecture directe depuis la vue v_vigueur_hebdo conçue en Phase 0
        vigueur_data = conn.execute("SELECT * FROM v_vigueur_hebdo").fetchall()
    
    if vigueur_data:
        # Transformation minimale pour graph Plotly
        import pandas as pd
        import plotly.express as px
        df = pd.DataFrame([dict(row) for row in vigueur_data])
        
        # Graphique Linéaire de suivi des charges (CTL / ATL / TSB)
        fig = px.line(df, x="week_start", y=["ctl_moy", "atl_moy", "tsb_moy"],
                      labels={"value": "Score", "week_start": "Semaines"},
                      title="Courbe de Charge de Coggan (Modèle Cardio Exponentiel)")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Aucune donnée de vigueur synchronisée pour le moment.")

# ── ONGLET : FINANCE (AGRÉGATEUR PATRIMONIAL LOCAL) ──
with tab_finance:
    st.header("Patrimoine Net & Graphique de Flux")
    with db_session() as conn:
        # Lecture depuis la vue de Net Worth réel v_net_worth_actuel
        net_worth_rows = conn.execute("SELECT * FROM v_net_worth_actuel").fetchall()
    
    if net_worth_rows:
        total_nw = sum([row['solde'] for row in net_worth_rows])
        st.metric("Net Worth (Patrimoine Net)", f"{total_nw:,.2f} €")
        
        # Affichage du tableau de répartition patrimoniale
        import pandas as pd
        df_nw = pd.DataFrame([dict(row) for row in net_worth_rows])
        st.table(df_nw)
        
        # Intégration du bouton d'appel à la fonction existante finance_viz.py
        if st.button("🔄 Régénérer le diagramme de flux Sankey (Finary Local)"):
            st.info("Exécution du moteur finance_viz...")
            # L'appel à ta logique existante génère le fichier HTML local affiché ici
    else:
        st.info("Veuillez déposer vos fichiers CSV bancaires dans data/inbox/ pour initialiser le calcul financier.")

# ── ONGLET : FOCUS TIMER & TRACKER D'HABITUDES ──
with tab_focus:
    st.header("Contrôle du Temps & Comportement")
    
    col_timer, col_habits = st.columns(2)
    
    with col_timer:
        st.subheader("Chronomètre Focus (CLI Local)")
        with db_session() as conn:
            active_sess = conn.execute("SELECT * FROM focus_sessions WHERE heure_fin IS NULL").fetchone()
            
        if active_sess:
            st.warning(f"🔴 Session active en cours démarrée à {active_sess['heure_debut']}")
            if st.button("⏹️ Arrêter la Session Actuelle"):
                success, msg = stop_focus_session()
                st.experimental_rerun()
        else:
            channel_input = st.text_input("Tag / Canal d'étude", value="code_local")
            if st.button("▶️ Démarrer une Session Focus"):
                success, msg = start_focus_session(channel=channel_input)
                st.experimental_rerun()
                
    with col_habits:
        st.subheader("Log Quotidien des Habitudes")
        # Formulaire d'insertion pour le jour courant (HabitudeLog)
        date_pick = st.date_input("Jour à enregistrer", datetime.date.today())
        
        r1 = st.checkbox("🛌 Sommeil Récupération (8h-9h)")
        r2 = st.checkbox("🎯 Deep Focus Intentionnel (≥ 90min)")
        r3 = st.checkbox("📚 Lecture Stratégique (≥ 10min)")
        r4 = st.checkbox("🏃 Sport ou Marche de Vigueur (≥ 45min)")
        r5 = st.checkbox("⏳ Jeûne intermittent (Réveil / Couché)")
        
        if st.button("💾 Enregistrer le Log Jour"):
            date_str = date_pick.strftime("%Y-%m-%d")
            w_id = get_or_create_week_id(date_str)
            with db_session() as conn:
                conn.execute(
                    """INSERT INTO habitude_logs (date_log, semaine_id, bonne_recup_8h9h, deep_focus_90min, lecture_10min, sport_marche_45min, jeune_intermittent)
                       VALUES (?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(date_log) DO UPDATE SET
                        bonne_recup_8h9h=excluded.bonne_recup_8h9h,
                        deep_focus_90min=excluded.deep_focus_90min,
                        lecture_10min=excluded.lecture_10min,
                        sport_marche_45min=excluded.sport_marche_45min,
                        jeune_intermittent=excluded.jeune_intermittent""",
                    (date_str, w_id, int(r1), int(r2), int(r3), int(r4), int(r5))
                )
            from src.core.system_engine import trigger_cascade_week
            trigger_cascade_week(w_id)
            st.success("Habitudes sauvegardées et statistiques globales recalculées.")

```

---

## 6. Guide de Lancement (Instructions pour l'Agent)

Pour exécuter cette Phase 1 avec Claude Code, suis ces trois étapes dans ton terminal :

1. **Installer les dépendances requises :**
```bash
pip install streamlit plotly pandas openpyxl pyyaml

```


2. **Exécuter la création du schéma SQL :**
Exécute ton fichier `schema.sql` (le DDL de ta Phase 0) dans une instance SQLite locale pour créer le fichier `db/database.db`.
3. **Lancer l'environnement de développement :**
```bash
streamlit run src/app/ui_main.py

```



Toutes les fondations techniques du backend sont désormais verrouillées, isolées de la couche graphique et prêtes à évoluer sans jamais subir de refonte structurelle.