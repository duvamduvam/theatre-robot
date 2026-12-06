"""Lot S2b (`docs/spec-S2-le-corps-raconte.md` §3) — « demander d'abord, parler ensuite ».

POURQUOI. Séance du 26/11 : David fait STOP console, dit « allez, go », et Didier répond
« Ça y est, je fonce vers la grue ! » — alors que le sélecteur venait de REFUSER ce go. La
cause n'était pas le LLM mais l'ORDRE des opérations : le LLM écrivait sa réplique, la
demande de mouvement partait APRÈS (clé du JSON de fin). La bouche ne pouvait pas savoir.

CE QUE FAIT CE MODULE. Il lit la PREMIÈRE ligne de l'appel 1. Si c'est `GESTE {json}`, le
tour est un tour de geste : rien n'est dit, la demande part au corps, et la réplique est
produite par un second appel qui connaît la réponse. Sinon, c'est une réplique ordinaire,
jouée telle quelle (un seul appel : latence inchangée, cf. §3 « Latence »).

Module PUR (aucun ROS, aucun réseau) : tout est testable sans sim.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

# Marqueur de la première ligne (cf. personas.GESTE_DABORD_TEMPLATE). Tolérant à la casse et
# aux espaces : le LLM écrit parfois « Geste {…} » ou « GESTE: {…} ». Jamais tolérant sur la
# POSITION (première ligne) — une ligne « GESTE » au milieu d'une réplique est du texte.
_MARQUEUR = re.compile(r"^\s*geste\s*:?\s*(\{.*)$", re.IGNORECASE | re.DOTALL)

# Ligne DU PROTOCOLE, lisible ou non : le mot seul, suivi au plus d'un « : » ou d'un « . »,
# puis d'une accolade ou de la fin de la ligne. « GESTE », « Geste: {casse », « GESTE {…} » en
# sont ; « Geste de la main, tu connais ? » n'en est pas (c'est une réplique). Fumée du
# 28/11 : « GESTE » a été PRONONCÉ deux fois — aucune ligne de cette forme ne doit plus
# atteindre la parole, ni à l'appel 1, ni à l'appel 2 (cf. filtre_lignes_geste).
_LIGNE_PROTOCOLE = re.compile(r"^\s*geste\s*[:.]?\s*(\{|$)", re.IGNORECASE)
# En plein flux, « GESTE » sans rien derrière n'est pas encore tranché (« Geste de la main »
# peut suivre) : il faut l'accolade ou le saut de ligne. La fin du flux tranche avec la
# forme ci-dessus.
_LIGNE_PROTOCOLE_TRANCHEE = re.compile(r"^\s*geste\s*[:.]?\s*(\{|\n)", re.IGNORECASE)
# Début de ligne qui PEUT encore devenir une ligne du protocole (on attend la suite).
_LIGNE_PROTOCOLE_EN_COURS = re.compile(r"^\s*geste\s*[:.]?\s*$", re.IGNORECASE)

# Clés de mouvement acceptées sur cette ligne (mêmes clés que le JSON de fin, cf.
# conversation.MOVE_KEYS + "tourner_vers" du lot S2c). Une ligne GESTE qui n'en porte
# AUCUNE est ignorée (repli sûr : on la traite comme une réplique).
CLES_GESTE = ("marche", "aller_voir", "faire_le_tour", "tourner", "avancer", "tourner_vers")

# Longueur maximale de la ligne lue (un LLM qui part en boucle ne doit pas nous faire
# charger 100 ko de JSON).
LIGNE_MAX_CHARS = 2000


def coupe_premiere_ligne(texte: str):
    """-> (première ligne, reste). Sans saut de ligne : (texte, "")."""
    if not isinstance(texte, str):
        return "", ""
    i = texte.find("\n")
    if i < 0:
        return texte, ""
    return texte[:i], texte[i + 1:]


def est_ligne_geste(texte) -> bool:
    """True si `texte` (une ligne, ou une phrase du parseur) est une ligne du protocole GESTE,
    lisible ou non. C'est la barrière de la parole : une telle ligne n'est JAMAIS dite."""
    return isinstance(texte, str) and _LIGNE_PROTOCOLE.match(texte) is not None


def lire_ligne_geste(premiere_ligne) -> Optional[dict]:
    """Première ligne de l'appel 1 -> dict des clés de geste, ou None si ce n'en est pas une.

    None (= réplique ordinaire) dans TOUS les cas douteux : pas le marqueur, JSON illisible,
    JSON qui n'est pas un objet, aucune clé de geste connue. Le repli sûr est « c'est une
    réplique » : au pire Didier parle comme avant (comportement du 26/11), jamais un geste
    inventé à partir d'une ligne mal lue.
    """
    if not isinstance(premiere_ligne, str) or len(premiere_ligne) > LIGNE_MAX_CHARS:
        return None
    m = _MARQUEUR.match(premiere_ligne)
    if m is None:
        return None
    brut = m.group(1).strip()
    try:
        params = json.loads(brut)
    except (ValueError, TypeError):
        # Le LLM a écrit « GESTE {aller_voir: banc} » ou a coupé son JSON.
        logger.warning("Ligne GESTE illisible, traitée comme une réplique : %r", brut[:200])
        return None
    if not isinstance(params, dict):
        logger.warning("Ligne GESTE qui n'est pas un objet JSON, ignorée : %r", brut[:200])
        return None
    if not any(cle in params for cle in CLES_GESTE):
        logger.warning("Ligne GESTE sans clé de mouvement connue, ignorée : %r", brut[:200])
        return None
    return params


# --------------------------------------------------------------------------------------
# Appel 2 (§3) : la réponse du corps, en clair, avant que la bouche parle.
# --------------------------------------------------------------------------------------

# Délai de garde (§3) : au-delà, la bouche parle quand même, en sachant qu'elle n'a pas de
# réponse — JAMAIS en prétendant que le geste est parti. Le sélecteur répond en ~20 ms.
ATTENTE_CORPS_S = 0.5

# Une phrase gravée par raison de refus (vocabulaire de theatre_contrats.corps_etat :
# RAISONS_GESTE, enrichi des refus propres à la bouche). Elles sont données AU LLM, pas
# dites telles quelles : il les rejoue en personnage.
REFUS_PHRASES = {
    "arrete": "tu es arrêté par David, et seul son GO à la console te relance",
    "arret_de_david": "tu es arrêté par David, et seul son GO à la console te relance",
    "corps_sur": "ta sécurité te retient : tu ne peux pas avancer là",
    # T90-a (06/12) : refus d'emblée en zone ARRET (theatre_contrats.chat_move), textes de l'étude T90 §7.
    "corps_sur_zone": "quelque chose est trop près devant toi : tu ne peux pas avancer, mais tu peux te tourner",
    "corps_sur_attente": "quelque chose est trop près de toi : tu attends que ça s'écarte",
    "corps_sur_coince": ("tu es coincé : tu ne peux ni avancer, ni tourner, ni reculer ; demande à David "
                         "de te dégager"),
    "hors_seance": "la séance n'est pas lancée : tu ne pars pas de toi-même",
    "sans_superviseur": "personne ne te surveille : tu ne peux pas bouger",
    "pas_ici": "cet objet n'est pas ici",
    "hors_atteinte": "cet objet est trop loin pour un seul geste",
    "unknown": "tu ne connais pas cet objet ici",
    "no_position": "tu ne sais pas où il est",
    "no_tour": "il n'y a pas la place d'en faire le tour",
    "no_pose": "tu ne sais pas où tu es",
    "invalid": "la demande est incompréhensible",
    "sans_reponse": "ton corps n'a pas répondu : tu ne sais pas s'il a bougé",
    "corps_indisponible": "ton corps redémarre : il ne peut pas bouger pour l'instant",
}

# « Se tourner vers » un objet auquel Didier fait DÉJÀ face (lot S2c) : ce n'est pas un refus,
# c'est un succès SANS mouvement. Le dire comme un refus ferait mentir la bouche dans l'autre
# sens (« je n'ai pas pu me tourner ») alors qu'elle regarde bien l'objet.
DEJA_FACE = "deja_face"
DEJA_FACE_PHRASE = "tu lui fais déjà face : rien n'a bougé, et c'est normal"
REFUS_INCONNU = "ton corps a refusé, pour une raison que tu ne connais pas"

ACCEPTE_PHRASE = "il accepte, tu t'y mets"

# Raison posée quand le corps n'a pas répondu dans ATTENTE_CORPS_S (§3).
SANS_REPONSE = "sans_reponse"


def phrase_reponse_corps(reponse) -> str:
    """Réponse du corps (contrat `rehearsal/chat_move_reply`) -> phrase en clair pour l'appel 2.

    `None` (aucune réponse dans le délai) -> la phrase « sans_reponse ». Le repli n'est JAMAIS
    « accepté » : sans nouvelle du corps, la bouche doit douter, pas affirmer.
    """
    if not isinstance(reponse, dict):
        return REFUS_PHRASES[SANS_REPONSE]
    effet = reponse.get("effect")
    if effet == "accepted":
        return ACCEPTE_PHRASE
    if effet == DEJA_FACE:
        return DEJA_FACE_PHRASE
    raison = reponse.get("reason")
    if isinstance(raison, str) and raison in REFUS_PHRASES:
        return REFUS_PHRASES[raison]
    # Refus du tableau des objets (conversation._local_refusal, source « chat ») : la cause
    # est dans `effect` (« unknown », « no_tour »…), `reason` est vide — mêmes clés que la table.
    if isinstance(effet, str) and effet in REFUS_PHRASES:
        return REFUS_PHRASES[effet]
    return REFUS_INCONNU


def consigne_appel_2(reponse, phrase_corps: Optional[str] = None) -> str:
    """Message système court de l'appel 2 (§3) : la réponse du corps en clair, puis l'état du
    corps à jour (`corps/etat.phrase`), puis la consigne de cohérence."""
    from .personas import CORPS_CONSIGNE, CORPS_REPONSE_PREFIX

    texte = CORPS_REPONSE_PREFIX + phrase_reponse_corps(reponse) + "."
    if isinstance(phrase_corps, str) and phrase_corps.strip():
        texte += " " + phrase_corps.strip()
    return texte + CORPS_CONSIGNE


# --------------------------------------------------------------------------------------
# Appel 2 sans rien de dicible (fumée de main du 29/11 03:51, scène D) : « Il y a une lettre
# sur le banc, tu pourrais regarder ? » -> la pause part, le jeu l'accepte, le corps regarde le
# banc… et Didier ne dit RIEN. L'appel 2 n'a rendu que des lignes GESTE (retirées par
# filtre_lignes_geste), ou rien du tout. Le tour se taisait sans que le journal le dise.
# --------------------------------------------------------------------------------------

# Réplique de repli d'une pause « regarde » ACCEPTÉE. Vraie par construction (le corps s'arrête
# et regarde : c'est ce que le jeu vient d'accepter), une intention et jamais un résultat (ni
# « je l'ai vue », ni « j'y suis allé » : cf. raccord.pretention et l'épreuve D6).
REPLI_PAUSE = "Je regarde…"


def repli_apres_geste(reponse) -> Optional[str]:
    """Réponse du corps à la demande de ce tour -> réplique de repli si l'appel 2 n'a rien rendu
    de dicible, ou None (Didier se tait, le journal le dit).

    Seule une pause ACCEPTÉE en a une. Tout le reste se tait : un refus ou un corps muet
    demandent la vraie raison, qu'une phrase toute faite ne connaît pas (dire « je regarde »
    sur un refus serait le mensonge du 26/11 à l'envers) ; les autres gestes acceptés gardent
    le silence d'avant (test_fumee_28_11_lappel_2_qui_recommence_par_geste_nest_pas_dit)."""
    if not isinstance(reponse, dict) or reponse.get("effect") != "accepted":
        return None
    demande = reponse.get("demande")
    if isinstance(demande, dict) and demande.get("cmd") == "pause":
        return REPLI_PAUSE
    return None


