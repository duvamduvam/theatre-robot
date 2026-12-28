"""État de séance exposé à la page scène (rehearsal/state) -- logique PURE.

Quatre faits seulement, tous déjà connus de David :
  - la séance : « attente » (pas encore démarrée), « en_cours », « terminee »
    (durée atteinte, stop ou abort) ;
  - l'arrêt vocal : Didier est retenu à l'arrêt par un « stop » dit à voix
    haute (route_speed 0 retenu), levé par un « go » (celui de Didier ne lève que le
    sien, lot S1) ou le fader ; la fin de séance le garde (M2).
    Sans ce badge, la page affichait « route en marche » devant un Didier figé ;
  - cet arrêt est celui de David (ou d'un auteur inconnu), pas de Didier : tant qu'il tient, le
    sélecteur ne laisse jouer aucun bug (T207) ;
  - le curseur : David a mis (ou laissé, vitesse du launch) le curseur de vitesse à 0. SON
    dernier geste, jamais une vitesse imposée par une panne. Latché pour le sélecteur qui
    redémarre (T194) : aucun bug joué tant que le curseur est à 0.

INTERDIT ICI : toute info de panne ou de lubie (type, id, vitesse imposée,
panne active). La page ne doit jamais trahir le tirage (étude répétition
simulée §13.1) ; ce module n'a volontairement AUCUN accès au scénario.
"""
import json

from theatre_contrats import seance as valeurs   # les valeurs de la séance : le contrat seul (L5-2a, D4)


def rehearsal_state(started: bool, ended: bool, voice_hold: bool, curseur_a_zero: bool,
                    arret_david: bool) -> str:
    """Payload JSON (chaîne) de rehearsal/state. `ended` prime sur `started`
    (une séance finie a été démarrée) ; l'ordre des clés est figé (comparaison
    de doublons par le node)."""
    if started and ended:
        seance = valeurs.TERMINEE
    elif started:
        seance = valeurs.EN_COURS
    else:
        seance = valeurs.ATTENTE
    return json.dumps({"seance": seance, "arret_vocal": bool(voice_hold),
                       "curseur_a_zero": bool(curseur_a_zero), "arret_david": bool(arret_david)})
