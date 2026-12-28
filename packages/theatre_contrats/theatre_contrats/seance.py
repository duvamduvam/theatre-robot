"""Les valeurs de la séance du régisseur, dans `rehearsal/state` (topics.REHEARSAL_STATE) — lot L4a.

`{"seance": "attente" | "en_cours" | "terminee", "arret_vocal": bool, "curseur_a_zero": bool, "arret_david": bool}`,
écrit par didier_rehearsal (rehearsal_state.py), lu par la page scène, le sélecteur de jeu et la télécommande.
`arret_vocal` : un arrêt vocal est posé, par qui que ce soit ; `arret_david` (T207) : il l'est par David, ou par un
auteur inconnu. Tant qu'il est vrai, aucun bug joué ; absent (vieux régisseur) = faux. Les chaînes sont
gravées avec didier_rehearsal par un test du cœur. Python PUR, stdlib seulement.
"""
ATTENTE = "attente"
EN_COURS = "en_cours"
TERMINEE = "terminee"
SEANCES = (ATTENTE, EN_COURS, TERMINEE)

# Les séances que GO lance (`rehearsal/cmd` "start" avant `jeu/console` go) : la séance qui attend et
# celle qui est terminée (Finir, STOP de la régie : sans bouton « Démarrer », GO est le seul moyen de
# la relancer ; le régisseur la rejoue, director_node._start). Décision 7 de l'étude UX télécommande,
# T114 : UNE règle pour la télécommande (logique._a_go) et la page scène (scene_jeu.js, envoyerJeu,
# qui la recopie ; test_contrat_noeud vérifie la copie).
LANCEES_PAR_GO = (ATTENTE, TERMINEE)