def sans_lignes_geste(texte) -> str:
    """Texte complet d'une réponse -> le même, privé de ses lignes du protocole GESTE (même règle
    que filtre_lignes_geste). C'est ce qui peut entrer dans l'historique comme réplique de
    Didier : une ligne GESTE n'en est jamais une (fumée de main du 29/11 03:51)."""
    if not isinstance(texte, str) or not texte:
        return ""
    return "".join(filtre_lignes_geste(iter([texte])))


def note_geste(params) -> str:
    """Note FACTUELLE rangée dans l'historique quand un tour de geste n'a rien dit : sans elle, la
    demande de David resterait sans réponse et le LLM la traiterait de nouveau au tour suivant
    (geste redemandé). Jamais une ligne GESTE, jamais de JSON (le LLM l'imiterait)."""
    morceaux = []
    if isinstance(params, dict):
        for cle, valeur in params.items():
            if cle in CLES_GESTE or cle == "objet":
                morceaux.append("{} {}".format(cle.replace("_", " "), str(valeur).replace("_", " ")))
    return "(tu as demandé : {})".format(", ".join(morceaux) or "un geste")


def appel_2_sans_panne(deltas):
    """Flux de l'appel 2 -> le même flux ; une panne du LLM (réseau, réponse vide :
    llm_stream.EmptyReplyError) le TERMINE au lieu d'abandonner le tour. Le geste est déjà
    parti : le tour doit aller au bout pour que le repli (repli_apres_geste) puisse être dit.
    Fermer ce générateur ferme le flux amont."""
    try:
        for delta in deltas:
            yield delta
    except Exception:
        logger.exception("Appel 2 en panne : le flux s'arrête là, le tour continue.")
    finally:
        close = getattr(deltas, "close", None)
        if close is not None:
            close()


