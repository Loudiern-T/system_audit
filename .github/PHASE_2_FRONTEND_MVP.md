# 📜 PHASE_2_FRONTEND_MVP — DynaStasie System Audit

## Enrichissement Frontend : Le Pentagone en action

**Date :** 2026-05-20
**Statut :** Implémentée
**Base :** Phase 1 complète (SQLite + 4 vues Streamlit fonctionnelles)
**Ancrage :** BLUEPRINT — Sections II.3 (Red Flags), III (Temple), IV (Architecture)

---

## 1. Objectifs de la Phase 2

Phase 1 = infrastructure qui tient. Phase 2 = interface qui *reflète le système*.

Le BLUEPRINT définit un Pentagone (FORGE / LOGOS / VIGUEUR / RÉSONNANCE / SYSTÈME)
et un séquenceur UTC/Entreprise. Sans ces deux éléments visuels, le dashboard est aveugle.

**Problèmes résolus :**
- `sequences_mode` était vide → mode_actif toujours UTC par défaut fallback
- Hub = 5 métriques en ligne plate, sans sens de progression
- Checkboxes habitudes jamais pré-cochées (UX cassée)
- Sankey budgétaire codé mais non branché dans Streamlit
- Pas de zones de danger sur la courbe TSB / pas de cible VO2max

---

## 2. Séquenceur UTC / Entreprise

### Script : `scripts/seed_sequences_mode.py`

Seed les 26 séquences du BLUEPRINT dans la table `sequences_mode`.
Idempotent. Recalcule `mode_actif` sur toutes les `semaines_audit` existantes après insertion.

```bash
python3 scripts/seed_sequences_mode.py
```

**Vérification :**
- S21 (2026-05-18) → mode_actif = `UTC` (séquence 9 : 2026-05-18 → 2026-06-30) ✓
- `sequences_mode` : 26 lignes

**Impact :** Le badge Mode dans le Hub est désormais précis. La logique `get_or_create_week_id()`
résout automatiquement le bon mode pour toute nouvelle semaine.

---

## 3. Hub Pentagone (`src/app/views/dashboard.py`)

### 3.1 Radar Pentagone (Plotly `Scatterpolar`)

5 axes normalisés 0 – 100 :

| Pilier | Source SQLite | Cible | Formule |
|--------|--------------|-------|---------|
| FORGE | `deep_focus_min` | 1 200 min/sem | `min(val / 1200 × 100, 100)` |
| LOGOS | `sessions_lecture` | 7 sessions | `min(val / 7 × 100, 100)` |
| VIGUEUR | `sessions_sport` | 5 sessions | `min(val / 5 × 100, 100)` |
| RÉSONNANCE | `nuits_bonne_recup` | 7 nuits | `min(val / 7 × 100, 100)` |
| SYSTÈME | `friction_score` | 0 | `max(0, 100 − friction × 12.5)` |

**Barre d'énergie** = moyenne des 5 axes → score global 0-100.

### 3.2 Badge Mode

```
⚙ Mode UTC   ← fond sombre #1A1A2E
⚙ Mode Entreprise   ← fond violet #6B3A7D
```

### 3.3 Red Flags (BLUEPRINT II.3 → SQL)

| Règle BLUEPRINT | Condition SQL | Niveau |
|---|---|---|
| Rater 2 semaines d'audit | 2 dernières semaines sans aucun `habitude_logs` | 🔴 error |
| Rater 1 semaine de sport | dernière `sessions_sport = 0` (non NULL) | 🟠 warning |
| Friction élevée 2× | 2 dernières semaines avec `friction_score ≥ 6` | 🔴 error |

### 3.4 Historique 13 semaines

Tableau des 13 dernières semaines : `week_label`, Mode, Friction, Focus (min),
Sport, Récup, Adhésion % (depuis `v_progression_quotidienne`).

---

## 4. Focus & Habitudes (`src/app/views/focus_habits.py`)

