"""Textes communs du prompt de la bouche : le personnage et le rythme scénique.

Contenu purement textuel : aucun secret, aucun accès réseau, aucun import. La brique GPT
historique non streamée (interactions.py, tts.py, emotion_parser.py, AI_INSTRUCTIONS,
AI_MODERATION) est supprimée au lot S4-a : plus rien ne l'importait.
"""

from didier_vision.textes import texte

# Le PERSONNAGE commun (rôle, émotions dominantes, nom de l'interlocuteur), sans aucun contrat de
# sortie : c'est le socle du prompt de la bouche (personas.compose_system_prompt). Depuis le lot
# S4-a (08/12), la bouche rend son émotion par l'outil `dire` (didier_vision.ai.outils), plus par
# un JSON de fin de réplique.
_ROLE = "\n" + texte("caractere", "role") + "\n"
_EMOTIONS = texte("caractere", "emotions") + "\n"
AI_PERSONNAGE = _ROLE + _EMOTIONS + texte("caractere", "prenom-de-l-autre") + "\n"

# Règles du mode conversation temps réel streamé (llm_stream + conversation), validées sur le
# proto du 10/07 ; lot S4-a : sans la ligne « termine par le JSON d'émotion » (champ de `dire`).
# Longueur ramenée de « 1 à 3 phrases » à « 1 ou 2, 25 mots » le 2026-10-31 :
# en répétition, Haiku 5.5 rendait 4-5 phrases par réplique et David « ne pouvait
# pas en placer une » (micro coupé pendant que Didier parle).
AI_REALTIME_RULES = "\n" + texte("parler", "en-direct") + "\n"
