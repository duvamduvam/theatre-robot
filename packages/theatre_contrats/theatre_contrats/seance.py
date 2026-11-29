"""Les valeurs de la séance du régisseur, dans `rehearsal/state` (topics.REHEARSAL_STATE) — lot L4a.

`{"seance": "attente" | "en_cours" | "terminee", "arret_vocal": bool}`, écrit par didier_rehearsal
(rehearsal_state.py), lu par la page scène, le sélecteur de jeu et la télécommande. Les chaînes sont
gravées avec didier_rehearsal par un test du cœur. Python PUR, stdlib seulement.
"""
ATTENTE = "attente"
EN_COURS = "en_cours"
TERMINEE = "terminee"
SEANCES = (ATTENTE, EN_COURS, TERMINEE)
