from __future__ import annotations

import datetime
import re

import streamlit as st

from src.app.components import GRAY, PALETTE
from src.database.connection import db_session

# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTES
# ─────────────────────────────────────────────────────────────────────────────

_SAISONS = ["Hiver", "Printemps", "Été", "Automne"]
_SAISON_PAR_MOIS = {
    12: "Hiver",
    1: "Hiver",
    2: "Hiver",
    3: "Printemps",
    4: "Printemps",
    5: "Printemps",
    6: "Été",
    7: "Été",
    8: "Été",
    9: "Automne",
    10: "Automne",
    11: "Automne",
}

# ─────────────────────────────────────────────────────────────────────────────
# TEMPLATE AUDIT TRIMESTRIEL
# ─────────────────────────────────────────────────────────────────────────────

_TRIM_PARTIES = [
    {
        "key": "p1",
        "title": "Partie 1 — Bilan & Prise de Conscience",
        "color": PALETTE["amber"],
        "champs": [
            (
                "p1_accomplissements",
                "1.1 Les accomplissements récents",
                "Qu'as-tu accompli ces derniers mois ? Liste tout ce qui te vient à l'esprit "
                "(projets, examens, compétences, réalisations). Comment te sens-tu après ?",
            ),
            (
                "p1_burnout",
                "1.2 Le Burnout et les Écueils",
                "Qu'est-ce qui t'a le plus épuisé mentalement ou physiquement ? "
                "Quelles tâches as-tu commencé à éviter ou à procrastiner ?",
            ),
            (
                "p1_energie",
                "1.3 Énergie et Motivation",
                "Quand as-tu eu l'impression d'être dans ton élément pour la dernière fois ? "
                "Quelle activité te fait oublier le temps et te recharge ?",
            ),
        ],
    },
    {
        "key": "p2",
        "title": "Partie 2 — Vision & Intentions",
        "color": PALETTE["blue_green"],
        "champs": [
            (
                "p2_direction",
                "2.1 La Direction",
                "Imagine-toi dans 2 ans et demi, à la fin de ton diplôme. "
                "Que veux-tu avoir appris (au-delà des cours) ? Expérimenté ? "
                "Quel type de personne veux-tu être devenu ?",
            ),
            (
                "p2_piliers",
                "2.2 Les Piliers",
                "Quels sont les 3 à 5 domaines les plus importants pour ton équilibre "
                "et ton épanouissement actuels ? (Santé physique, mentale, réseau social, "
                "projet professionnel, compétences techniques, soft skills, famille, etc.)",
            ),
            (
                "p2_intentions",
                "2.3 Les Intentions pour la saison",
                "Pour chaque pilier identifié, écris une intention simple et positive "
                "pour les 3 prochains mois.\n"
                "Exemple : « Mon intention est de retrouver de l'énergie et une meilleure récupération. »",
            ),
        ],
    },
    {
        "key": "p3",
        "title": "Partie 3 — Concrétisation & Obstacles",
        "color": PALETTE["sky_blue"],
        "champs": [
            (
                "p3_concretisation",
                "3.1 Définition de Succès",
                "Pour chaque intention, que pourrais-tu concrètement faire, même de manière très petite, "
                "pour la réaliser ? Liste des actions tangibles.",
            ),
            (
                "p3_frictions",
                "3.2 Analyse des Frictions — Le Pire Jour",
                "Prends 2-3 actions concrètes. Imagine une journée horrible : tu es fatigué, "
                "il pleut, tu n'as aucune motivation, 3 cours obligatoires + projet de groupe. "
                "Qu'est-ce qui t'empêcherait, ce jour-là, de faire chaque action ?",
            ),
            (
                "p3_echelle",
                "3.3 Échelle de Pénibilité (1–10)",
                "Sur une échelle de 1 (très facile) à 10 (insurmontable), évalue la pénibilité "
                "pour démarrer chaque action dans ton pire jour. "
                "L'objectif du système sera de faire tomber ces scores en dessous de 3.",
            ),
        ],
    },
    {
        "key": "p4",
        "title": "Partie 4 — Règles du Système",
        "color": GRAY,
        "champs": [
            (
                "p4_solutions",
                "4.1 Solutions Temporaires vs Définitives",
                "As-tu des rustines actuelles pour pallier tes problèmes ? "
                "(Comme la sieste pour le manque de sommeil.) "
                "Quelle serait la solution idéale et durable pour chacune ?",
            ),
            (
                "p4_non_negotiable",
                "4.2 Le Non-Négociable",
                "Quelle est la seule habitude que tu pourrais t'engager à tenir, "
                "peu importe les circonstances, parce qu'elle a un effet "
                "démesurément positif sur ton état ?",
            ),
        ],
    },
]

# ─────────────────────────────────────────────────────────────────────────────
# TEMPLATE AUDIT ANNUEL
# ─────────────────────────────────────────────────────────────────────────────

