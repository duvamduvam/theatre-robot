"""La grande paire STOP / GO de la page scène, allumée selon l'état (lot L4c, retour du 29/11).

AFFICHAGE SEUL : ce module dit laquelle des deux touches est allumée ; il n'envoie rien, et le
chemin du STOP (scene_stop -> _envoyer_stop du pont) ne change pas. Jugé ici, dans le pont (module
pur, comme panneau_appareils), pour que la page n'ait qu'à peindre et qu'une épreuve lise la même
chose qu'elle dans le message `state`.

Même lecture que le pied de l'écran de la télécommande (telecommande_core.logique._pied), sur les
mêmes topics latchés : `corps/etat` (périmé à corps_etat.PEREMPTION_S) et `rehearsal/state`.
- rien d'allumé : pas de `corps/etat` frais (« pas de retour du robot »), ou séance pas en cours
  (« séance pas lancée · GO la lance » : le GO de la page la lance, décision 7, 09/12) ;
- STOP allumé : Didier est retenu par David (STOP console, mot d'arrêt, route off) jusqu'au GO ;
- rien d'allumé non plus, « retenu (corps sûr) » : le corps sûr retient Didier (T59, verrou ou zone) ;
- rien d'allumé, « arrêté par Didier (lubie) · repart seul dans 4 s » : Didier s'est arrêté de
  lui-même (09/12 : c'était « en route ») ; « arrêté · GO le relance » : arrêté sans autre cause ;
- GO allumé : séance en cours et Didier roule (« en route ») ou fait un geste (« en plein geste »).
Ne lève jamais : un topic illisible vaut absent.
"""
import json

from theatre_contrats import corps_etat, impro, seance, topics as contrats_topics


def _impro(topics: dict) -> str:
    """Impro éteinte : David a joué huit minutes sans un geste inventé, sans le savoir (T288, séance du 30/12)."""
    lu = (topics.get(contrats_topics.JEU_IMPRO_STATE) or {}).get("msg")
    return " · IMPRO éteinte, il n'invente rien" if isinstance(lu, dict) and lu.get("impro") == impro.OFF else ""


def etat(topics: dict) -> dict:
    """`topics` : snapshot_topics du pont ({topic: {"msg", "age_s"}}) -> {"allume", "texte"},
    `allume` valant "stop", "go" ou None."""
    corps = topics.get(contrats_topics.CORPS_ETAT)
    lu = corps_etat.INCONNU
    if isinstance(corps, dict) and isinstance(corps.get("age_s"), (int, float)):
        lu = corps_etat.lire(json.dumps(corps.get("msg")), 0.0, float(corps["age_s"]))
    if not corps_etat.exploitable(lu):      # périmé, illisible, ou l'écrivain ne sait pas lui-même
        return {"allume": None, "texte": "pas de retour du robot"}
    brut = (topics.get(contrats_topics.REHEARSAL_STATE) or {}).get("msg")
    valeur = brut.get("seance") if isinstance(brut, dict) else None
    if valeur != seance.EN_COURS and not lu.suit:   # « Suis-moi » roule aussi hors séance (T232)
        return {"allume": None, "texte": "séance terminée · GO la relance" if valeur == seance.TERMINEE
                else "séance pas lancée · GO la lance"}
    if lu.cause in corps_etat.CAUSES_VERROU:   # la table de la télécommande aussi (L5-2a, D37)
        return {"allume": "stop", "texte": "arrêté (" + corps_etat.CAUSES_VERROU[lu.cause] + ") jusqu'au GO"}
    if lu.cause in corps_etat.CAUSES_CORPS_SUR:    # T59 : ni GO (pas en route) ni STOP (un GO ne le lève pas)
        return {"allume": None, "texte": "retenu (" + corps_etat.MOT_CORPS_SUR + ")"}
    if lu.marche == corps_etat.EN_ROUTE:
        return {"allume": "go", "texte": "en route" + _impro(topics)}
    if lu.marche == corps_etat.GESTE:
        return {"allume": "go", "texte": "en plein geste"}
    didier = corps_etat.arret_de_didier(lu)
    return {"allume": None, "texte": "arrêté " + didier if didier else "arrêté · GO le relance"}