### 4.1 Pré-remplissage des checkboxes

Pattern : charger `habitude_logs` pour la date sélectionnée → initialiser
`st.session_state["h_*"]` uniquement si la date change (clé `habit_date_loaded_{date}`).

```python
existing = _load_day_log(date_str)
pre = {"recup": bool(existing and existing["bonne_recup_8h9h"]), ...}
_key = f"habit_date_loaded_{date_str}"
if _key not in st.session_state:
    st.session_state["h_recup"] = pre["recup"]
    ...
```

### 4.2 Badge de rang (S/A/B/C/D)

Depuis `v_progression_quotidienne WHERE date_log = ?`. Affiché en couleur avant le form :
- S → `#1A1A2E` (quasi parfait — 5/5)
- A → vert foncé (4/5)
- B → bleu (3/5)
- C → orange (2/5)
- D → rouge (0-1/5)

### 4.3 Graphique Focus 4 semaines

Bar chart Plotly : `SUM(duree_min)` par `date_session` sur les 4 dernières semaines.
Requête jointure `focus_sessions → semaines_audit`.

---

## 5. Finance (`src/app/views/finance.py`)

### Sankey Streamlit

Appel direct à `src/collectors/finance_viz._build_sankey(budget_dict)` → `go.Figure`.
Affiché via `st.plotly_chart` — aucun HTML intermédiaire nécessaire.

```python
from src.collectors.finance_viz import _build_sankey
fig = _build_sankey(budget)
st.plotly_chart(fig, use_container_width=True)
```

Le budget est lu depuis `data/budget.yaml` au runtime (hot-reload si modification du fichier).

### Tableau budget

Revenus / catégories de dépenses / % du revenu total — généré dynamiquement depuis le YAML.

---

## 6. Vigueur (`src/app/views/vigueur.py`)

### Zones TSB colorées

```python
fig.add_hrect(y0=-100, y1=-15, fillcolor="rgba(220,50,50,0.08)")  # Surmenage
fig.add_hrect(y0=-15,  y1=0,   fillcolor="rgba(255,165,0,0.08)")  # Fatigue
fig.add_hrect(y0=0,    y1=100, fillcolor="rgba(50,180,80,0.06)")   # Forme
```

### Ligne cible VO2max = 70

```python
fig.add_hline(y=70, line_dash="dash", line_color="rgba(100,180,100,0.7)",
              annotation_text="Cible 70")
```

Source : BLUEPRINT III — Temple physique : *"VO2max cible : 70"*.

---

## 7. Guide de lancement

```bash
# 1. Seeder les séquences (une seule fois)
python3 scripts/seed_sequences_mode.py

# 2. Lancer l'app
python3 main.py app
# ou directement :
PYTHONPATH=. streamlit run src/app/ui_main.py
```

**Checklist de vérification :**
- [ ] Hub → radar pentagone visible, badge UTC affiché, barre d'énergie
- [ ] Hub → historique 13 semaines dans l'expander
- [ ] Focus → sélectionner une date déjà loggée → checkboxes pré-cochées
- [ ] Focus → badge S/A/B/C/D affiché si log existant
- [ ] Finance → Sankey budgétaire visible (budget.yaml)
- [ ] Vigueur → ligne cible VO2max=70 et zones TSB colorées (actif après sync Intervals.icu)

---

## 8. Ce qui reste pour Phase 3+

| Feature | Raison du report |
|---|---|
| Import CSV bancaires → transactions | Nécessite connexion PSD2 Arkéa ou YAML manuel |
| Sync Intervals.icu → vigueur_entries | Bot `python main.py vigueur` à planifier (cron) |
| Feedback hebdo (RÉSONNANCE) | Nouveau formulaire dédié |
| SQLCipher chiffrement DB | Optionnel — securité locale |
| API FastAPI (app_api.py) | Stub prêt — Phase 4 |