# --------------------------------------------------------------------------------------
# Lecture du flux de l'appel 1 sans coûter de latence au tour SANS geste (§3 « Latence »).
# --------------------------------------------------------------------------------------

MARQUEUR_MOT = "geste"


def separe_geste_du_flux(deltas):
    """Lit le flux de l'appel 1 et décide, le PLUS TÔT possible, si le tour est un tour de
    geste. -> `(params, deltas_replique)` :

    - `params` None : tour ordinaire. `deltas_replique` rejoue le flux à l'identique (ce qui
      a été lu est restitué en tête) — la réplique part aussitôt, latence inchangée.
    - `params` dict : tour de geste. Le flux est consommé jusqu'à la fin de la ligne, puis
      ABANDONNÉ (rien n'est dit) ; `deltas_replique` est None.

    Coût pour un tour ordinaire : on ne tamponne que les ~5 premiers caractères, le temps de
    savoir que le flux ne commence pas par « GESTE ». Un flux qui commence par le marqueur est
    tamponné jusqu'au premier saut de ligne (il n'y a rien à dire avant, par construction).
    """
    tampon = ""
    epuise = True
    for delta in deltas:
        if not isinstance(delta, str):
            continue
        tampon += delta
        tete = tampon.lstrip()
        if len(tete) < len(MARQUEUR_MOT):
            continue                                   # pas encore de quoi trancher
        if not tete[:len(MARQUEUR_MOT)].lower() == MARQUEUR_MOT:
            epuise = False
            break                                      # réplique ordinaire : on arrête de lire
        if "\n" in tampon:
            epuise = False
            break                                      # ligne GESTE complète
    else:
        epuise = True

    tete = tampon.lstrip()
    if tete[:len(MARQUEUR_MOT)].lower() == MARQUEUR_MOT:
        premiere, _reste = coupe_premiere_ligne(tampon)
        params = lire_ligne_geste(premiere)
        if params is not None:
            return params, None
        if est_ligne_geste(premiere):
            # Ligne du protocole ILLISIBLE (« GESTE » seul, JSON cassé, JSON sur la ligne
            # suivante, aucune clé de geste) : rien n'est dit et rien ne part. La rejouer comme
            # réplique faisait PRONONCER « GESTE » (fumée du 28/11), et lire le reste du flux
            # laisserait un JSON de fin envoyer le geste par l'ancien chemin. Pas de geste
            # inventé, pas de phrase inventée : le tour se tait (le flux est abandonné).
            logger.warning("Ligne GESTE illisible : rien n'est dit, aucun geste ne part : %r",
                           premiere[:200])
            return None, iter(())
        # « Geste de la main, tu connais ? » : une vraie réplique, rejouée TELLE QUELLE (la
        # recomposer perdrait le saut de ligne quand le reste est vide).

    def _rejoue():
        if tampon:
            yield tampon
        if not epuise:
            for suite in deltas:
                if isinstance(suite, str):
                    yield suite

    return None, _rejoue()