_ANNUEL_THEMES = [
    {
        "key": "theme1",
        "title": "Thème 1 — Socle Vital & État d'Esprit",
        "color": PALETTE["amber"],
        "questions": [
            "Vous plaignez-vous souvent de « vous sentir mal » ? Si oui, quelle en est la cause ?",
            "Souffrez-vous d'indigestion ou négligez-vous le « bain interne » au point d'en devenir irritable ?",
            "Négligez-vous votre apparence physique ? Si oui, quand et pourquoi ?",
            "Êtes-vous parfois « au comble de l'exaltation » et à d'autres moments dans l'abattement ?",
            "Avez-vous recours à l'alcool, aux narcotiques ou au tabac pour « calmer vos nerfs » ?",
            "La vie vous semble-t-elle futile et votre avenir vous paraît-il sans espoir ?",
        ],
    },
    {
        "key": "theme2",
        "title": "Thème 2 — Ambition, But & Souveraineté",
        "color": PALETTE["blue_green"],
        "questions": [
            "Avez-vous un but bien précis ? Quel est-il et quel est le plan élaboré pour l'atteindre ?",
            "Aimez-vous votre travail ? Faites-vous fréquemment des erreurs ? Si oui, pourquoi ?",
            "Qu'est-ce que vous désirez le plus au monde ? Êtes-vous décidé à subordonner tous vos autres désirs à celui-là ? Combien de temps par jour y consacrez-vous ?",
            "À quoi pensez-vous le plus : au SUCCÈS ou à l'ÉCHEC ? Finissez-vous tout ce que vous avez commencé ?",
            "Votre occupation vous inspire-t-elle foi et espoir ?",
            "Avez-vous appris à « noyer vos ennuis » dans un travail qui vous absorbe trop pour vous laisser le temps d'y penser ?",
            "En 24 heures, quelle est la part consacrée à : a. occupation, b. sommeil, c. loisirs, d. étude, e. ne rien faire ?",
            "Qu'est-ce qui a pour vous le plus de prix : vos possessions matérielles ou le pouvoir de contrôler vos pensées ?",
        ],
    },
    {
        "key": "theme3",
        "title": "Thème 3 — Relations, Évitement & Influences",
        "color": PALETTE["sky_blue"],
        "questions": [
            "Évitez-vous délibérément l'association avec une personne quelconque ? Si oui, pourquoi ?",
            "Qui a le plus d'influence sur vous ? Tolérez-vous les influences négatives ou décourageantes que vous pourriez éviter ?",
            "Critiquez-vous les autres à la moindre provocation ? Êtes-vous sarcastique et agressif dans votre conversation ?",
            "Laissez-vous un parent ou une connaissance vous tourmenter ? Quelqu'un vous harcèle-t-il ?",
            "Avez-vous une méthode pour vous protéger des influences négatives des autres ? Élaborez-vous vos opinions ou laissez-vous les autres vous influencer ?",
            "Qui, parmi vos connaissances : a. vous encourage le plus, b. vous engage à la prudence, c. vous décourage le plus ?",
            "Si « qui se ressemble s'assemble », qu'avez-vous appris sur vous-même en étudiant les amis que vous avez choisis ?",
            "Pensez-vous qu'il soit de votre devoir de partager les soucis des autres ? Encouragez-vous les autres à vous raconter leurs ennuis ?",
            "Vous laissez-vous facilement impressionner par les titres, le rang, les diplômes ou les richesses des autres ?",
            "Quel est le plus grand personnage vivant de votre époque ? En quoi cette personne vous est-elle supérieure ?",
        ],
    },
    {
        "key": "theme4",
        "title": "Thème 4 — Autodiscipline, Peurs & Apprentissage",
        "color": GRAY,
        "questions": [
            "Souffrez-vous d'une des 6 peurs fondamentales (Pauvreté, Critique, Maladie/Blessure, Perte d'amour, Vieillesse, Mort) ? De laquelle ou desquelles ?",
            "Pouvez-vous nommer 3 de vos faiblesses qui vous font le plus de tort ? Que faites-vous pour les surmonter ?",
            "Combien avez-vous de sources d'ennui que vous auriez pu éviter ? Affrontez-vous en face les circonstances qui vous rendent malheureux ?",
            "Analysez-vous vos erreurs et les échecs que vous avez subis pour en tirer une leçon profitable ?",
            "En vieillissant, augmentez-vous votre confiance en vous ou la perdez-vous ?",
            "Estimeriez-vous que vous êtes un « faible » si vous laissiez les autres penser à votre place ? Changez-vous d'avis souvent ?",
            "Avez-vous délibérément recours à l'autosuggestion pour rendre votre esprit positif ?",
            "La journée d'aujourd'hui a-t-elle ajouté quelque chose de valable à vos connaissances ou à votre état d'esprit ?",
        ],
    },
    {
        "key": "conclusion",
        "title": "Conclusion & Nouvelles Intentions",
        "color": PALETTE["amber"],
        "questions": [
            "Quelle est la décision ou l'intention majeure que tu prends aujourd'hui pour protéger ton énergie et avancer vers ta souveraineté ?",
            "Quels ajustements vas-tu faire sur tes Règles du Système suite à cette analyse ?",
        ],
    },
]

