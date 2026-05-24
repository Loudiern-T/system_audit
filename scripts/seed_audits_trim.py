"""Seed script — insert quarterly audits (Hiver 2025, Printemps 2026)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.database.connection import db_session, init_db

AUDITS = [
    {
        "saison": "Hiver",
        "annee": 2025,
        "p1_accomplissements": (
            "J'ai fait ce travail de fixer des objectifs en Mai dernier à la suite de ma rupture avec ma copine "
            "avec qui j'ai duré 4 ans. J'ai réussi à passer en dessous de 36min au 10km et le muscle-up à 20 Kg, "
            "ce dont je suis très fier. J'ai fait un grand travail sur moi pour accepter la situation, j'ai réussi "
            "à écrire dessus, en parler longuement avec mes amis, j'ai finalement le sentiment d'avoir pleinement "
            "accepté la situation. D'un point de vue académique je suis très déçu de moi, j'ai raté mon examen "
            "d'algorithmie car je n'ai pas assez pris d'avance et je ressent une perte de sens pour mes cours "
            "(ce qui créer un manque d'envie). Je suis alternant et au travail j'ai réussi à construire une "
            "application streamlit et je suis content de voir que c'est ma production par contre le fait que je "
            "dépende beaucoup de l'IA pour développer est quelque chose qui me fait peur pour la suite de mon métier."
        ),
        "p1_burnout": (
            "Les cours magistraux, les apprentissage déconnecté de la réalité (selon moi et ce que je fais en "
            "entreprise) de mon école m'ont épuisé mentalement. J'ai commencé à remettre à plus tard mes TD "
            "(car j'ai appris qu'il était inutile de les préparer), prise de note de mes CM et mes révisions "
            "(le vrai problème). J'ai aussi une baisse d'intérêt en matière sportive car je n'ai plus d'objectif."
        ),
        "p1_energie": (
            "Quand je suis avec des amis (lors de nos discussions) et au sport. "
            "Les moments sincères avec mes amis et les séances lourde de street lifting."
        ),
        "p2_direction": (
            "Dans 2 ans et demi, je veux pouvoir être au top de ma forme physiquement : avoir accompli ce que "
            "j'estime comme des milestones (passer en dessous des 35min au 10Km, le muscle up à 30Kg, un Iron-man), "
            "avoir profité de mon temps de vacances pour vivre des moments forts avec ceux que j'aime (GR20 (prévu "
            "pour l'été prochain), la scandinavie), avoir réussi mon diplôme (pas compliqué) et l'utiliser pour "
            "trouver des opportunités dans les métiers de l'application de la data dans la médecine ou dans le "
            "renseignement — faire en sorte de trouver une formation complémentaire pour m'emmener au doctorat "
            "(si possible à l'étranger pour booster le CV, soit à Singapour, soit dans un pays scandinave ou "
            "anglosaxon). Avoir développé une personnalité qui se base sur des principes immuables dans ma vie : "
            "Discipline (accomplir vraiment), Intégrité (être authentique), Reconnaissance (reconnaître l'aide), "
            "Résilience (rebondir à chaque coup dur et l'utiliser pour renforcer ma personnalité)."
        ),
        "p2_piliers": (
            "Ma santé physique (cardio-vasculaire et osseuse (puissance)), l'expression de mes émotions (l'écriture "
            "ou l'échange d'idées), les applications concrètes des sciences des données (savoir dev, aider dans un "
            "domaine critique comme le milieu médical), la résilience (savoir rebondir à chaque coup dur en "
            "m'appuyant sur des principes immuables (comme le cycle de l'absurde de Camus, ou d'autres refs philo "
            "comme le stoïcisme etc..))"
        ),
        "p2_intentions": (
            "Santé physique : utiliser l'hiver comme une phase de reboot en course à pieds pour refaire du stock "
            "d'énergie pour re-commencer des prépas au printemps. Juste maintenir le niveau cardio avec le cyclisme "
            "et le minimum en course (max 2 fois par semaine) pour éviter une reprise trop compliquée mais se focus "
            "plus sur la prise de masse et les compétences autres comme la force.\n"
            "Applications concrètes : Utiliser mes périodes en entreprise dans le milieu de l'orthodontie pour "
            "appliquer les concepts de data science sur un cas clinique concret. Commencer à remplir mon GitHub "
            "personnel de projets pertinents pour ce domaine pour la fin des études.\n"
            "La résilience : M'intéresser à des penseurs (qui sont dans le concret), des méthodes prouvées ou des "
            "activités qui participent de ma résilience. Lire, écrire et discuter."
        ),
        "p3_concretisation": (
            "Santé physique : faire au moins 4 séances de street lifting/semaine, 1 cyclisme et 1 ou 2 courses à "
            "pieds (moins important).\n"
            "Applications concrètes : Comprendre comment fonctionne un modèle de computer vision pour traiter et "
            "identifier une situation médicale normale ou non (prendre l'exemple dans l'orthodontie pour être "
            "défendable auprès du CTO), avoir bouclé un projet complet sur mon GitHub sur un autre sujet (pourquoi "
            "pas sur un sujet lié à la course à pieds ?)\n"
            "La résilience : avoir créé ma propre philosophie basée sur d'autres penseurs en m'appropriant leurs "
            "travaux pour les adapter à ma propre vie."
        ),
        "p3_frictions": (
            "Santé physique : la météo, une blessure due à une surcharge (mauvaise récupération ou sommeil), "
            "trop longues journées.\n"
            "Applications concrètes : le travail académique m'empêche d'avoir plus de temps pour me consacrer à "
            "ce que j'aime vraiment.\n"
            "La résilience : me tourner vers des occupations moins intellectuelles sur mon téléphone qui me "
            "procurent plus d'effet que l'effort de comprendre la pensée de quelqu'un d'autre."
        ),
        "p3_echelle": (
            "Lire un penseur : 3\nÉcrire : 6\nSéance sport : 4\nSide project GitHub : 4"
        ),
        "p4_solutions": (
            "La blessure : temp (sauter la séance ou faire une demi-séance (moins charger)) — long terme : "
            "privilégier la récupération et la souplesse, les jours de cardio, faire de la souplesse en fin de "
            "séance pour préparer le corps au jour d'après.\n"
            "Trop longues journées : temp (sécher 1 ou 2 cours pour libérer du temps) — long terme : travailler "
            "moins longtemps au bureau pour caler la séance de sport au bon moment (d'après le cycle de 24h d'un "
            "homme, il s'agit du matin ?) → être plus efficace dans mon travail perso et l'apprentissage pour "
            "les cours.\n"
            "Distraction téléphone : temp (éteindre le téléphone ou le tenir hors de portée pendant les périodes "
            "voulues) — long terme : décider à l'avance d'une période de distraction totale d'une certaine durée "
            "et en dehors, se tenir à l'écart."
        ),
        "p4_non_negotiable": (
            "Ma séance de sport ou une marche si blessure ou maladie. L'activité sportive est et sera toujours "
            "ma manière de réguler le reste (lien corps ↔ esprit crucial pour moi)."
        ),
    },
    {
        "saison": "Printemps",
        "annee": 2026,
        "p1_accomplissements": (
            "Depuis le 01 décembre (~ 4 mois), j'ai maintenu une exigence élevée. Sur le plan académique, j'ai "
            "validé le GI01 avec un GPA de 4.0 et je me suis investi dans la politique à l'UTC. "
            "Professionnellement, mon Streamlit est opérationnel, j'ai acquis une compréhension fine des "
            "problématiques de ma boîte et ma progression dans la réserve opérationnelle est sur la bonne voie "
            "(dépassant l'ESR). Mon projet pro est désormais plus clair : je m'oriente vers la robotique. Côté "
            "sport, j'ai atteint des records personnels en street lifting : 55kg x 3 en Pull-Ups et 65kg x 3 en "
            "Dips.\n\n"
            'Ressenti : Je me sens fier des projets concrets, mais je suis vidé par les projets "full info" qui '
            "manquent de tangibilité."
        ),
        "p1_burnout": (
            "Je ressens une nette perte d'énergie pour les cours théoriques, marquée par un manque de sens "
            "flagrant en dehors de mon cadre CIFRE. Physiquement, une blessure à l'ischio est un frein majeur : "
            "elle m'empêche de sprinter et de finir mes cycles de sprint. J'ai commencé à procrastiner sur les "
            "cours, mais aussi sur l'intendance (courses et préparation des repas), car mon plan diététique est "
            "trop restrictif. Enfin, je note une tendance à l'évitement : je fuis le silence et les soirées "
            "étudiantes classiques."
        ),
        "p1_energie": (
            "La reprise de contrôle sur ma clarté de projet et la veille géopolitique me boostent. Récemment, "
            "l'apprentissage sur la finance et la souveraineté (comprendre que l'argent sur le compte est une "
            "illusion et passer à l'or) a agi comme un déclencheur de motivation."
        ),
        "p2_direction": (
            "Je veux devenir une personne indépendante et souveraine financièrement, capable d'exprimer ses "
            "émotions de manière sécure. Mes objectifs de compétences incluent la construction d'un réseau solide, "
            "la maîtrise du traitement d'image et la capacité à convaincre un auditoire (SI20, TedX, ou présidence "
            "d'asso). Je recherche des expériences fortes comme une déconnexion numérique totale en nature et "
            "l'exploration de ma liberté relationnelle pour observer ce que cela produit en moi."
        ),
        "p2_piliers": (
            "1. Physique : Le socle vital ; tout découle de ma condition physique.\n"
            "2. Side-Quests : Développer ma souveraineté (finance, géopo, freelance).\n"
            "3. Résonance : Qualité des relations et discussions profondes avec des profils variés.\n"
            "4. Technique : Crédibilité sur le marché et maîtrise des technos qui régissent le monde (IA, SLAM)."
        ),
        "p2_intentions": (
            "Physique : Solidifier mes acquis en force et gagner significativement en souplesse musculaire.\n"
            "Side-Quests : Sanctuariser mon fond d'urgence et anticiper l'arrivée de l'euro numérique (via "
            "Or/Crypto).\n"
            "Résonance : Être pro-actif dans la recherche de discussions enrichissantes et profondes.\n"
            "Technique : Saisir l'opportunité de comprendre le SLAM (reconstruction 3D) pour monter en compétence."
        ),
        "p3_concretisation": (
            "Physique : Atteindre 60kg x 3 en PU et 70kg x 3 en Dips. Toucher le sol mains à plat.\n"
            "Side-Quests : Bloquer un créneau fixe pour la veille géopo et contacter des brokers (Or/Crypto).\n"
            "Résonance : Lire sur des sujets divers pour alimenter les échanges avec autrui.\n"
            "Technique : En entreprise, arriver tôt pour s'assurer 1h30 de focus total sur mes sujets."
        ),
        "p3_frictions": (
            "Physique : Le manque de temps perçu pour la souplesse (+10 min). Si la séance est trop longue, je "
            "risque de décrocher.\n"
            'Side-Quests : Le créneau de veille peut être "volé" par les sollicitations des amis.\n'
            "Résonance & Technique : La fatigue accumulée en entreprise diminue ma capacité de captation d'infos "
            "et réduit mes interactions sociales."
        ),
        "p3_echelle": (
            "Séance de sport : 2 (Modéré : effort fluide et ancré)\n"
            "Lecture : 3 (Soutenu : demande une attention consciente)\n"
            "Veille techno : 4 (Important : pénible, demande une grosse volonté)\n"
            "Deep focus : 5 (Maximal : charge mentale extrême, épuisant)"
        ),
        "p4_solutions": (
            "Fatigue / Souplesse : Si le temps manque, je condense la séance de sport mais je ne saute pas la "
            "souplesse. Sur le long terme, je sanctuarise le week-end en nature pour une récupération totale.\n"
            "Interférences sociales : Si mon créneau de veille est utilisé par mes amis, je le rends amovible. "
            "À long terme, je colle ce créneau directement à la rédaction de mes comptes-rendus (CR).\n"
            "Efficacité pro : Pour contrer la fatigue en entreprise, je maintiens la règle d'arriver tôt pour "
            "travailler sur mes projets personnels avant que la journée ne commence et utilise le sport/week-end "
            "en nature pour reset le mental."
        ),
        "p4_non_negotiable": (
            "Ma séance de sport ou, à défaut (blessure/maladie), une marche de 10 000 pas. Le mouvement est mon "
            "régulateur central (lien corps ↔ esprit)."
        ),
    },
]

SQL_UPSERT = """
INSERT INTO audit_trimestriel (
    saison, annee,
    p1_accomplissements, p1_burnout, p1_energie,
    p2_direction, p2_piliers, p2_intentions,
    p3_concretisation, p3_frictions, p3_echelle,
    p4_solutions, p4_non_negotiable,
    updated_at
) VALUES (
    :saison, :annee,
    :p1_accomplissements, :p1_burnout, :p1_energie,
    :p2_direction, :p2_piliers, :p2_intentions,
    :p3_concretisation, :p3_frictions, :p3_echelle,
    :p4_solutions, :p4_non_negotiable,
    datetime('now')
)
ON CONFLICT(saison, annee) DO UPDATE SET
    p1_accomplissements = excluded.p1_accomplissements,
    p1_burnout          = excluded.p1_burnout,
    p1_energie          = excluded.p1_energie,
    p2_direction        = excluded.p2_direction,
    p2_piliers          = excluded.p2_piliers,
    p2_intentions       = excluded.p2_intentions,
    p3_concretisation   = excluded.p3_concretisation,
    p3_frictions        = excluded.p3_frictions,
    p3_echelle          = excluded.p3_echelle,
    p4_solutions        = excluded.p4_solutions,
    p4_non_negotiable   = excluded.p4_non_negotiable,
    updated_at          = datetime('now');
"""

if __name__ == "__main__":
    init_db()
    with db_session() as conn:
        for audit in AUDITS:
            conn.execute(SQL_UPSERT, audit)
            print(f"  Upserted: {audit['saison']} {audit['annee']}")
    print("Done.")
