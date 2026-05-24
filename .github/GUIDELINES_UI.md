# UI_GUIDELINES: SYSTEM_AUDIT OS

**RÈGLE ABSOLUE :** Ce document est la source unique de vérité pour l'interface graphique. Tout code généré (Streamlit, CSS, Plotly) qui dévie de ces directives sera rejeté.

---

## 1. Philosophie du Design : "Luxury Tech & Ultra-Minimalism"

L'interface doit ressembler à un terminal de performance ou à une application de haute horlogerie, et non à un outil SaaS de productivité d'entreprise.

* **Zéro fioriture :** La structure tient par l'alignement millimétré et le vide (whitespace). L'espace vide fait partie du design.
* **Interdiction des Emojis :** L'usage de tout emoji (ex: 🏃, 📈, 🛌, ⚡) est **strictement interdit** dans les titres, les labels, les boutons et la barre latérale. Ils détruisent l'aspect professionnel et font "kitsch".
* **Remplacement par Favicons / Matériau :** Utiliser exclusivement la syntaxe des icônes natives Streamlit (`icon=":material/analytics:"`) ou des composants SVG discrets.

---

## 2. Charte Graphique & Palette "Deep Space"

Les couleurs doivent être parsées uniquement depuis le fichier `config.toml` (lu par `src/styles.py`). Aucune valeur hexadécimale ne doit être écrite en dur dans les pages de l'application.

* **Fond Principal (`#023047`) :** Profond, mat. Jamais utilisé pour tracer des courbes ou des lignes de graphiques.
* **Fond Secondaire / Cartes (`#012535`) :** Utilisé pour la sidebar. Expander et formulaires doivent avoir un fond transparent pour ne pas créer de blocs gris.
* **Texte de Base (`#8ecae6`) :** Lumineux mais discret (Sky Blue Light).
* **Accents Primaires (`#ffb703`) :** Utilisé avec parcimonie (Boutons d'action critique, jalons majeurs).
* **Accents Secondaires (`#219ebc`) :** Lignes de repère, délimitations fines.

---

## 3. Typographie : Configuration Satoshi Variable

* **Poids du Corps de Texte :** Fixé à `300` (Satoshi Light). Le texte doit être fin et aéré.
* **Poids des Titres (H1, H2, H3) :** Fixé à `600` (Satoshi SemiBold). Les titres de niveau inférieur (H4+) passent à `400` ou `500`.
* **Affichage des Chiffres (KPI) :** Les valeurs numériques clés doivent être massives mais fines (`font-weight: 300` ou `200`, taille augmentée via CSS). Éviter absolument le gras (`bold`) sur les gros volumes textuels.

---

## 4. Spécifications CSS pour le Code (Streamlit Override)

L'agent de dev doit injecter ce bloc CSS via `st.markdown(..., unsafe_allow_html=True)` dans le wrapper global de l'application pour détruire l'affichage "formulaire" par défaut :

```css
/* Désactivation des bordures, fonds gris et ombres natifs */
[data-testid="stForm"], 
[data-testid="stExpander"], 
.stCheckbox, 
div[data-testid="stVerticalBlock"] > div {
    border: none !important;
    background-color: transparent !important;
    box-shadow: none !important;
}

/* Ajustement des inputs textuels pour un style minimaliste */
.stTextInput > div > div > input {
    background-color: #012535 !important;
    border: 1px solid #219ebc !important;
    color: #8ecae6 !important;
    border-radius: 4px !important;
}

/* Espacement et respiration des blocs */
[data-testid="stHorizontalBlock"] {
    gap: 2rem !important;
}

```

---

## 5. Standard de Configuration Plotly (Luxe)

Chaque graphique généré dans le dossier `src/app/views/` ou `core/finance_viz.py` doit appliquer la configuration suivante pour s'intégrer de manière invisible dans le fond :

```python
fig.update_layout(
    paper_bgcolor="rgba(0,0,0,0)",  # Transparence totale du fond de page
    plot_bgcolor="rgba(0,0,0,0)",   # Transparence totale du fond de tracé
    font_family="Satoshi",
    font_color="#8ecae6",
    font_size=12,
    showlegend=False,               # Pas de légende si le contexte est évident
    xaxis=dict(
        showgrid=False,             # Suppression des grilles verticales
        zeroline=False, 
        showline=True, 
        linecolor="#219ebc",
        linewidth=1
    ),
    yaxis=dict(
        showgrid=False,             # Suppression des grilles horizontales
        zeroline=False, 
        showline=False
    ),
    margin=dict(l=10, r=10, t=30, b=10)
)

```

---

## 6. Structure de Rendu des Éléments (Layout Coercitif)

* **Chrono & Actions :** Toujours alignés horizontalement via `st.columns`. Interdiction de mettre un gros bouton sous un indicateur.
* **Checkboxes / Trackers :** Répartis horizontalement sur 3 à 5 colonnes. Ils doivent apparaître comme une liste de puces interactives, intégrée naturellement dans la page, sans conteneur visible ni cadre de regroupement.

---

## 7. Instructions de Validation pour l'Agent LLM

> **Consigne de génération :** "Avant de me proposer un code d'interface ou de modification de vue, vérifie que :
> 1. Aucun emoji n'est présent dans les chaînes de caractères.
> 2. Les fonctions d'affichage n'utilisent aucun container natif visible (`st.form`, `st.expander` avec bordures).
> 3. Toutes les couleurs utilisées sont mappées sur les variables sémantiques de la palette du fichier `config.toml`."
> 
>