# Données pré-remplies : audit annuel du 17 mai 2026 (randonnée)
_ANNUEL_2026: dict[str, str] = {
    "theme1": (
        "Q: Vous plaignez-vous souvent de « vous sentir mal » ?\n"
        "R: Je me plains souvent de me sentir seul et régulièrement que les cours n'ont pas de sens. "
        "Je ne me plains jamais que ça va mal. La cause est probablement que je considère ça comme futile "
        "et que je ne souhaite pas être plaint mais respecté. Les sources de mes plaintes sont intérieures "
        "et causées par mes échecs : mon couple avec Marie et mes notes par mon désintérêt.\n\n"
        "Q: Souffrez-vous d'indigestion ?\n"
        "R: Non, j'ai appris à manger selon mes besoins et je suis rarement irritable.\n\n"
        "Q: Négligez-vous votre apparence physique ?\n"
        "R: Je néglige mon apparence (vêtement principalement) car je crois en l'authenticité et au pouvoir "
        "de la simplicité. Je suis souvent en jeans t-shirt. Par contre de plus en plus, je suis concerné par "
        "la qualité de mes vêtements. Pour l'apparence que j'envoie au monde, je cherche en toute circonstance "
        "à paraître sûr de moi et calme — j'y porte une intention constante.\n\n"
        "Q: Êtes-vous parfois au comble de l'exaltation et à d'autres moments dans l'abattement ?\n"
        "R: Mon énergie fluctue mais pas au point d'atteindre un tel delta. Je dirais que je me sens "
        "dynamique 90% du temps et le restant je me perds dans des illusions (écran, procrastination).\n\n"
        "Q: Avez-vous recours à l'alcool, aux narcotiques ou au tabac ?\n"
        "R: Non, l'alcool reste festif. J'apprends que le pouvoir de la volonté a ses limites — "
        "je préfère l'approche systémique qui consiste à bâtir un système d'habitudes adapté à mes "
        "propres contraintes et à ma personnalité. Augmenter la friction vers ce dont je veux m'écarter, "
        "réduire celle vers où je veux tendre (Atomic Habits, James Clear).\n\n"
        "Q: La vie vous semble-t-elle futile ?\n"
        "R: La vie me semble passionnante et mon avenir me paraît viable. Ce qui l'est moins est ma foi "
        "en l'avenir quant aux conflits et catastrophe climatique future qui crée un sentiment d'urgence "
        "et d'incertitude. Je ne m'apitoie pas sur moi-même — je cherche à me préparer au mieux au monde "
        "qui arrive, c'est pour cela que je veux faire la réserve et que j'ai bifurqué vers la data IA."
    ),
    "theme2": (
        "Q: Avez-vous un but bien précis ?\n"
        "R: Pour la robotique, mon projet Sentry et j'ai fait part à Tim de ma volonté de creuser ces sujets. "
        "Pour la finance, je budgétise — AV et PEA ouverts il y a 1 an. Mon but à terme : évoluer dans un corps "
        "sain voir haut niveau et participer aux enjeux mondiaux (IA, défense, santé — semi-conducteurs, "
        "systèmes autonomes, superintelligence ou avancées médicales disruptives).\n\n"
        "Q: Aimez-vous votre travail ?\n"
        "R: Oui, je suis fier d'avoir trouvé Winnove MED car c'est dans le sujet que je souhaite appréhender. "
        "Par contre la réalité me rattrape : au-delà de ce que l'on apprend, le nom de l'entreprise joue aussi "
        "un rôle dans le recrutement.\n\n"
        "Q: Qu'est-ce que vous désirez le plus au monde ?\n"
        "R: Être un « homme à tout faire ». Avoir les connaissances et expériences qui me permettent de réagir "
        "avec calme et sérénité à n'importe quelle situation. Maîtriser mon corps, mon esprit, mes émotions "
        "et vivre de multiples expériences, être confronté aux dangers et à l'aventure. Chaque jour est "
        "consacré à cet objectif — mon système lui est dédié.\n\n"
        "Q: Au SUCCÈS ou à l'ÉCHEC ?\n"
        "R: SUCCÈS. La plupart du temps je finis, mais dans quelques cas cela prend plus de temps que prévu.\n\n"
        "Q: Votre occupation vous inspire-t-elle foi et espoir ?\n"
        "R: Mes périodes école sont à l'opposé de m'apporter la foi. C'est pour cela que je cherche à "
        "m'accrocher au reste qui a du sens : les amitiés faites sur place, les opportunités (alternance, "
        "proximité Airbus).\n\n"
        "Q: Avez-vous appris à noyer vos ennuis ?\n"
        "R: J'ai appris à laisser les week-ends pour le travail de réflexion et mieux aligner mes efforts "
        "là où ils font sens. Je suis très autonome pour gérer mon temps.\n\n"
        "Q: En 24h...\n"
        "R: a. 11h (taff, école, manger, ménage) — b. 9h — c. 2h30 (sport 1h + 1h30 lecture/jeux) — "
        "d. 1h30 — e. 0\n\n"
        "Q: Possessions matérielles ou pouvoir de contrôler vos pensées ?\n"
        "R: Être un homme à tout faire passe par contrôler ce que je pense. Si je pouvais arrêter de penser "
        "à Marie et à comment j'aurais pu mieux faire les choses plutôt que de passer à autre chose, je le "
        "ferais. Les biens matériels arriveront avec le reste."
    ),
    "theme3": (
        "Q: Évitez-vous délibérément l'association avec une personne ?\n"
        "R: Je ne dirais pas que je fuis. Ces derniers temps j'ai trouvé un groupe avec qui sortir me semble "
        "profitable mentalement. Je me méfie des interactions vides de sens et de postérité — je suis quelqu'un "
        "qui aime garder longtemps les personnes que j'aime près de moi et j'ai beaucoup plus de mal à les voir "
        "partir.\n\n"
        "Q: Qui a le plus d'influence sur vous ?\n"
        "R: Sûrement mon père et mes amis. La seule personne qui avait une influence négative sur moi était "
        "Marie car elle ne me permettait pas de devenir un homme à tout faire, mais elle m'a quitté. En général "
        "les mauvaises influences ne restent pas longtemps avec moi.\n\n"
        "Q: Critiquez-vous les autres à la moindre provocation ?\n"
        "R: Jamais, j'essaie en toute circonstance de féliciter l'action chez autrui et d'y trouver quelque "
        "chose. Lorsque les autres me provoquent, je ne réagis simplement pas. Je suis passionné dans ma "
        "conversation, pas sarcastique.\n\n"
        "Q: Quelqu'un vous harcèle-t-il ?\n"
        "R: Non, personne ne me veut du mal ni me tourmente en ce moment.\n\n"
        "Q: Avez-vous une méthode pour vous protéger des influences négatives ?\n"
        "R: Pour évaluer si une influence est négative, je vois si je me rapproche de mes objectifs tout en "
        "la côtoyant. J'élabore mes opinions en me basant sur celles des autres pour construire mon propre avis. "
        "J'ai encore du mal à me faire un avis construit sans aide des autres.\n\n"
        "Q: Qui vous encourage le plus ?\n"
        "R: Personne ne me pousse réellement, je le fais assez moi-même. Mon père m'apporte la sagesse et la "
        "prudence. Personne ne me décourage.\n\n"
        "Q: Qu'avez-vous appris sur vous-même en étudiant vos amis ?\n"
        "R: Mes amis sont généralement sûrs d'eux, ont aussi de grandes ambitions. Je leur ressemble beaucoup. "
        "Certains supérieurs (Lucas, Pol), d'autres moins (Côme, Lilouane).\n\n"
        "Q: Est-il de votre devoir de partager les soucis des autres ?\n"
        "R: Non, je considère que chacun a ses propres soucis. Je suis convaincu que la résolution de nos "
        "problèmes passe par une réflexion personnelle et l'action, non par le partage seul.\n\n"
        "Q: Vous laissez-vous impressionner par les titres et les richesses ?\n"
        "R: Oui, je suis impressionné par les gens qui ont réussi dans leur domaine — cette admiration me donne "
        "du carburant. Ce qui m'intéresse chez les gens : leur vision pour le futur et leurs expériences passées.\n\n"
        "Q: Quel est le plus grand personnage vivant de votre époque ?\n"
        "R: À mon avis sûrement Xi Jinping pour sa vision et sa méthodologie implacable pour amener la Chine "
        "sur le devant de la scène internationale dans tous les domaines. Il m'est supérieur à tous les niveaux : "
        "compréhension du monde, richesse, pouvoir."
    ),
    "theme4": (
        "Q: Souffrez-vous d'une des 6 peurs fondamentales ?\n"
        "R: Je n'ai plus peur de la perte d'amour, car je le vis en ce moment. La critique m'atteint rarement. "
        "Je redoute la pauvreté mais n'en ai pas peur car j'estime qu'elle sera temporaire. La maladie est ce "
        "que je redoute le plus car je suis trop attaché à ma santé et ma vitalité. Je n'ai pas peur de la mort "
        "mais j'ai peur de mourir avant mes parents car j'ai vu les ravages de cette souffrance.\n\n"
        "Q: Pouvez-vous nommer 3 de vos faiblesses ?\n"
        "R: De penser sans cesse à ma vie imaginaire avec Marie (faiblesse d'esprit quant à ma rupture). "
        "Ne pas prendre en compte l'état de fatigue de mon corps ce qui l'abîme. Ne pas dire quand ça va pas "
        "ce qui provoque une grande solitude. Pour les surmonter : j'écris à Marie virtuellement, je me force "
        "à suivre un plan dimensionné pour accorder du repos à mon corps, je fais le point avec moi-même sur "
        "ce qui m'apporte vraiment de la valeur.\n\n"
        "Q: Combien avez-vous de sources d'ennui ?\n"
        "R: Les reels YouTube et mes cours. Je tolère les cours parce que j'en ai besoin pour le diplôme et "
        "pour être crédible en entretien. Pour les reels, je ne les tolère pas — cela m'arrive plus souvent "
        "quand je reviens sur Compiègne ou à des moments de perte de momentum.\n\n"
        "Q: Analysez-vous vos erreurs ?\n"
        "R: Oui, je fais ce travail de feedbacks de manière hebdomadaire. Pour les blessures en sport, j'essaie "
        "d'écouter plus mon corps — un jour de récup vaut mieux que le surentraînement.\n\n"
        "Q: En vieillissant, augmentez-vous votre confiance ?\n"
        "R: Elle augmente graduellement quand je suis confronté à des situations nouvelles, c'est pour cela "
        "que je souhaite prendre des risques.\n\n"
        "Q: Estimeriez-vous que vous êtes un « faible » si vous laissiez les autres penser à votre place ?\n"
        "R: Pas un faible mais je pense que ma pensée est influencée en grande partie par les autres. "
        "J'aime la vision orientale qui différencie l'ego de mes pensées. Mon ego change d'avis souvent "
        "et s'adapte au monde effréné, par contre au fond de moi vivent des choses plus durables.\n\n"
        "Q: Avez-vous recours à l'autosuggestion ?\n"
        "R: Non, je ne crois pas que répéter quelque chose le rende vrai. Pour me faire penser quelque chose "
        "il faut que je le vive par les sens. Mon état d'esprit est naturellement orienté vers le positif.\n\n"
        "Q: La journée d'aujourd'hui a-t-elle ajouté quelque chose de valable ?\n"
        "R: Pas vraiment, la plupart je le savais déjà car je fais régulièrement ce travail. Ce qui "
        "m'apporterait serait de comparer mes réponses d'il y a longtemps pour voir une évolution. "
        "Par contre elle a été très agréable et la nature ne cessera de m'apaiser."
    ),
    "conclusion": "",
}


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS DB
# ─────────────────────────────────────────────────────────────────────────────


