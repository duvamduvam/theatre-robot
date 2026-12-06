"""La grande paire STOP / GO de la page scène, allumée selon l'état (lot L4c, retour du 29/11).

AFFICHAGE SEUL : ce module dit laquelle des deux touches est allumée ; il n'envoie rien, et le
chemin du STOP (scene_stop -> _envoyer_stop du pont) ne change pas. Jugé ici, dans le pont (module
pur, comme panneau_appareils), pour que la page n'ait qu'à peindre et qu'une épreuve lise la même
chose qu'elle dans le message `state`.

Même lecture que le pied de l'écran de la télécommande (telecommande_core.logique._pied), sur les
mêmes topics latchés : `corps/etat` (périmé à corps_etat.PEREMPTION_S) et `rehearsal/state`.
- rien d'allumé : pas de `corps/etat` frais (« pas de retour du robot »), ou séance pas en cours ;
- STOP allumé : Didier est retenu par David (STOP console, mot d'arrêt, route off) jusqu'au GO ;
- rien d'allumé non plus, « retenu (corps sûr) » : le corps sûr retient Didier (T59, verrou ou zone) ;
- GO allumé : séance en cours, sans verrou de David ni du corps sûr.
Ne lève jamais : un topic illisible vaut absent.
"""
import json

from theatre_contrats import corps_etat, seance, topics as contrats_topics


def etat(topics: dict) -> dict:
    """`topics` : snapshot_topics du pont ({topic: {"msg", "age_s"}}) -> {"allume", "texte"},
    `allume` valant "stop", "go" ou None."""
    corps = topics.get(contrats_topics.CORPS_ETAT)
    lu = corps_etat.INCONNU
    if isinstance(corps, dict) and isinstance(corps.get("age_s"), (int, float)):
        lu = corps_etat.lire(json.dumps(corps.get("msg")), 0.0, float(corps["age_s"]))
    if lu is corps_etat.INCONNU:
        return {"allume": None, "texte": "pas de retour du robot"}
    brut = (topics.get(contrats_topics.REHEARSAL_STATE) or {}).get("msg")
    valeur = brut.get("seance") if isinstance(brut, dict) else None
    if valeur != seance.EN_COURS:
        return {"allume": None, "texte": "séance terminée" if valeur == seance.TERMINEE else "séance pas lancée"}
    if lu.cause in corps_etat.CAUSES_VERROU:   # la table de la télécommande aussi (L5-2a, D37)
        return {"allume": "stop", "texte": "arrêté (" + corps_etat.CAUSES_VERROU[lu.cause] + ") jusqu'au GO"}
    if lu.cause in corps_etat.CAUSES_CORPS_SUR:    # T59 : ni GO (pas en route) ni STOP (un GO ne le lève pas)
        return {"allume": None, "texte": "retenu (" + corps_etat.MOT_CORPS_SUR + ")"}
    return {"allume": "go", "texte": "en route"}
