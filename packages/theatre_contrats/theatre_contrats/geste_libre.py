"""Contrat du GESTE COMPOSÉ (lot L2a, 29/12) : le scénariste invente un geste, le corps le joue dans ses bornes.

Spec : docs/spec-I3-scenariste.md, « Révision du 28/12/2026 », R1 et R2 bis. « Libre dans ce qu'il fait, borné
dans ce qui peut blesser » : une valeur trop forte est ramenée à la borne et le geste joue ; il n'est refusé que
s'il est illisible.

- `composer` (le sélecteur, L2b) : le formulaire du LLM -> une séquence comme celles des fichiers, plus la liste
  de ce qui a été corrigé. Ne lève jamais sur un geste fautif.
- `verifier` (animations_node, qui ne croit pas l'émetteur) : liste FERMÉE de clés, durée, puis les vérifications
  de `bugs_joues`, appelées et jamais recopiées. `composer` y passe aussi son propre résultat.

Fil : topic `animation`, `{"geste_libre": <séquence>}` (CLE). Pas de fichier, donc pas de `keys`, et aucune
validation des roues au registre.

SENS DES SERVOS (consigne 0..99, écrite ici en fraction ; repos à 0,5), lus et non devinés :
- cou : consigne haute = tête à DROITE (axe -z du joint `neck`, dadou_robot.urdf.xacro ; `direction_sign` +1 de
  gaze_follower_node, validé à la caméra le 12/07) ;
- yeux : consigne haute = regard à GAUCHE, les deux (axe +z du joint `*_eye` ; `eye_direction_sign` -1) ;
- bras : consigne basse = vers l'AVANT (axe +y du joint `*_arm`, pale pendante à l'angle 0, 0..99 -> -90°..+90° par
  servos_logic.pos99_to_radians). En sim seulement : les bras du vrai robot ne sont pas étalonnés (T181).
- roues : [-v, +v] tourne à GAUCHE (bugs_joues.lacet_deg_s).

Une image par piste au plus tous les ROUES_PAS_MIN_MS, quelle que soit la piste : Track n'en émet qu'une par tick
de 50 ms. Des images serrées joueraient en retard, et un bras resterait levé plus longtemps qu'il n'est écrit.

Python PUR, stdlib + theatre_contrats.
"""
import math
from typing import Any, Dict, List, Optional, Tuple

from theatre_contrats import bugs_joues, donnees
from theatre_contrats.bugs_joues import ARRET, CENTRE, EPS, REPOS, ROUES_FIN_MS, ROUES_MAX, ROUES_PAS_MIN_MS

CLE = "geste_libre"
NOM = donnees.SEQUENCE_GESTE_LIBRE
TYPE = "geste-libre"
TEMPS_MAX = 8
DUREE_MAX_MS = 10_000
FIN_MS = DUREE_MAX_MS - ROUES_FIN_MS         # tout est fini ou au repos à cet instant, au plus tard
VUE_MS = 1500                                # le dernier temps se voit, avant le retour au repos
IMAGES_MAX = DUREE_MAX_MS // ROUES_PAS_MIN_MS + 1      # par piste, roues comprises : tout le geste au pas le plus serré
SON_REDIT_MS = 2100                          # le même son : ANTI_REBOND_S, et de quoi absorber les ticks de 50 ms
LUMIERE_PAS_MS = 300                         # entre deux changements d'une même piste de lumière
ROUES_REDIT_MS = 200                         # une image roues ne vaut que jusqu'au deadman (400 ms)
# Course des yeux et des bras, de chaque côté du repos : consignes 1 à 99. Jamais 0.0 : AnimationManager.fill_event
# ne transmet pas une valeur fausse.
COURSE = 0.49

SERVOS = {"tete": "neck", "bras_g": "left_arm", "bras_d": "right_arm", "yeux_g": "left_eye", "yeux_d": "right_eye"}
LUMIERES = {"visage": "faces", "lumieres": "robot_lights"}
TABLES = {"faces": "expressions", "robot_lights": "robot_lights"}      # piste -> clé des références
DESC_MIN_CHARS = 30                          # une description coupée à une ponctuation en garde au moins autant
CLES_TEMPS = ("a", *SERVOS, *LUMIERES, "son", "tourne")
CLES_SEQUENCE = ("name", "types", "duration", "desc", *bugs_joues.PISTES)


