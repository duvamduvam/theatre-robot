"""La grande paire STOP / GO de la page scène, allumée selon l'état (lot L4c, retour du 29/11).

AFFICHAGE SEUL : ce module dit laquelle des deux touches est allumée ; il n'envoie rien, et le
chemin du STOP (scene_stop -> _envoyer_stop du pont) ne change pas. Jugé ici, dans le pont (module
pur, comme panneau_appareils), pour que la page n'ait qu'à peindre et qu'une épreuve lise la même
chose qu'elle dans le message `state`.

Même lecture que le pied de l'écran de la télécommande (telecommande_core.logique._pied), sur les
mêmes topics latchés : `corps/etat` (périmé à corps_etat.PEREMPTION_S) et `rehearsal/state`.
- rien d'allumé : pas de `corps/etat` frais (« pas de retour du robot »), ou séance pas en cours ;
- STOP allumé : Didier est retenu par David (STOP console, mot d'arrêt, route off) jusqu'au GO ;
- GO allumé : séance en cours, sans verrou de David.
Ne lève jamais : un topic illisible vaut absent.

T56 (décision de David du 05/12) : `verrouille` dit à la page si `corps/etat` accuse le gros STOP
(corps_etat.CAUSES_ACCUSE_STOP) ; le cycle du bouton (clignote, gris) se tient dans la page
(scene_jeu.js), qui seule sait quand on a touché.
"""
import json

from theatre_contrats import corps_etat, seance, topics as contrats_topics


def _corps(topics: dict) -> corps_etat.EtatCorps:
    """`corps/etat` du snapshot, frais (corps_etat.PEREMPTION_S) ; sinon corps_etat.INCONNU."""
    corps = topics.get(contrats_topics.CORPS_ETAT)
    if isinstance(corps, dict) and isinstance(corps.get("age_s"), (int, float)):
        return corps_etat.lire(json.dumps(corps.get("msg")), 0.0, float(corps["age_s"]))
    return corps_etat.INCONNU


def verrouille(topics: dict):
    """T56 : True si le `corps/etat` frais dit Didier verrouillé (l'accusé d'un STOP), False s'il
    ne le dit pas, None sans `corps/etat` frais (la page repeint son STOP en rouge sans clore l'accusé)."""
    lu = _corps(topics)
    return None if lu is corps_etat.INCONNU else lu.cause in corps_etat.CAUSES_ACCUSE_STOP


def etat(topics: dict) -> dict:
    """`topics` : snapshot_topics du pont ({topic: {"msg", "age_s"}}) -> {"allume", "texte"},
    `allume` valant "stop", "go" ou None."""
    lu = _corps(topics)
    if lu is corps_etat.INCONNU:
        return {"allume": None, "texte": "pas de retour du robot"}
    brut = (topics.get(contrats_topics.REHEARSAL_STATE) or {}).get("msg")
    valeur = brut.get("seance") if isinstance(brut, dict) else None
    if valeur != seance.EN_COURS:
        return {"allume": None, "texte": "séance terminée" if valeur == seance.TERMINEE else "séance pas lancée"}
    if lu.cause in corps_etat.CAUSES_VERROU:   # la table de la télécommande aussi (L5-2a, D37)
        return {"allume": "stop", "texte": "arrêté (" + corps_etat.CAUSES_VERROU[lu.cause] + ") jusqu'au GO"}
    return {"allume": "go", "texte": "en route"}
