"""L'APPROCHE PAR ÉTAPES d'un objet lointain, vue du sélecteur (S4-d suite, 10/12 ; étude S4 §10) — pur.

Séance du 09/12 : « rapproche-toi » du banc à ~22 m était refusé (« pas_ici ») et la bouche disait
« trop loin ». Décision du soir : plus de refus a priori ; Didier y va par étapes bornées et
RÉÉVALUE à chaque étape. La borne de 10 m (objets.PORTEE_M) était une précaution de précision de
visée, pas de sécurité : les roues restent gardées par le corps sûr et par goto.py, inchangés.

Le sélecteur reste SEUL décideur du corps : chaque étape est un « aller voir » ordinaire au
régisseur, marqué `etape` (son rang) ; le régisseur l'arrête à au plus objets.ETAPE_MAX_M plus près
de l'objet et dit si c'est la dernière (`derniere`). Ce module dit seulement :
- la demande d'une étape (`etape`) : la demande de David telle quelle, plus son rang ;
- s'il faut S'ARRÊTER après une étape arrivée qui n'était pas la dernière (`raison_d_arret`),
  gardes dans cet ordre : verrou de David (« arrete »), superviseur absent, refus du corps sûr
  (codes de didier_jeu.retenue), objet plus ciblable (absent, ni atteignable ni par_etapes :
  « objet_perdu » — un objet vu en repère `robot` ne l'est jamais, l'écrivain le dit), nombre
  d'étapes atteint (« etapes_max »), durée atteinte (« etapes_duree »), rapproché de moins de
  objets.ETAPE_PROGRES_MIN_M (« sans_progres »). Les bornes vivent au contrat, jamais ici.
Ce qui coupe la suite AILLEURS (le sélecteur) : tout ce qui annule un geste (stop de David ou de
Didier, nouvel ordre, Route OFF qui fait échouer l'étape…) — et un stop de Didier ne la suspend
jamais (pas de reprise R4 d'une suite : elle ne repart jamais seule).
Relecture Fable T115 (10/12) : une étape abandonnée par la route ou refusée par le régisseur finit
la suite avec une raison PRÉFIXÉE (corps_etat.raison_etape) — la bouche ferme alors sa tâche au
lieu de réémettre l'« aller voir » (ordre neuf, compteurs remis à zéro) ; une étape arrivée sans
`derniere` dit finit en abandon (« derniere_inconnue »), jamais en « arrivé » ; et, décision de
prudence roues, AUCUNE reprise automatique vers la route après une suite (arrivée ou abandon,
ni après un arrêt de lui-même ensuite) tant que la route n'est pas revenue à « on » : David le
relance (selecteur.loin_de_sa_route). La borne de durée (ETAPES_DUREE_MAX_S) est lue au départ de
chaque étape : la suite dure au plus cette borne plus UNE étape, elle-même bornée par goto.py
(max(60 s, distance / 0,1 m/s) depuis T157 : 100 s pour une étape de 10 m) — couper une étape en
vol demanderait un « stop » de plus, non retenu.
"""
from typing import Optional

from theatre_contrats import objets
from theatre_contrats.chat_move import CHAT_MOVE_DEJA_LA, CHAT_MOVE_ETAPE

EPS = 1e-6


def etape(demande: dict, rang: int) -> dict:
    """La demande au régisseur de l'étape `rang` (1, 2…) : celle de David, plus son rang."""
    return dict(demande, **{CHAT_MOVE_ETAPE: rang})


def deja_la(demande, tableau) -> Optional[str]:
    """« Aller voir » d'un objet du tableau DÉJÀ À PORTÉE (lot S4-f, relecture adverse C2, décision du 14/12 :
    le sélecteur est le SEUL à en décider, sur le tableau, par la règle du contrat objets.deja_la) :
    "pivot" | "devant" ; None pour tout autre geste ou un objet absent du tableau."""
    if not isinstance(demande, dict) or demande.get("cmd") != "aller_voir":
        return None
    o = tableau.par_id(demande.get("id"))
    return None if o is None else objets.deja_la(o)


def marquer_deja_la(demande, tableau):
    """La demande au régisseur, marquée CHAT_MOVE_DEJA_LA si l'objet est déjà à portée (il en fait une
    arrivée à 0 m : arrêt de la route, pivot face au bord si "pivot") ; sinon telle quelle."""
    mode = deja_la(demande, tableau)
    return demande if mode is None else dict(demande, **{CHAT_MOVE_DEJA_LA: mode})


def raison_d_arret(*, verrou: bool, superviseur_absent: bool, code_corps_sur: Optional[str], objet,
                   rang: int, ecoule_s: float, distance_avant: float) -> Optional[str]:
    """None = l'étape suivante part ; sinon la raison de l'abandon (corps_etat.RAISONS_GESTE).
    `objet` : l'objet RELU dans le tableau (None : absent) ; `rang` : étapes déjà envoyées ;
    `ecoule_s` : depuis le début de la suite ; `distance_avant` : sa distance au départ de l'étape."""
    if verrou:
        return "arrete"
    if superviseur_absent:
        return "sans_superviseur"
    if code_corps_sur is not None:
        return code_corps_sur
    if objet is None or not (objet.atteignable or objet.par_etapes):
        return "objet_perdu"
    if rang >= objets.ETAPES_MAX:
        return "etapes_max"
    if ecoule_s >= objets.ETAPES_DUREE_MAX_S - EPS:
        return "etapes_duree"
    if objet.distance_m > distance_avant - objets.ETAPE_PROGRES_MIN_M + EPS:
        return "sans_progres"
    return None