def filtre_lignes_geste(deltas, sur_geste=None):
    """Flux de deltas -> le même flux, privé de toute ligne du protocole GESTE (cf.
    est_ligne_geste), où qu'elle soit. Posé sur le flux DIT de l'appel 1 (tour ordinaire) et
    sur celui de l'appel 2.

    POURQUOI. Fumée du 28/11 (main 74735a24) : « Va voir la table basse. » -> la demande part
    bien (ligne GESTE de l'appel 1 lue), le corps accepte, puis Didier dit « GESTE ». L'appel 2
    porte le même prompt système (gabarit GESTE compris) et la même demande de David : le LLM
    recommence par `GESTE {…}`, et rien ne filtrait ce flux-là. Le parseur coupait au « { »
    (JSON de fin) et prononçait « GESTE ».

    Coût en latence : seul un DÉBUT de ligne qui peut encore devenir « geste » est retenu (au
    plus « geste : » et des espaces) ; tout autre texte part aussitôt, delta par delta.
    Fermer ce générateur ferme le flux amont (arrêt vocal : connexion HTTP libérée).

    `sur_geste(params)` (facultatif) : appelé pour chaque ligne retirée LISIBLE (cf.
    lire_ligne_geste), à la fin de cette ligne. Séance du 29/11 (main 201525cf) : « fais le
    tour de l'éléphant », « je repars tout de suite » -> l'appel 1 parle D'ABORD et écrit sa
    ligne GESTE EN FIN de réplique ; elle était retirée de la parole et perdue, Didier
    promettait et ne bougeait pas. L'appelant la récupère ainsi (geste tardif)."""
    tete = ""            # début de la ligne courante, retenu le temps de trancher
    etat = "debut"       # "debut" (on tranche), "dit" (ligne à dire), "jette" (ligne GESTE)
    jetee = ""           # texte de la ligne GESTE en cours de retrait (pour sur_geste)

    def _rend(ligne):
        if sur_geste is None:
            return
        params = lire_ligne_geste(ligne.strip())
        if params is not None:
            sur_geste(params)
    try:
        for delta in deltas:
            if not isinstance(delta, str):
                continue
            i = 0
            while i < len(delta):
                j = delta.find("\n", i)
                morceau = delta[i:] if j < 0 else delta[i:j + 1]
                i += len(morceau)
                fin_de_ligne = morceau.endswith("\n")
                if etat == "dit":
                    yield morceau
                elif etat == "jette":
                    jetee += morceau
                elif etat == "debut":
                    tete += morceau
                    if _LIGNE_PROTOCOLE_TRANCHEE.match(tete):
                        logger.warning("Ligne GESTE retirée de la parole : %r", tete[:200])
                        jetee, tete, etat = tete, "", "jette"
                    elif (not fin_de_ligne and (_LIGNE_PROTOCOLE_EN_COURS.match(tete)
                                                or MARQUEUR_MOT.startswith(tete.lstrip().lower()))):
                        continue                   # « Ges », « GESTE : » : pas encore tranché
                    else:
                        yield tete
                        tete, etat = "", "dit"
                if fin_de_ligne:
                    if etat == "jette":
                        _rend(jetee)
                        jetee = ""
                    etat = "debut"
        if etat == "jette" and jetee:
            _rend(jetee)                           # ligne GESTE en toute fin de flux
        if tete and not est_ligne_geste(tete):
            yield tete                             # « Ges » en fin de flux : c'est du texte
        elif tete:
            logger.warning("Ligne GESTE retirée de la parole : %r", tete[:200])
            _rend(tete)
    finally:
        close = getattr(deltas, "close", None)
        if close is not None:
            close()


# --------------------------------------------------------------------------------------
# Lecture de `corps/etat` (§4) — PURE, donc testable sans rclpy (fumée du 27/11).
# --------------------------------------------------------------------------------------

def lire_corps_etat(brut) -> Tuple[str, bool]:
    """JSON brut de `corps/etat` -> `(phrase à donner à la bouche, lisible)`.

    POURQUOI ICI. Le 27/11, `chat_node._on_corps_etat` appelait `corps_etat.lire(payload)`
    avec un seul argument au lieu de trois : le nœud `chat` MOURAIT à la première
    publication, et aucun test ne l'a vu — ils lisaient la source au lieu de l'exécuter
    (rclpy est absent hors conteneur). La logique vit donc ici, dans un module pur, et
    `_on_corps_etat` n'est plus qu'un branchement de trois lignes.

    `corps_etat.decoder` ne lève JAMAIS : un état illisible rend INCONNU, dont la phrase dit
    l'ignorance. La bouche parle alors sans savoir, jamais avec un état faux.
    """
    from theatre_contrats import corps_etat

    etat = corps_etat.decoder(brut)
    return etat.phrase, etat is not corps_etat.INCONNU
