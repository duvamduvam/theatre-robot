"""TRAJET PROPOSÉ par le scénariste (lot L4c, 30/12) — quand le sélecteur accepte « aller_voir », et rien d'autre.

Spec : docs/spec-I3-scenariste.md, R3 quinquies. La proposition nomme un objet du tableau, ou « personne » ; le régisseur
calcule le trajet et garde toutes ses bornes. L'exécution est celle qui existait (Selecteur._executer, actions
« aller_voir » et « approcher », origine « didier ») : ici, seulement les portes, dans l'ordre de la spec.

- SA ROUTE, OU SA REPRISE : il roule sur sa route, ou il s'est arrêté de lui-même et repartirait seul (reprise `sienne`).
  Arrêté sans elle (stop de David, STOP IMPRO, geste de David fini), il attend un go : aucun départ d'ici. Dit loin de sa
  route alors qu'il y roule, non plus : aucune reprise ne suivrait l'arrivée, il resterait planté.
- SA ROUTE ENTRE DEUX TRAJETS : arrivé, ou renoncé, il la reprend avant d'en inventer un autre ; puis 120 s entre deux
  arrêts, dès que la route est « on », sous un arrêt compris.
- PENDANT : tout ce qui arrête un déplacement l'arrête ; STOP IMPRO et un « ignore » de sa cible aussi
  (Selecteur._arreter_son_trajet). La parole entendue, non : il écoute en marche.
- LA RÉPONSE au scénariste est corps/etat.geste, dont la demande porte `n` ; un refus d'ici n'est qu'au journal.
"""
from dataclasses import replace
from typing import Optional, Tuple

from theatre_contrats import impro
from theatre_contrats import objets as tableau_objets

from didier_jeu import bug, retenue
from didier_jeu.scores import Candidat

MARQUEUR = "TRAJET INVENTÉ"                   # page (jeu/intention) et journal
PROPOSE = "n"                                 # clé de Candidat.detail : le numéro de la proposition ; absente ailleurs


def juger(sel, p: impro.Proposition, now: float) -> Tuple[Optional[Candidat], str, str]:
    """(ce qu'il va faire, "", "") ou (None, code, texte) du premier refus."""
    if not sel.impro.allumee:
        return None, impro.REFUS_IMPRO_COUPEE, "impro coupée"
    if p.cible is None:
        return None, impro.REFUS_INCONNU, "sans cible"
    faits, rep = sel._faits_bug(), sel.reprise
    if rep is None:
        sur_sa_route = faits.en_route and not sel.loin_de_sa_route and not sel._attend_un_go(now)
    else:
        sur_sa_route = rep["sienne"] and (faits.en_route or faits.a_l_arret)
    interdits = sel.bugs.interdits(now, replace(faits, retenu=False))      # son propre arrêt : jugé par sa reprise
    fatigue = sel._refus_deplacement(now)
    refus = next(((code, texte) for vrai, code, texte in (
        *((True, code, texte) for code, texte in interdits),
        (sel._ordre_de_david(), impro.REFUS_ORDRE_DAVID, "un ordre de David passe d'abord"),
        (sel.bugs.chat_state in bug.CHAT_OCCUPE, impro.REFUS_PAROLE, "il parle ou réfléchit"),
        (not sur_sa_route or sel.bugs.en_halte or sel._go_recent(now), impro.REFUS_EN_ROUTE,
         "ni sur sa route ni arrêté de lui-même, ou il manœuvre"),
        (sel.en_cours is not None or bool(sel.animation_state) or sel._attente_regard.tient(now), impro.REFUS_OCCUPE,
         "il fait déjà autre chose"),
        (rep is not None and rep["trajet"], impro.REFUS_TROP_TOT, "il reprend d'abord sa route"),
        (fatigue is not None, impro.REFUS_TROP_TOT, fatigue or ""),
        (sel.route_state == "on" and sel._arret_recent(now), impro.REFUS_TROP_TOT, "trop tôt après son dernier arrêt"),
    ) if vrai), None)
    if refus is not None:
        return (None, *refus)
    candidat, demande = _vers(sel, p, now)
    if candidat is None or candidat.cible in sel.ignores:
        return None, impro.REFUS_CIBLE, "pas là, hors d'atteinte, déjà tout près, ou David a dit de l'ignorer"
    code = sel.retenue.refus(sel.corps_sur, demande, now, sel.tableau(now))
    if code is not None:
        return None, impro.REFUS_CORPS, retenue.pourquoi(sel.corps_sur, code)
    return candidat, "", ""


def _vers(sel, p: impro.Proposition, now: float) -> Tuple[Optional[Candidat], dict]:
    """La cible trouvée, et la demande que le corps sûr doit pouvoir laisser faire (vers quelqu'un : l'avance). Un passant du tableau
    n'est jamais une cible de Didier, seulement de David (T282)."""
    if p.cible == impro.CIBLE_PERSONNE:
        piste = sel.pistes.courante(now)
        if piste is None or not sel._assez_loin(piste):
            return None, {}
        return Candidat("approcher", piste.id, detail={"azimut": piste.azimut, PROPOSE: p.n}), sel.deplacements["approcher"]
    o = sel.tableau(now).resoudre(p.cible).objet        # l'objet que _executer retrouvera par ce nom
    if o is None or o.passant or o.nom != p.cible or not o.atteignable or tableau_objets.deja_la(o) is not None:
        return None, {}
    return Candidat("aller_voir", o.nom, detail={PROPOSE: p.n}), {"cmd": "aller_voir", "id": o.id}
