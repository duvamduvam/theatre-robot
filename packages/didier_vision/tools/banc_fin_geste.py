"""Fin d'un geste rendue par le VRAI MoveTask (T135) : jamais écrite à la main dans un banc (spec T135 §1.5).
Partagé par banc_s4_0 et banc_t135 ; aucun réseau."""


def fin_de_geste(requete, demande, etat, raison=None, parcouru=None, reste=None):
    """-> la Suite (fait = phrase du contrat du corps, consigne, echec) que MoveTask range quand le geste
    `demande` finit (`etat` : "arrive" ou "abandonne"). `gesture_emitted` ouvre la tâche comme un tour humain."""
    from didier_vision.ai.move_task import MoveTask
    from theatre_contrats import corps_etat as ce
    mt = MoveTask()
    mt.gesture_emitted(requete, False, 0.0, gesture=demande)
    rendu = mt.on_fin_geste(ce.Geste(demande, etat, raison, parcouru, reste), 10.0)
    suite = mt.pop_suite()
    assert rendu is not None and suite == rendu, "MoveTask n'a rien rendu"
    return suite