def _table_exists(conn, name: str) -> bool:
    return (
        conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
        is not None
    )


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS DB — Notes pour trop tard
# ─────────────────────────────────────────────────────────────────────────────


def _npt_tables_ready() -> bool:
    with db_session() as conn:
        return _table_exists(conn, "npt_personnes") and _table_exists(conn, "npt_notes")


def _npt_get_persons() -> list[dict]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM npt_personnes ORDER BY "
            "CASE etat WHEN 'En vie et proche' THEN 0 WHEN 'Mort' THEN 1 ELSE 2 END, "
            "COALESCE(proximite, 0) DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def _npt_get_notes(personne_id: int) -> list[dict]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM npt_notes WHERE personne_id=? ORDER BY date_note DESC, id DESC",
            (personne_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def _npt_add_note(personne_id: int, date_note: str, contenu: str) -> None:
    with db_session() as conn:
        conn.execute(
            "INSERT INTO npt_notes (personne_id, date_note, contenu) VALUES (?,?,?)",
            (personne_id, date_note, contenu),
        )


def _npt_add_person(
    prenom: str, nom: str, liens: list[str], etat: str, proximite: int | None
) -> int:
    with db_session() as conn:
        cur = conn.execute(
            "INSERT INTO npt_personnes (prenom, nom, liens, etat, proximite) VALUES (?,?,?,?,?)",
            (prenom, nom, ",".join(liens), etat, proximite),
        )
        return cur.lastrowid


# ─────────────────────────────────────────────────────────────────────────────
# NOTION BLOCK PARSING
# ─────────────────────────────────────────────────────────────────────────────


def _parse_notion_blocks(blocks: list[dict]) -> dict:
    """
    Parse Notion page blocks into audit_narrative field dict.
    Detects sections II-VI from heading_2 markers.
    """
    current_section: str | None = None
    sections: dict[str, list[tuple[str, str]]] = {}

    for block in blocks:
        btype = block.get("type", "")
        data = block.get(btype, {})
        if not isinstance(data, dict):
            continue
        rich = data.get("rich_text", [])
        text = "".join(t.get("plain_text", "") for t in rich).strip()

        if btype == "heading_2":
            # Check longest prefixes first to avoid "II." matching inside "III."
            t = text.strip()
            if t.startswith("VI.") or "PLAN DE BATAILLE" in t:
                current_section = "plan"
            elif t.startswith("V.") or "ALIGNEMENT" in t:
                current_section = "alignement"
            elif t.startswith("IV.") or "OMBRE" in t:
                current_section = "ombre"
            elif t.startswith("III.") or "PENTAGONE" in t:
                current_section = "pentagone"
            elif t.startswith("II.") or "ÉTAT DU SYSTÈME" in t:
                current_section = "stasie"
            else:
                current_section = None
            continue

        if not current_section or not text:
            continue
        sections.setdefault(current_section, []).append((btype, text))

    result: dict = {}

    # ── II. STASIE ────────────────────────────────────────────────────────────
    if "stasie" in sections:
        combined = "\n".join(t for _, t in sections["stasie"])
        m = re.search(r"[Jj]auge[^:]*:\s*(\d+)", combined)
        if m:
            result["jauge_energie"] = int(m.group(1))
        m = re.search(r"[Aa]lerte [Rr]ouge[^:]*:\s*[^\n]*?(OUI|NON)", combined, re.IGNORECASE)
        if m:
            result["alerte_rouge"] = 1 if m.group(1).upper() == "OUI" else 0
        m = re.search(r"[Cc]orrection[^:]*:\s*(.+?)(?=\n[A-ZÀ-Ü]|\Z)", combined, re.DOTALL)
        if m:
            val = m.group(1).strip()
            if val.upper() not in ("AUCUNE", "NON", ""):
                result["correction_immediate"] = val

    # ── III. PENTAGONE ────────────────────────────────────────────────────────
    if "pentagone" in sections:
        PILIER_FIELDS = [
            ("VIGUEUR", "pentagone_vigueur"),
            ("LOGOS", "pentagone_logos"),
            ("FORGE", "pentagone_forge"),
            ("RÉSONANCE", "pentagone_resonance"),
            ("RESONANCE", "pentagone_resonance"),
            ("SYSTÈME", "pentagone_systeme"),
            ("SYSTEME", "pentagone_systeme"),
        ]
        for _, text in sections["pentagone"]:
            upper = text.upper()
            for pilier, field in PILIER_FIELDS:
                if upper.startswith(pilier) and field not in result:
                    result[field] = text
                    break

    # ── IV. OMBRE ─────────────────────────────────────────────────────────────
    if "ombre" in sections:
        combined = "\n".join(t for _, t in sections["ombre"] if not t.startswith("Confrontation"))
        m = re.search(
            r"Signal de [Mm][eé]diocrit[eé]\s*:(.+?)(?=Le Consommateur|Le Menteur|\Z)",
            combined,
            re.DOTALL | re.IGNORECASE,
        )
        result["ombre_mediocrite"] = m.group(1).strip() if m else combined
        m = re.search(
            r"Le Consommateur\s*:(.+?)(?=Signal|Le Menteur|\Z)",
            combined,
            re.DOTALL | re.IGNORECASE,
        )
        if m:
            result["ombre_consommateur"] = m.group(1).strip()
        m = re.search(
            r"Le Menteur\s*:(.+?)(?=Signal|Le Consommateur|\Z)",
            combined,
            re.DOTALL | re.IGNORECASE,
        )
        if m:
            result["ombre_menteur"] = m.group(1).strip()

    # ── V. ALIGNEMENT ─────────────────────────────────────────────────────────
    if "alignement" in sections:
        result["alignement_fmir"] = "\n".join(
            t for _, t in sections["alignement"] if not t.startswith("Rappel")
        )

    # ── VI. PLAN ──────────────────────────────────────────────────────────────
    if "plan" in sections:
        plan_texts = [t for _, t in sections["plan"] if t]
        for line in plan_texts:
            m = re.search(r"[Pp]riorit[eé][^:]*:\s*(.+)", line, re.DOTALL)
            if m and "plan_priorite_unique" not in result:
                result["plan_priorite_unique"] = m.group(1).strip()
            m = re.search(r"[Aa]justement[^:]*:\s*(.+)", line, re.DOTALL)
            if m and "plan_ajustement_algo" not in result:
                result["plan_ajustement_algo"] = m.group(1).strip()
        if not result.get("plan_priorite_unique") and plan_texts:
            result["plan_priorite_unique"] = "\n".join(plan_texts)

    return result


def _load_audit_data(selected_id: int) -> dict:
    """
    Load audit_narrative from SQLite; fallback to Notion blocks if empty.
    Returns dict with extra key '_source': 'db' | 'notion' | 'empty'.
    """
    with db_session() as conn:
        existing = conn.execute(
            "SELECT * FROM audit_narrative WHERE semaine_id = ?", (selected_id,)
        ).fetchone()
        sa_row = conn.execute(
            "SELECT notion_page_id FROM semaines_audit WHERE id = ?", (selected_id,)
        ).fetchone()

    if existing:
        return {"_source": "db", **dict(existing)}

    notion_page_id = sa_row["notion_page_id"] if sa_row else None
    if notion_page_id:
        try:
            from src.collectors.notion_api import NotionClient

            client = NotionClient()
            blocks = client.get_page_blocks(notion_page_id)
            parsed = _parse_notion_blocks(blocks)
            if parsed:
                return {"_source": "notion", **parsed}
        except Exception:
            pass

    return {"_source": "empty"}


# ─────────────────────────────────────────────────────────────────────────────
# TAB 1 : AUDIT HEBDOMADAIRE (Sections II–VI)
# ─────────────────────────────────────────────────────────────────────────────


def _render_audit_hebdo(current_week: dict | None) -> None:
    st.markdown("### Audit Hebdomadaire — Template Complet")

    with db_session() as conn:
        if not _table_exists(conn, "audit_narrative"):
            st.info("Table `audit_narrative` non initialisée. Lancez `python main.py init-db`.")
            return
        all_weeks = conn.execute(
            "SELECT id, week_label, week_start FROM semaines_audit ORDER BY week_start DESC LIMIT 52"
        ).fetchall()

    if not all_weeks:
        st.info("Aucune semaine disponible.")
        return

    week_ids = [w["id"] for w in all_weeks]
    week_labels = {w["id"]: w["week_label"] for w in all_weeks}
    default_idx = 0
    if current_week and current_week["id"] in week_ids:
        default_idx = week_ids.index(current_week["id"])

    selected_id = st.selectbox(
        "Semaine",
        options=week_ids,
        format_func=lambda x: week_labels[x],
        index=default_idx,
        key="audit_hebdo_week_sel",
    )

    # Per-week data key: loads fresh when week changes (key not in session_state)
    _data_key = f"_ah_data_{selected_id}"
    if _data_key not in st.session_state:
        with st.spinner("Chargement…"):
            st.session_state[_data_key] = _load_audit_data(selected_id)

    d = st.session_state[_data_key]
    source = d.get("_source", "empty")

    col_info, col_reload = st.columns([4, 1])
    with col_info:
        st.markdown(f"**{week_labels[selected_id]}**")
        if source == "notion":
            st.caption("Données importées depuis Notion — sauvegardez pour les ancrer localement.")
    with col_reload:
        if st.button("↺ Recharger", key=f"reload_{selected_id}", use_container_width=True):
            st.session_state.pop(_data_key, None)
            st.rerun()

    # ── Formulaire (sans key= sur les widgets : value= pilote tout) ───────────
    with st.form(f"audit_hebdo_form_{selected_id}"):
        st.markdown(
            f'<div style="border-left:3px solid {PALETTE["amber"]};padding:4px 14px;margin-bottom:8px;">'
            f"<strong>II. ÉTAT DU SYSTÈME (STASIE)</strong></div>",
            unsafe_allow_html=True,
        )
        col_j, col_a = st.columns([2, 1])
        with col_j:
            jauge = st.slider(
                "Jauge d'Énergie (1–10)",
                1,
                10,
                value=int(d.get("jauge_energie") or 6),
            )
        with col_a:
            alerte = st.checkbox(
                "Alerte Rouge",
                value=bool(d.get("alerte_rouge")),
                help="Ai-je menti sur mes actions ou raté un audit cette semaine ?",
            )
        correction = st.text_area(
            "Correction Immédiate (si alerte rouge)",
            value=d.get("correction_immediate") or "",
            height=60,
            placeholder="Définir l'action de réinitialisation…",
        )

        st.markdown(
            f'<div style="border-left:3px solid {PALETTE["blue_green"]};padding:4px 14px;margin:12px 0 8px;">'
            f"<strong>III. LE PENTAGONE (DYNA)</strong></div>",
            unsafe_allow_html=True,
        )
        col_p1, col_p2 = st.columns(2)
        with col_p1:
            penta_vigueur = st.text_area(
                "VIGUEUR — Force / Endurance / FMIR / Santé",
                value=d.get("pentagone_vigueur") or "",
                height=90,
                placeholder="Séances effectuées · TSB · Avancées FMIR · Tensions…",
            )
            penta_forge = st.text_area(
                "FORGE — Orchestration / Nano-Sentry / Winnove",
                value=d.get("pentagone_forge") or "",
                height=90,
                placeholder="Processus automatisés · Étape franchie · Impact entreprise…",
            )
            penta_systeme = st.text_area(
                "SYSTÈME — Capture & Planification / Habits",
                value=d.get("pentagone_systeme") or "",
                height=90,
                placeholder="Flux Make/Notion sans friction ? · Source de friction habits…",
            )
        with col_p2:
            penta_logos = st.text_area(
                "LOGOS — GPA / Veille / Huberman",
                value=d.get("pentagone_logos") or "",
                height=90,
                placeholder="Focus semaine · Sujet exploré · Concept physiologique…",
            )
            penta_resonance = st.text_area(
                "RÉSONNANCE — Service / Relations / Mémoire",
                value=d.get("pentagone_resonance") or "",
                height=90,
                placeholder="Service invisible · Temps proches · Gratitude…",
            )

        st.markdown(
            f'<div style="border-left:3px solid {GRAY};padding:4px 14px;margin:12px 0 8px;">'
            f"<strong>IV. L'OMBRE (L'Anti-Soi)</strong></div>",
            unsafe_allow_html=True,
        )
        col_o1, col_o2, col_o3 = st.columns(3)
        with col_o1:
            ombre_med = st.text_area(
                "Signal de Médiocrité",
                value=d.get("ombre_mediocrite") or "",
                height=80,
                placeholder="Tâche administrative critique reportée ?",
            )
        with col_o2:
            ombre_cons = st.text_area(
                "Le Consommateur",
                value=d.get("ombre_consommateur") or "",
                height=80,
                placeholder="Temps écran : création ou consommation passive ?",
            )
        with col_o3:
            ombre_men = st.text_area(
                "Le Menteur",
                value=d.get("ombre_menteur") or "",
                height=80,
                placeholder="Ai-je trahi le journal pour masquer une faiblesse ?",
            )

        st.markdown(
            f'<div style="border-left:3px solid {PALETTE["sky_blue"]};padding:4px 14px;margin:12px 0 8px;">'
            f"<strong>V. ALIGNEMENT 2026</strong></div>",
            unsafe_allow_html=True,
        )
        fmir_statut = st.text_input(
            "Dossier CIRFA / FMIR — Statut actuel",
            value=d.get("alignement_fmir") or "",
            placeholder="Ex : dossier médical envoyé, convocation reçue…",
        )

        st.markdown(
            f'<div style="border-left:3px solid {PALETTE["amber"]};padding:4px 14px;margin:12px 0 8px;">'
            f"<strong>VI. PLAN DE BATAILLE — SEMAINE N+1</strong></div>",
            unsafe_allow_html=True,
        )
        col_bat1, col_bat2 = st.columns(2)
        with col_bat1:
            plan_prio = st.text_area(
                "La Priorité Unique (The One Thing)",
                value=d.get("plan_priorite_unique") or "",
                height=90,
                placeholder="Si je ne fais que ceci, la semaine est une réussite…",
            )
        with col_bat2:
            plan_adj = st.text_area(
                "Ajustement de l'Algorithme",
                value=d.get("plan_ajustement_algo") or "",
                height=90,
                placeholder="Changement précis pour réduire la friction de la semaine passée…",
            )

        submitted = st.form_submit_button("Sauvegarder l'audit", use_container_width=True)

    if submitted:
        existing_in_db = source == "db"
        with db_session() as conn:
            try:
                if existing_in_db:
                    conn.execute(
                        """UPDATE audit_narrative
                           SET jauge_energie=?, alerte_rouge=?, correction_immediate=?,
                               pentagone_vigueur=?, pentagone_logos=?, pentagone_forge=?,
                               pentagone_resonance=?, pentagone_systeme=?,
                               ombre_mediocrite=?, ombre_consommateur=?, ombre_menteur=?,
                               alignement_fmir=?, plan_priorite_unique=?, plan_ajustement_algo=?,
                               updated_at=datetime('now')
                           WHERE semaine_id=?""",
                        (
                            jauge,
                            int(alerte),
                            correction or None,
                            penta_vigueur or None,
                            penta_logos or None,
                            penta_forge or None,
                            penta_resonance or None,
                            penta_systeme or None,
                            ombre_med or None,
                            ombre_cons or None,
                            ombre_men or None,
                            fmir_statut or None,
                            plan_prio or None,
                            plan_adj or None,
                            selected_id,
                        ),
                    )
                else:
                    conn.execute(
                        """INSERT INTO audit_narrative
                           (semaine_id, jauge_energie, alerte_rouge, correction_immediate,
                            pentagone_vigueur, pentagone_logos, pentagone_forge,
                            pentagone_resonance, pentagone_systeme,
                            ombre_mediocrite, ombre_consommateur, ombre_menteur,
                            alignement_fmir, plan_priorite_unique, plan_ajustement_algo)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            selected_id,
                            jauge,
                            int(alerte),
                            correction or None,
                            penta_vigueur or None,
                            penta_logos or None,
                            penta_forge or None,
                            penta_resonance or None,
                            penta_systeme or None,
                            ombre_med or None,
                            ombre_cons or None,
                            ombre_men or None,
                            fmir_statut or None,
                            plan_prio or None,
                            plan_adj or None,
                        ),
                    )
                conn.commit()
                st.session_state.pop(_data_key, None)  # force reload from DB next render
                st.success("Audit enregistré.")
                st.rerun()
            except Exception as exc:
                st.error(f"Erreur : {exc}")


# ─────────────────────────────────────────────────────────────────────────────
# TAB 2 : AUDIT TRIMESTRIEL
# ─────────────────────────────────────────────────────────────────────────────


def _render_audit_trimestriel() -> None:
    st.markdown("### Audit Trimestriel — Bilan & Intentions")

    today = datetime.date.today()
    saison_defaut = _SAISON_PAR_MOIS.get(today.month, "Printemps")

    col_s, col_y = st.columns([2, 1])
    with col_s:
        saison = st.selectbox(
            "Saison", _SAISONS, index=_SAISONS.index(saison_defaut), key="trim_saison"
        )
    with col_y:
        annee = st.number_input(
            "Année", min_value=2024, max_value=2040, value=today.year, step=1, key="trim_annee"
        )

    with db_session() as conn:
        if not _table_exists(conn, "audit_trimestriel"):
            st.info("Table non initialisée. Lancez `python main.py init-db`.")
            return
        row = conn.execute(
            "SELECT * FROM audit_trimestriel WHERE saison=? AND annee=?", (saison, annee)
        ).fetchone()
        ex = dict(row) if row else {}

    st.markdown("")

    all_vals: dict[str, str] = {}
    annee_int = int(annee)

    with st.form(f"audit_trim_form_{saison}_{annee_int}"):
        for partie in _TRIM_PARTIES:
            st.markdown(
                f'<div style="border-left:3px solid {partie["color"]};padding:4px 14px;margin:14px 0 10px;">'
                f"<strong>{partie['title']}</strong></div>",
                unsafe_allow_html=True,
            )
            for field_key, label, hint in partie["champs"]:
                st.caption(hint)
                all_vals[field_key] = st.text_area(
                    label,
                    value=ex.get(field_key) or "",
                    height=110,
                    key=f"trim_{saison}_{annee_int}_{field_key}",
                )

        submitted = st.form_submit_button(
            f"Sauvegarder — {saison} {annee}", use_container_width=True
        )

    if submitted:
        with db_session() as conn:
            try:
                if ex:
                    set_clause = (
                        ", ".join(f"{k}=?" for k in all_vals) + ", updated_at=datetime('now')"
                    )
                    conn.execute(
                        f"UPDATE audit_trimestriel SET {set_clause} WHERE saison=? AND annee=?",
                        (*all_vals.values(), saison, annee),
                    )
                else:
                    keys = ", ".join(["saison", "annee"] + list(all_vals.keys()))
                    placeholders = ", ".join(["?"] * (2 + len(all_vals)))
                    conn.execute(
                        f"INSERT INTO audit_trimestriel ({keys}) VALUES ({placeholders})",
                        (saison, annee, *all_vals.values()),
                    )
                conn.commit()
                st.success(f"Audit {saison} {annee} enregistré.")
                st.rerun()
            except Exception as exc:
                st.error(f"Erreur : {exc}")

    # Historique des audits trimestriels
    with db_session() as conn:
        hist = (
            conn.execute(
                "SELECT saison, annee, created_at FROM audit_trimestriel ORDER BY annee DESC, created_at DESC"
            ).fetchall()
            if _table_exists(conn, "audit_trimestriel")
            else []
        )

    if hist:
        st.markdown("---")
        st.markdown("#### Audits précédents")
        cols = st.columns(min(len(hist), 4))
        for i, h in enumerate(hist):
            with cols[i % 4]:
                st.markdown(
                    f'<div style="border-left:2px solid {PALETTE["blue_green"]};'
                    f'padding:4px 10px;font-size:.85rem;">'
                    f"<strong>{h['saison']} {h['annee']}</strong></div>",
                    unsafe_allow_html=True,
                )


# ─────────────────────────────────────────────────────────────────────────────
# TAB 3 : AUDIT ANNUEL
# ─────────────────────────────────────────────────────────────────────────────


def _render_audit_annuel() -> None:
    st.markdown("### Audit Annuel — Auto-Analyse Profonde")
    st.caption("Dernière édition complète : 17 mai 2026 (randonnée).")

    today = datetime.date.today()
    annee = st.number_input(
        "Année de l'audit",
        min_value=2024,
        max_value=2040,
        value=today.year,
        step=1,
        key="annuel_annee",
    )
    date_audit = st.date_input("Date de réalisation", value=today, key="annuel_date")

    with db_session() as conn:
        if not _table_exists(conn, "audit_annuel"):
            st.info("Table non initialisée. Lancez `python main.py init-db`.")
            return
        row = conn.execute("SELECT * FROM audit_annuel WHERE annee=?", (annee,)).fetchone()
        ex = dict(row) if row else {}

    annee_int = int(annee)
    is_2026_empty = annee_int == 2026 and not ex

    theme_vals: dict[str, str] = {}

    with st.form(f"audit_annuel_form_{annee_int}"):
        for theme in _ANNUEL_THEMES:
            tkey = theme["key"]
            st.markdown(
                f'<div style="border-left:3px solid {theme["color"]};'
                f'padding:4px 14px;margin:16px 0 10px;">'
                f"<strong>{theme['title']}</strong></div>",
                unsafe_allow_html=True,
            )
            questions_md = "\n".join(f"- {q}" for q in theme["questions"])
            st.markdown(
                f'<div style="font-size:.82rem;color:#8ecae6;opacity:.75;'
                f'margin-bottom:8px;white-space:pre-line;">{questions_md}</div>',
                unsafe_allow_html=True,
            )
            default_val = ex.get(tkey) or (_ANNUEL_2026.get(tkey, "") if is_2026_empty else "")
            theme_vals[tkey] = st.text_area(
                f"Réponses — {theme['title'].split('—')[0].strip()}",
                value=default_val,
                height=200 if tkey not in ("conclusion",) else 120,
                key=f"annuel_{annee_int}_{tkey}",
                label_visibility="collapsed",
                placeholder="Tes réponses ici…",
            )

        submitted = st.form_submit_button(f"Sauvegarder — Audit {annee}", use_container_width=True)

    if submitted:
        with db_session() as conn:
            try:
                if ex:
                    conn.execute(
                        """UPDATE audit_annuel
                           SET date_audit=?, theme1=?, theme2=?, theme3=?, theme4=?,
                               conclusion=?, updated_at=datetime('now')
                           WHERE annee=?""",
                        (
                            date_audit.isoformat(),
                            theme_vals.get("theme1"),
                            theme_vals.get("theme2"),
                            theme_vals.get("theme3"),
                            theme_vals.get("theme4"),
                            theme_vals.get("conclusion"),
                            annee,
                        ),
                    )
                else:
                    conn.execute(
                        """INSERT INTO audit_annuel
                           (annee, date_audit, theme1, theme2, theme3, theme4, conclusion)
                           VALUES (?,?,?,?,?,?,?)""",
                        (
                            annee,
                            date_audit.isoformat(),
                            theme_vals.get("theme1"),
                            theme_vals.get("theme2"),
                            theme_vals.get("theme3"),
                            theme_vals.get("theme4"),
                            theme_vals.get("conclusion"),
                        ),
                    )
                conn.commit()
                st.success(f"Audit {annee} enregistré.")
                st.rerun()
            except Exception as exc:
                st.error(f"Erreur : {exc}")

    # Liste des années enregistrées
    with db_session() as conn:
        years = (
            conn.execute(
                "SELECT annee, date_audit FROM audit_annuel ORDER BY annee DESC"
            ).fetchall()
            if _table_exists(conn, "audit_annuel")
            else []
        )

    if years:
        st.markdown("---")
        st.markdown("#### Années enregistrées")
        cols = st.columns(min(len(years), 5))
        for i, y in enumerate(years):
            with cols[i % 5]:
                label = y["date_audit"] or str(y["annee"])
                st.markdown(
                    f'<div style="border-left:2px solid {PALETTE["amber"]};'
                    f'padding:4px 10px;font-size:.85rem;">'
                    f"<strong>{y['annee']}</strong><br>"
                    f'<span style="font-size:.75rem;opacity:.65;">{label}</span></div>',
                    unsafe_allow_html=True,
                )


# ─────────────────────────────────────────────────────────────────────────────
# TAB 4 : NOTES POUR TROP TARD
# ─────────────────────────────────────────────────────────────────────────────

_ETAT_COLORS = {
    "En vie et proche": PALETTE["blue_green"],
    "En vie et distant": PALETTE["sky_blue"],
    "Mort": GRAY,
}
_ETAT_ORDER = ["En vie et proche", "Mort", "En vie et distant", ""]
_LIEN_COLORS = {
    "Famille": PALETTE["amber"],
    "Amour": "#b84c8e",
    "Amis": PALETTE["blue_green"],
    "Complexe": GRAY,
}


def _render_notes_trop_tard() -> None:
    st.markdown("### Notes pour trop tard — Mémoire & Présences")
    st.caption("Pour les personnes qui comptent et celles qui ne sont plus là.")

    if not _npt_tables_ready():
        st.info("Tables non initialisées. Lancez `python main.py init-db`.")
        return

    persons = _npt_get_persons()

    if not persons:
        st.info(
            "Aucune personne enregistrée. "
            "Utilise le formulaire ci-dessous ou le script d'import : "
            "`python scripts/import_notion_npt.py`"
        )

    # ── Liste des personnes ──────────────────────────────────────────────────
    for etat_groupe in ["En vie et proche", "Mort", "En vie et distant"]:
        groupe = [p for p in persons if p["etat"] == etat_groupe]
        if not groupe:
            continue
        color = _ETAT_COLORS.get(etat_groupe, GRAY)
        st.markdown(
            f'<div style="border-left:3px solid {color};padding:3px 14px;margin:18px 0 10px;">'
            f'<strong style="font-size:.9rem;text-transform:uppercase;letter-spacing:.08em;">'
            f"{etat_groupe}</strong></div>",
            unsafe_allow_html=True,
        )

        for person in groupe:
            pid = person["id"]
            full_name = f"{person['prenom']} {person['nom']}".strip()
            liens_list = [
                lien.strip() for lien in (person["liens"] or "").split(",") if lien.strip()
            ]
            liens_html = " ".join(
                f'<span style="font-size:.72rem;padding:1px 6px;border-radius:3px;'
                f'background:{_LIEN_COLORS.get(lien, GRAY)}22;color:{_LIEN_COLORS.get(lien, GRAY)};">'
                f"{lien}</span>"
                for lien in liens_list
            )
            prox_html = (
                f'<span style="font-size:.78rem;opacity:.6;">{person["proximite"]}%</span>'
                if person["proximite"] is not None
                else ""
            )
            st.markdown(
                f'<div style="display:flex;align-items:baseline;gap:10px;margin-bottom:4px;">'
                f'<span style="font-size:1rem;">{full_name}</span>'
                f"{liens_html}{prox_html}</div>",
                unsafe_allow_html=True,
            )

            notes = _npt_get_notes(pid)
            with st.expander(f"Notes ({len(notes)})"):
                for note in notes:
                    date_display = note.get("date_note") or "—"
                    contenu = note.get("contenu", "")
                    st.markdown(
                        f'<div style="border-left:2px solid {color}40;padding:6px 12px;'
                        f'margin:4px 0;font-size:.88rem;">'
                        f'<span style="font-size:.75rem;opacity:.55;">{date_display}</span><br>'
                        f'<span style="white-space:pre-wrap;">{contenu}</span></div>',
                        unsafe_allow_html=True,
                    )
                if not notes:
                    st.caption("Aucune note pour cette personne.")

            st.markdown(
                '<hr style="border:none;border-top:1px solid #8ecae620;margin:6px 0;">',
                unsafe_allow_html=True,
            )

    # ── Ajouter une entrée ───────────────────────────────────────────────────
    if persons:
        st.markdown("---")
        st.markdown("#### Ajouter une entrée")
        person_labels = [f"{p['prenom']} {p['nom']}".strip() for p in persons]
        person_ids = [p["id"] for p in persons]

        with st.form("npt_add_note_form"):
            col_sel, col_date = st.columns([2, 1])
            with col_sel:
                selected_idx = st.selectbox(
                    "Personne",
                    range(len(person_labels)),
                    format_func=lambda i: person_labels[i],
                )
            with col_date:
                note_date = st.date_input("Date", value=datetime.date.today())
            new_note = st.text_area(
                "Note",
                height=90,
                placeholder="Ce que je ressens, un souvenir, une pensée…",
            )
            if st.form_submit_button("Ajouter au journal", use_container_width=True):
                if not new_note.strip():
                    st.warning("Écris quelque chose avant d'enregistrer.")
                else:
                    _npt_add_note(
                        person_ids[selected_idx],
                        note_date.isoformat(),
                        new_note.strip(),
                    )
                    st.success(f"Note ajoutée pour {person_labels[selected_idx]}.")
                    st.rerun()

    # ── Nouvelle personne ────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("#### Nouvelle personne")

    with st.form("npt_new_person_form"):
        col_fn, col_ln = st.columns(2)
        with col_fn:
            new_prenom = st.text_input("Prénom")
        with col_ln:
            new_nom = st.text_input("Nom")
        col_l, col_e, col_p = st.columns(3)
        with col_l:
            new_liens = st.multiselect("Lien avec toi", ["Famille", "Amour", "Amis", "Complexe"])
        with col_e:
            new_etat = st.selectbox("État", ["En vie et proche", "En vie et distant", "Mort"])
        with col_p:
            new_prox = st.number_input("Proximité (%)", 0, 100, value=50)
        new_intro = st.text_area("Note initiale (optionnel)", height=80)
        if st.form_submit_button("Créer", use_container_width=True):
            if not new_prenom.strip():
                st.warning("Le prénom est requis.")
            else:
                new_id = _npt_add_person(
                    new_prenom.strip(),
                    new_nom.strip(),
                    new_liens,
                    new_etat,
                    int(new_prox),
                )
                if new_intro.strip():
                    _npt_add_note(new_id, datetime.date.today().isoformat(), new_intro.strip())
                st.success(f"{new_prenom.strip()} ajouté(e).")
                st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# RENDU PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────


def render(current_week: dict | None) -> None:
    st.header("RÉSONNANCE — Écrits & Profondeur")

    tab_hebdo, tab_trim, tab_annuel, tab_notes = st.tabs(
        [
            "Audit hebdo",
            "Audit trimestriel",
            "Audit annuel",
            "Notes pour trop tard",
        ]
    )

    with tab_hebdo:
        _render_audit_hebdo(current_week)

    with tab_trim:
        _render_audit_trimestriel()

    with tab_annuel:
        _render_audit_annuel()

    with tab_notes:
        _render_notes_trop_tard()