# ================================================================ composer
def composer(geste: object, references: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """(séquence, corrections) ; séquence None si le geste est illisible ou ne montre rien. `references` : celles de
    `donnees.charger_references`."""
    corrections: List[str] = []
    changements = _lire(geste, corrections)
    if not changements:
        return None, corrections + ["geste illisible : aucun temps à jouer"]

    def de(cle: str) -> List[Tuple[int, Any]]:
        return [(a, valeur) for a, c, valeur in changements if c == cle]

    roues, fin_roues = _pivots(de("tourne"), corrections)
    sons, fin_sons = _sons(de("son"), references, corrections)
    repos_ms = min(FIN_MS, max(changements[-1][0] + VUE_MS, fin_roues, fin_sons))
    pistes: Dict[str, List[List[Any]]] = {}
    for cle, piste in SERVOS.items():
        pistes[piste] = _espacer([[a, _consigne(piste, v)] for a, v in de(cle)], ROUES_PAS_MIN_MS, repos_ms, ARRET,
                                 cle, corrections)
    _rabaisser(pistes, repos_ms, corrections)
    for cle, piste in LUMIERES.items():
        images = [[a, nom] for a, nom in de(cle) if _nom_admis(piste, nom, references, cle, corrections)]
        pistes[piste] = _espacer(images, LUMIERE_PAS_MS, repos_ms, REPOS, cle, corrections)
    pistes["audios"], pistes["wheels"] = sons, roues

    if not (sons or roues or any(bugs_joues.bouge(v) for p in SERVOS.values() for _, v in pistes[p])
            or any(v != REPOS for p in LUMIERES.values() for _, v in pistes[p])):
        return None, corrections + ["geste vide : rien ne se voit ni ne s'entend"]
    duree = repos_ms + ROUES_FIN_MS
    sequence: Dict[str, Any] = {"name": NOM, "types": [TYPE], "duration": duree,
                                "desc": decrire(geste)}
    sequence.update({piste: [[t / duree, valeur] for t, valeur in images] for piste, images in pistes.items() if images})
    erreurs = verifier(sequence, references)
    if erreurs:                                  # un défaut de ce module : le geste ne part pas
        return None, corrections + ["geste hors contrat : {}".format(e) for e in erreurs]
    return sequence, corrections


def decrire(geste: object) -> str:
    """Ce que le public voit, sur une ligne, sans ponctuation finale (le texte est cité dans des phrases) ; trop long, il
    s'arrête à la dernière ponctuation, ou à un mot entier s'il ne resterait presque rien. "" si le LLM l'a oublié."""
    texte = geste.get("desc") if isinstance(geste, dict) else None
    texte = " ".join(texte.split()) if isinstance(texte, str) else ""
    if len(texte) > bugs_joues.DESC_MAX_CHARS:
        debut = texte[:bugs_joues.DESC_MAX_CHARS + 1]
        ponctuation = max(debut.rfind(signe) for signe in ",;:.")
        texte = debut[:ponctuation] if ponctuation >= DESC_MIN_CHARS else debut.rpartition(" ")[0] or debut[:-1]
    return texte.rstrip(" .,;:…")


def _lire(geste: object, corrections: List[str]) -> List[Tuple[int, str, Any]]:
    """[(instant_ms, clé, valeur)] dans l'ordre du temps ; ce qui est illisible tombe seul."""
    temps = geste.get("temps") if isinstance(geste, dict) else None
    if not isinstance(temps, list):
        return []
    if len(temps) > TEMPS_MAX:
        corrections.append("{} temps au plus : les suivants sont ignorés".format(TEMPS_MAX))
    changements = []
    for n, un_temps in enumerate(temps[:TEMPS_MAX]):
        a = un_temps.get("a") if isinstance(un_temps, dict) else None
        if not donnees.est_nombre_fini(a):
            corrections.append("temps {} : « a » illisible, temps ignoré".format(n + 1))
            continue
        a_ms = round(_borner(a, 0, DUREE_MAX_MS / 1000, "a", corrections) * 1000)
        for cle, valeur in un_temps.items():
            if cle == "a":
                continue
            if cle not in CLES_TEMPS:
                corrections.append("clé « {} » inconnue".format(str(cle)[:20]))
            elif not (isinstance(valeur, str) if cle in LUMIERES or cle == "son" else donnees.est_nombre_fini(valeur)):
                corrections.append("{} : valeur illisible, ignorée".format(cle))
            else:
                changements.append((a_ms, cle, _borner(valeur, -100, 100, cle, corrections) if cle in SERVOS else valeur))
    return sorted(changements, key=lambda c: c[0])


def _borner(valeur: float, mini: float, maxi: float, cle: str, corrections: List[str]) -> float:
    if not mini <= valeur <= maxi:
        corrections.append("{} ramené entre {:g} et {:g}".format(cle, mini, maxi))
    return max(mini, min(maxi, valeur))


def _consigne(piste: str, valeur: float) -> Any:
    """-100..100 vers la fraction du servo (sens : en-tête)."""
    if piste == "neck":
        course = bugs_joues.COU_MAX - CENTRE if valeur > 0 else CENTRE - bugs_joues.COU_MIN
        return round(CENTRE + course * valeur / 100, 3)
    if piste in bugs_joues.PISTES_BRAS and valeur == 0:
        return ARRET
    return round(CENTRE - COURSE * valeur / 100, 3)


def _espacer(images: List[List[Any]], pas_ms: int, repos_ms: int, repos: str, cle: str,
             corrections: List[str]) -> List[List[Any]]:
    """Les images à `pas_ms` au moins de la précédente et du repos, sinon elles tombent ; le repos à la fin."""
    gardees: List[List[Any]] = []
    for image in images:
        if image[0] > repos_ms - pas_ms or (gardees and image[0] - gardees[-1][0] < pas_ms):
            corrections.append("{} à {:g} s : trop près du changement voisin ou de la fin, ignoré".format(
                cle, image[0] / 1000))
        else:
            gardees.append(image)
    return gardees + [[repos_ms, repos]] if gardees else []


def _rabaisser(pistes: Dict[str, List[List[Any]]], repos_ms: int, corrections: List[str]) -> None:
    """Un bras levé seul trop longtemps redescend à BRAS_SEUL_MAX_MS ; relevé avant BRAS_REPOS_MIN_MS de repos, ce
    relevé tombe. Chaque tour raccourcit ou retire un lever, aucun n'en ajoute : la boucle finit."""
    while True:
        images = sorted((t, bras, bugs_joues.bras_leve(v)) for bras in bugs_joues.PISTES_BRAS for t, v in pistes[bras])
        trop = bugs_joues.bras_trop_tenus(images, repos_ms, bugs_joues.BRAS_REPOS_MIN_MS)
        if not trop:
            return
        bras, _, a, _ = trop[0]
        if not bugs_joues.bras_leve([v for t, v in pistes[bras] if t < a][-1]):
            pistes[bras] = [i for i in pistes[bras] if i[0] != a]
            corrections.append("{} relevé trop tôt à {:g} s : ignoré".format(bras, a / 1000))
            continue
        pistes[bras] = sorted([i for i in pistes[bras] if abs(i[0] - a) >= ROUES_PAS_MIN_MS] + [[a, ARRET]],
                              key=lambda i: i[0])
        corrections.append("{} levé seul : rabaissé à {:g} s".format(bras, a / 1000))


def _nom_admis(piste: str, nom: str, references: Dict[str, Any], cle: str, corrections: List[str]) -> bool:
    """Une expression ou une lumière existante, et qui ne deviendrait pas le repos de Didier s'il est coupé."""
    erreurs = donnees.verifier_piste(piste, [[0, nom]], DUREE_MAX_MS, references)
    if not erreurs:
        bugs_joues.verifier_repos([[0, nom]], references[TABLES[piste]], piste, erreurs)
    if erreurs:
        corrections.append("{} « {} » inconnu ou réservé, ignoré".format(cle, nom[:40]))
    return not erreurs


def _sons(demandes: List[Tuple[int, str]], references: Dict[str, Any],
          corrections: List[str]) -> Tuple[List[List[Any]], int]:
    """(piste audios en ms, fin du dernier son) : un son qui rendrait la piste fautive tombe."""
    gardes: List[List[Any]] = []
    fin = 0
    for a, nom in demandes:
        essai = [[t / DUREE_MAX_MS, n] for t, n in gardes + [[a, nom]]]
        erreurs = donnees.verifier_piste("audios", essai, DUREE_MAX_MS, references)
        intervalles = [] if erreurs else bugs_joues.verifier_sons(
            {"audios": essai}, DUREE_MAX_MS, references["audios_manifeste"], erreurs)
        fin_essai = math.ceil(max((b for _, b in intervalles), default=0.0) * 1000 - EPS)
        if (erreurs or nom == donnees.COMMANDE_AUDIO_STOP or fin_essai > FIN_MS
                or (gardes and a - gardes[-1][0] < (SON_REDIT_MS if nom == gardes[-1][1] else ROUES_PAS_MIN_MS))):
            corrections.append("son « {} » à {:g} s : inconnu, trop long ou trop près d'un autre, ignoré".format(
                nom[:40], a / 1000))
            continue
        gardes.append([a, nom])
        fin = fin_essai
    return gardes, fin


def _pivots(demandes: List[Tuple[int, float]], corrections: List[str]) -> Tuple[List[List[Any]], int]:
    """(piste wheels en ms, fin du dernier pivot). Chaque pivot attend la fin du précédent, et s'arrête à un tour de
    son départ, à un tour du cap de départ du geste, ou à FIN_MS."""
    images: List[List[Any]] = []
    deg_par_ms = bugs_joues.lacet_deg_s(-ROUES_MAX, ROUES_MAX) / 1000
    tour_ms = int(bugs_joues.ROTATION_MAX_DEG / deg_par_ms)
    # Cette première seconde sans roues est une GARDE DE SÉCURITÉ : elle couvre bug.vitesse_perimee_s (sélecteur). Une
    # vitesse qui n'est plus mesurée au départ est vue, et le geste coupé, avant que les roues tournent.
    libre, fin, cap_ms = bugs_joues.ROUES_DEBUT_MS, 0, 0        # cap_ms : + à gauche, en durée de pivot
    for a, degres in demandes:
        debut, sens = max(a, libre), 1 if degres > 0 else -1
        voulu = abs(degres) / deg_par_ms
        duree = int(min(voulu, tour_ms, tour_ms - sens * cap_ms, FIN_MS - debut))
        if duree < ROUES_PAS_MIN_MS:
            corrections.append("tourne à {:g} s : trop court, ou plus de place, ignoré".format(a / 1000))
            continue
        if debut > a:
            corrections.append("tourne repoussé à {:g} s".format(debut / 1000))
        if duree < int(min(voulu, DUREE_MAX_MS)):
            corrections.append("tourne raccourci à {:g} degrés".format(round(duree * deg_par_ms)))
        # Redit jusqu'au dernier pas : jamais à moins de ROUES_PAS_MIN_MS de l'arrêt, ni plus de 300 ms sans rien.
        images += [[debut + t, [-sens * ROUES_MAX, sens * ROUES_MAX]]
                   for t in range(0, duree - ROUES_PAS_MIN_MS + 1, ROUES_REDIT_MS)]
        fin = debut + duree
        images.append([fin, [0, 0]])
        cap_ms += sens * duree
        libre = fin + ROUES_PAS_MIN_MS
    return images, fin


def rotation_demandee(sequence: Dict[str, Any]) -> float:
    """Degrés que la séquence demande aux roues, tous sens ajoutés ; 0 sans pivot. `sequence` : rendue par composer."""
    roues = sequence.get("wheels", [])
    return sum(abs(bugs_joues.lacet_deg_s(*consigne)) * (suivante[0] - t) * sequence["duration"] / 1000
               for (t, consigne), suivante in zip(roues, roues[1:]))


def ampute(geste: Dict[str, Any], sequence: Dict[str, Any]) -> bool:
    """`composer` a-t-il retiré toute une famille demandée (tourne, bras, tête, son), ou ramené la rotation sous la moitié
    de la demande ? La description du LLM raconterait alors ce que le corps ne fait pas. Lu dans le formulaire brut :
    « "tourne": "360" » ou une clé « bras » demandaient bien quelque chose ; 0, null et vide ne demandent rien."""
    cles = [cle for cle, _ in _demandes(geste)]

    def perdue(debut: Tuple[str, ...], *pistes: str) -> bool:
        return any(cle.startswith(debut) for cle in cles) and not any(
            bugs_joues.bouge(v) for piste in pistes for _, v in sequence.get(piste, []))
    return (perdue(("bras",), *bugs_joues.PISTES_BRAS) or perdue(("tete", "tête"), "neck") or perdue(("son",), "audios")
            or not rotation_demandee(sequence) >= rotation_du_formulaire(geste) / 2)        # NaN (illisible) : amputé


def rotation_du_formulaire(geste: Dict[str, Any]) -> float:
    """Degrés que le LLM a demandés, tous sens ajoutés, avant toute correction ; NaN si l'un d'eux est illisible."""
    return sum(_degres(valeur) for cle, valeur in _demandes(geste) if cle.startswith("tourne"))


def _demandes(geste: Dict[str, Any]) -> List[Tuple[str, Any]]:
    return [(cle.lower(), valeur) for t in geste["temps"] if isinstance(t, dict) for cle, valeur in t.items() if valeur]


def _degres(valeur: Any) -> float:
    try:
        return abs(float(valeur))
    except (TypeError, ValueError, OverflowError):
        return math.nan


# ================================================================ vérifier
def verifier(sequence: object, references: Dict[str, Any]) -> List[str]:
    """Toutes les fautes d'un geste composé reçu (liste vide = jouable) ; la forme d'abord, seule."""
    if not isinstance(sequence, dict):
        return ["geste composé : objet JSON attendu"]
    erreurs = ["clé « {} » interdite".format(str(cle)[:40]) for cle in sequence if cle not in CLES_SEQUENCE]
    if sequence.get("name") != NOM or sequence.get("types") != [TYPE]:
        erreurs.append("name {!r} et types [{!r}] attendus".format(NOM, TYPE))
    desc = sequence.get("desc")
    if not (isinstance(desc, str) and len(desc) <= bugs_joues.DESC_MAX_CHARS):
        erreurs.append("desc : texte de {} caractères au plus".format(bugs_joues.DESC_MAX_CHARS))
    duree: Any = sequence.get("duration")
    if not (type(duree) is int and 0 < duree <= DUREE_MAX_MS):      # un flottant ne va pas dans l'int64 de StringTime
        erreurs.append("duration : entier de 1 à {} ms attendu".format(DUREE_MAX_MS))
        duree = None
    pistes = {piste: sequence[piste] for piste in bugs_joues.PISTES if piste in sequence}
    for piste, images in pistes.items():
        if isinstance(images, list) and len(images) > IMAGES_MAX:
            erreurs.append("{} : {} images au plus".format(piste, IMAGES_MAX))
        else:
            erreurs += donnees.verifier_piste(piste, images, duree, references)
    if erreurs:
        return erreurs                           # la suite suppose des images bien formées

    for piste, images in pistes.items():
        pas_ms = LUMIERE_PAS_MS if piste in TABLES else ROUES_PAS_MIN_MS
        if piste != "wheels" and any((b[0] - a[0]) * duree < pas_ms - EPS for a, b in zip(images, images[1:])):
            erreurs.append("{} : deux images à moins de {} ms".format(piste, pas_ms))
        if piste in donnees.PISTES_SERVOS and any(v != ARRET and not (donnees.est_nombre(v) and v > 0) for _, v in images):
            erreurs.append("{} : position au-dessus de 0, ou « {} », attendue".format(piste, ARRET))
        if piste in ("left_eye", "right_eye") and images and images[-1][1] not in (ARRET, CENTRE):
            erreurs.append("{} : la dernière image doit ramener l'œil au repos".format(piste))
        if piste in TABLES:
            for image in images:                 # une à une : coupé là, Didier garderait ce repos
                bugs_joues.verifier_repos([image], references[TABLES[piste]], piste, erreurs)
            if images and images[-1][1] != REPOS:
                erreurs.append("{} : la dernière image doit être « {} »".format(piste, REPOS))
    if erreurs:
        return erreurs                           # espacées, les images sont peu nombreuses : la suite les croise
    bugs_joues.verifier_mouvement(sequence, erreurs)
    bugs_joues.verifier_bras_seul(sequence, duree, erreurs, bugs_joues.BRAS_REPOS_MIN_MS)
    if "wheels" in sequence:
        bugs_joues.verifier_roues(sequence["wheels"], duree, erreurs)
    intervalles = bugs_joues.verifier_sons(sequence, duree, references["audios_manifeste"], erreurs)
    if any(fin * 1000 > duree + EPS for _, fin in intervalles):
        # AnimationManager.process le laisserait finir après le geste : l'arrêt d'urgence ne le couperait plus.
        erreurs.append("audios : un son finirait après la fin du geste")
    return erreurs
