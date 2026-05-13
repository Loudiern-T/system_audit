# ROADMAP : AGENT SYSTEM_AUDIT (MVP)

**Projet :** Migration locale du système d'habit-tracking (Strava + Notion + Calculs de Vigueur).
**Objectif :** Remplacer Make.com par une architecture Python modulaire pour automatiser le suivi de la vigueur, de la connaissance et de la structure du système.

---

## CONTEXTE TECHNIQUE

* **Source de données :** API Strava (JSON).
* **Destination :** Base de données Notion (Propriétés de l'Audit Hebdomadaire).
* **Algorithme :** Modèle de Coggan pour la charge d'entraînement (CTL, ATL, TSB).

---

## DÉCOUPAGE LOGIQUE (PHASES)

### PHASE 0 : FONDATIONS ET AUTHENTIFICATION

L'objectif est d'établir la communication sécurisée entre le script local et les API tierces.

* **0.1 Initialisation :** Création de l'arborescence et du fichier `.env` pour les secrets (Notion API Key, Strava Client ID/Secret).
* **0.2 Strava OAuth2 :** Développement du module `auth_manager.py` pour gérer le flux d'autorisation initial, le stockage des tokens dans un fichier JSON local, et la fonction de rafraîchissement automatique (`refresh_token`).

### PHASE 1 : LE COLLECTEUR (VIGUEUR - RAW DATA)

L'objectif est de récupérer les données brutes des entraînements pour alimenter les piliers du Pentagone.

* **1.1 Client Strava :** Créer `strava_client.py` pour récupérer les activités de la semaine passée.
* **1.2 Parsing JSON :** Extraire les variables clés : date de début, type d'activité, temps de déplacement, fréquence cardiaque moyenne/max, et distance.
* **1.3 Backup Local :** Sauvegarde automatique des activités dans `data/activities_raw.json` pour limiter les appels API et permettre des analyses historiques hors ligne.

### PHASE 2 : LE MOTEUR PHYSIOLOGIQUE (ALGORITHME)

L'objectif est de transformer les données de mouvement en métriques de performance et de fatigue.

* **2.1 Calcul du TSS :** Implémenter le calcul du Training Stress Score basé sur l'intensité et la durée de la séance.
* **2.2 Logique de Charge :** Développer le script `fitness_math.py` pour calculer les métriques dynamiques selon le modèle de Coggan :
* **CTL (Fitness) :** 
$$CTL_{t} = CTL_{t-1} + \frac{TSS - CTL_{t-1}}{42}$$


* **ATL (Fatigue) :** 
$$ATL_{t} = ATL_{t-1} + \frac{TSS - ATL_{t-1}}{7}$$


* **TSB (Forme) :** 
$$TSB = CTL - ATL$$




* **2.3 Estimation VO2max :** Calculer la VO2max cible (objectif 70) via le rapport allure/fréquence cardiaque sur les séances d'endurance.

### PHASE 3 : L'INTÉGRATEUR NOTION (POSTING)

L'objectif est de centraliser les résultats dans le dashboard personnel.

* **3.1 Mapping des Propriétés :** Configurer `notion_api.py` pour faire correspondre les variables Python aux colonnes Notion (Vigueur, Logos, Forge, Résonance, Système).
* **3.2 Mise à jour de la Page :** Développer la fonction permettant de cibler l'Audit Hebdomadaire en cours par sa date et d'y injecter les métriques calculées.

### PHASE 4 : EXTENSIONS (LOGOS ET STASIE)

L'objectif est d'intégrer la veille stratégique et la santé numérique au système.

* **4.1 Logos (Veille) :** Script d'automatisation pour traiter les sujets IA, Défense et OTAN et générer un résumé via LLM.
* **4.2 Stasie (Santé Numérique) :** Intégration du temps d'écran et des métriques de sommeil pour identifier les ruptures d'intégrité ou la consommation passive.

---

## INSTRUCTIONS POUR L'AGENT (PROMPT INITIAL)

"Bonjour, nous allons construire l'agent **system_audit** en Python. Nous commençons par la **PHASE 0**. Aide-moi à créer un script `auth_manager.py` capable de gérer l'authentification OAuth2 de Strava. Le script doit :

1. Charger les credentials depuis un fichier `.env`.
2. Gérer le premier échange de code via un serveur local temporaire ou une saisie manuelle d'URL.
3. Sauvegarder les tokens (access et refresh) dans un fichier `tokens.json`.
4. Inclure une fonction `get_valid_token()` qui vérifie l'expiration et rafraîchit le token si nécessaire."

---

## RÈGLES DE DÉVELOPPEMENT

* **Atomicité :** Chaque phase doit être testable indépendamment (un script = une fonction précise).
* **Sécurité :** Aucune clé API ou secret ne doit être écrit en dur dans le code ; utilisation stricte du fichier `.env`.
* **Robustesse :** Gestion des erreurs de connexion (API timeouts, limites de quota Strava) avec des blocs d'exception appropriés.