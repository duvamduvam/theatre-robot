"""Contrat des BUGS JOUÉS (lot I0, 22/11 ; lots B2, 25/12, et B5b, 26/12) — un bug joué est une entrée du répertoire, pas une panne.

Étude : docs/etudes/etude-improvisation.md §2. Un bug joué = UNE séquence du dossier
`json/sequences/bugs-joues/`, de type "bug-joue", que le sélecteur choisit, annonce, joue et
rétablit (lot I1), et que la page scène joue à la main dès I0 (le visuel de David). Ce module
porte les GARANTIES DE CHARGEMENT (§2.1), une seule fois pour tout le dépôt : le contrat des
données (`donnees.verifier_sequence`, donc l'écrivain du robot et les tests de `data/`) les
applique à toute séquence de type "bug-joue", le répertoire du sélecteur et le pont web lisent
l'inventaire par `lire()`.

Garanties (chacune gravée par un test à valeur fixe, `test/test_bugs_joues.py`) :
- aucune piste `relay`, même VIDE : un faux redémarrage ne coupe aucune vraie alimentation ;
- ROUES (B5b, étude bugs §11.3) : la piste `wheels` est obligatoire et tourne vraiment. Pivots purs
  (gauche = -droite, ni avance ni recul) ; consigne ≤ ROUES_MAX (0,29, soit 1,0 rad/s : ce que le corps
  sûr laisse passer en sim, au-delà il rabote en silence) ; jamais à plus d'un tour de son cap de départ,
  dans un sens ou dans l'autre, arrêts compris (ROTATION_MAX_DEG). Rien pendant ROUES_DEBUT_MS : un bug
  commence par l'arrêt. La dernière image à [0, 0] est exigée de TOUTE piste roues par
  donnees.verifier_sequence ; ici, ROUES_FIN_MS au moins avant la fin : animations_node n'émet plus rien
  passé la durée. Une image n'est émise qu'une fois et le deadman coupe à 400 ms : pour durer, un pivot
  se REDIT (toutes les 200 ms dans les fichiers du dépôt) ; pas à moins de ROUES_PAS_MIN_MS : la piste
  n'émet qu'une image par tick de 50 ms, des images serrées joueraient en retard, donc plus longtemps ;
- durée ≤ DUREE_MAX_MS (30 s, comme les bugs du spectacle) : au-delà, c'est une panne ;
- son ≤ SON_MAX_S (4 s) d'affilée : la porte audio est fermée pendant un son, le « stop » vocal y
  est sourd. Durée LUE AU MANIFESTE des audios privés (`duree_s`, wav seulement) : un audio sans
  durée connue est refusé ;
- un bug se lit SANS voir le visage (étude bugs théâtraux §2 et §7) : un mouvement (piste `neck`,
  `left_arm` ou `right_arm` qui bouge vraiment), un son et une lumière (`faces` ou `robot_lights`) ;
- cou à 30° au plus de chaque côté du centre (COU_MIN..COU_MAX), mode aléatoire compris ; ni
  "up"/"down" (leurs pas s'additionnent sans borne), ni {"default": …} au cou ou aux bras (il
  déplace le repos du servo pour la suite) ;
- BRAS (B5c, étude bugs §11.4) : jamais un bras SEUL levé à l'horizontale et tenu plus de BRAS_SEUL_MAX_MS
  (500 ms) : il redescend, ou les deux sont levés. L'horizontale, pour chaque bras, d'après l'URDF
  (dadou_robot.urdf.xacro : pale pendante à l'angle 0, axe +y) et la conversion de la sim
  (servos_logic.pos99_to_radians : consigne 0..99 -> -90°..+90°) : consigne 0 (vers l'avant) et 99
  (vers l'arrière), le repos pendant à 50. La course s'arrête donc à l'horizontale : rien ne passe
  « au-dessus », et « levé » veut dire à moins de 30° d'elle (≤ BRAS_HAUT_AVANT ou ≥ BRAS_HAUT_ARRIERE,
  marge tranchée le 26/12 : à 9°, un bras tenu à 0,1 passait encore pour baissé). Vrai robot : repos et horizontale
  des bras non étalonnés (T181), la règle y sera à revoir ;
- la dernière image du cou le ramène au centre, celle d'un bras au repos ("stop" : le repos d'un
  bras diffère d'un bras à l'autre, aucune valeur fixe ne le dit) ;
- MARQUE_VRAI_ROBOT obligatoire : vraie = le bug n'est pas joué hors sim (`bloque_hors_sim`, lu
  par didier_core.sequences.animation_manager) tant que le protocole caméra hors sol ne l'a pas vu ;
- RÉTABLISSEMENT du repos : le visage et les lumières reviennent à l'entrée `default` au « stop »
  de fin. Le vrai code (didier_core.actions.face / lights) prend pour nouveau repos toute
  entrée marquée `"default": true` qu'on lui fait jouer (`default dark` ; plus `off` ni `fuzz`
  depuis c5ab9f62) : un bug qui en joue une sans rejouer `default` ensuite laisserait Didier
  ainsi après lui. Règle : la DERNIÈRE entrée marquée repos jouée par une piste est `default`
  lui-même. COUPÉ avant cette dernière, un bug laisserait l'autre repos : aucun des bugs du
  dépôt n'en joue (gravé, instant par instant, par didier_core test_bugs_joues_coupes.py) ;
- `desc` (ce que le public voit, pour la page et le scénariste) obligatoire ;
- PAROLE (B5d, 26/12, étude bugs §11.5) : `direction` (consigne de jeu pour la bouche, qui invente la phrase) et
  `direction_ms` (l'instant de la séquence où sa voix doit COMMENCER), les deux ensemble ou aucun. Il reste
  PAROLE_MIN_MS au moins avant la fin, et aucun son de plus de SON_SOUS_VOIX_S ne recouvre les PAROLE_LIBRE_MS
  qui suivent : un bruit gêne ? on déplace `direction_ms`, pas le son.

DANSE (27/12, etude-choregraphies-musicales.md) : un bug joué typé AUSSI "danse". Mêmes roues, mêmes bras, même dossier,
donc mêmes coupures ; en plus long (DANSE_DUREE_MAX_MS) et sur une chanson (DANSE_SON_MAX_S d'affilée). Le micro du vrai
robot est sourd pendant sa musique : « stop » n'y serait pas entendu, la marque MARQUE_VRAI_ROBOT y est donc exigée à true
(simulation seulement). Didier n'en lance jamais une de lui-même (didier_jeu.bug.Bugs.suivant) : David clique.

AVIS DE DAVID (lot B2 bis, étude §8 étage 2) : champ `avis` de l'entrée du bug au registre des
validations de sim, écrit par didier_web.validation_sim, attaché à l'empreinte du FICHIER (modifié,
l'avis tombe). « a_refaire » : Didier ne le joue plus de lui-même (didier_jeu) ; « garder » : exigé
sur le vrai robot EN PLUS de la marque (`garde_par_david`, lu par AnimationManager).

PARTAGÉ (L2a, 29/12) : les bornes du CORPS et du son (fonctions sans « _ » : `verifier_roues`, `verifier_mouvement`,
`verifier_bras_seul`, `verifier_sons`, `verifier_repos`…) valent aussi pour le geste composé (geste_libre), qui les
appelle. Ce qu'un bug DOIT contenir (roues, mouvement, son et lumière obligatoires) reste à part.

Python PUR, stdlib + theatre_contrats.donnees.
"""
import json
import math
import os
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple

from theatre_contrats import donnees

DOSSIER = "bugs-joues"                       # sous json/sequences/
TYPE = "bug-joue"
DUREE_MAX_MS = 30_000
SON_MAX_S = 4.0
TYPE_DANSE = "danse"                         # en plus de TYPE
DANSE_DUREE_MAX_MS = 45_000
DANSE_SON_MAX_S = 43.0
ANTI_REBOND_S = 2.0                          # AudioManager.new_play_timeout : même son redemandé avant = ignoré
PISTES_INTERDITES = ("relay",)
ROUES_MAX = 0.29
# Cinématique de wheels_bridge_node (DiffDrive), recopiée : ce module n'importe pas didier_drive ;
# l'égalité est gravée par didier_drive/test/test_wheels_bridge_node.py.
VOIE_M = 0.58
VITESSE_ROUE_MS = 1.0                         # à la consigne 1,0
ROTATION_MAX_DEG = 365.0                      # écart au cap de départ : un tour, plus 5° (écrit en 6,3 s à 0,29, il fait 361°)
ROUES_DEBUT_MS = 1000
ROUES_FIN_MS = 200
ROUES_PAS_MIN_MS = 100
MARQUE_VRAI_ROBOT = "apres_protocole_camera"   # vrai robot : seulement après le protocole caméra
PISTES_MOUVEMENT = ("neck", "left_arm", "right_arm")
PISTES_LUMIERE = ("faces", "robot_lights")
# Cou (piste en fractions 0..1, mode aléatoire en consignes 0..99) : servo.py envoie la consigne c
# à l'angle c × 180 / 99, centre 90°. 33 -> 60° et 66 -> 120°, soit 30° de chaque côté.
COU_MIN, COU_MAX = 0.33, 0.66
COU_MIN_CONSIGNE, COU_MAX_CONSIGNE = 33, 66
CENTRE = 0.5                                  # consigne 50 = DEFAULT_POS du cou
ARRET = "stop"                                # retour au repos propre à chaque servo
PISTES_BRAS = ("left_arm", "right_arm")
BRAS_HAUT_AVANT, BRAS_HAUT_ARRIERE = 16, 83   # consigne 0..99 : « levé » à moins de 30° de -90° ou de +90°
BRAS_SEUL_MAX_MS = 500                        # un bras levé seul, tenu
BRAS_REPOS_MIN_MS = 500                       # avant une nouvelle tenue ; geste composé seulement (T250 : faux_redemarrage)
REPOS = "default"                            # entrée de repos du visage ET des lumières
DESC_MAX_CHARS = 80
DIRECTION_MAX_CHARS = 300        # écrite à la main, sans fait ajouté : moins que tour_spontane
PAROLE_MIN_MS = 4000                         # de direction_ms à la fin, au moins
PAROLE_LIBRE_MS = 2000                       # après direction_ms, sans son plus long que :
SON_SOUS_VOIX_S = 0.5
AVIS_GARDER, AVIS_A_REFAIRE = "garder", "a_refaire"   # « pas encore vu » = pas d'avis au registre
AVIS = (AVIS_GARDER, AVIS_A_REFAIRE)
NOTE_MAX_CHARS = 120
EPS = 1e-6                                    # arrondi des flottants (ms ou s)


def est_bug_joue(sequence: object) -> bool:
    types = sequence.get("types") if isinstance(sequence, dict) else None
    return isinstance(types, list) and TYPE in types


def est_danse(sequence: object) -> bool:
    return isinstance(sequence, dict) and est_bug_joue(sequence) and TYPE_DANSE in sequence["types"]


def _son_max_s(sequence: Dict[str, Any]) -> float:
    return DANSE_SON_MAX_S if est_danse(sequence) else SON_MAX_S


def bloque_hors_sim(sequence: object) -> bool:
    """Vrai si cette séquence ne doit pas être jouée sur le vrai robot. Un bug joué sans la marque
    (ou avec autre chose que false) est bloqué : le doute ne fait pas bouger."""
    return isinstance(sequence, dict) and est_bug_joue(sequence) and sequence.get(MARQUE_VRAI_ROBOT) is not False


def _valeurs(piste: object) -> List[Any]:
    """Les valeurs des images [t, valeur] bien formées (la forme est jugée par donnees)."""
    images = piste if isinstance(piste, list) else []
    return [image[1] for image in images if isinstance(image, list) and len(image) == 2]


def bouge(valeur: Any) -> bool:
    """Vrai si l'image ordonne autre chose que le repos ou le centre."""
    if isinstance(valeur, dict):
        bornes = (valeur.get("random move min"), valeur.get("random move max"))
        return valeur.get("mode") == "random" and bornes != (50, 50)
    return valeur != ARRET and valeur != CENTRE


def _verifier_cou(piste: object, erreurs: List[str]) -> None:
    for i, valeur in enumerate(_valeurs(piste)):
        if donnees.est_nombre(valeur):
            if not COU_MIN <= valeur <= COU_MAX:
                erreurs.append("neck[{}] : {:g} hors de {}..{} (30° de chaque côté du centre)".format(
                    i, valeur, COU_MIN, COU_MAX))
        elif isinstance(valeur, dict):
            bornes = (valeur.get("random move min"), valeur.get("random move max"))
            if not (valeur.get("mode") == "random" and all(
                    isinstance(b, int) and COU_MIN_CONSIGNE <= b <= COU_MAX_CONSIGNE for b in bornes)):
                erreurs.append("neck[{}] : mode \"random\" avec « random move min/max » entiers de {} à {} "
                               "attendu (30° de chaque côté du centre)".format(i, COU_MIN_CONSIGNE, COU_MAX_CONSIGNE))
        elif valeur != ARRET:
            erreurs.append("neck[{}] : {!r} interdit (ni « up » ni « down » : leur course n'est pas "
                           "bornée)".format(i, valeur))


def lacet_deg_s(gauche: float, droite: float) -> float:
    """Vitesse de rotation (degrés par seconde, + à gauche) de cette consigne de roues."""
    return math.degrees((droite - gauche) * VITESSE_ROUE_MS / VOIE_M)


def _images_roues(piste: object) -> List[Any]:
    """Les images [t, [gauche, droite]] bien formées (la forme est jugée par donnees)."""
    return [i for i in (piste if isinstance(piste, list) else []) if isinstance(i, list) and len(i) == 2
            and donnees.est_nombre_fini(i[0]) and isinstance(i[1], list) and len(i[1]) == 2
            and all(donnees.est_nombre_fini(v) for v in i[1])]


def verifier_roues(piste: object, duree_ms: Optional[float], erreurs: List[str]) -> None:
    """Pivots bornés (en-tête). Le cap (signé, + à gauche) est l'intégrale de la CONSIGNE, chaque image
    tenue jusqu'à la suivante ; ce n'est pas le cap réel : deadman, corps sûr, glissement et inertie le changent."""
    images = _images_roues(piste)
    cap, trop = 0.0, False
    for n, (t, (gauche, droite)) in enumerate(images):
        if gauche != -droite:
            erreurs.append("wheels[{}] : {} n'est pas un pivot (gauche = -droite, ni avance ni recul)".format(
                n, [gauche, droite]))
        if max(abs(gauche), abs(droite)) > ROUES_MAX:
            erreurs.append("wheels[{}] : consigne {} au-delà de {} (ROUES_MAX)".format(n, [gauche, droite], ROUES_MAX))
        if duree_ms is None:
            continue
        if (gauche or droite) and t * duree_ms < ROUES_DEBUT_MS - EPS:
            erreurs.append("wheels[{}] : roues à {:g} ms, avant {} ms : un bug commence par l'arrêt "
                           "(ROUES_DEBUT_MS)".format(n, t * duree_ms, ROUES_DEBUT_MS))
        if n and (t - images[n - 1][0]) * duree_ms < ROUES_PAS_MIN_MS - EPS:
            erreurs.append("wheels[{}] : à moins de {} ms de la précédente (ROUES_PAS_MIN_MS)".format(n, ROUES_PAS_MIN_MS))
        cap += lacet_deg_s(gauche, droite) * ((images[n + 1][0] if n + 1 < len(images) else 1) - t) * duree_ms / 1000.0
        if abs(cap) > ROTATION_MAX_DEG and not trop:         # dit une fois
            trop = True
            erreurs.append("wheels[{}] : à plus d'un tour de son cap de départ (ROTATION_MAX_DEG)".format(n))
    if images and duree_ms is not None and (1 - images[-1][0]) * duree_ms < ROUES_FIN_MS - EPS:
        erreurs.append("wheels : la dernière image doit tomber {} ms au moins avant la fin (ROUES_FIN_MS)".format(
            ROUES_FIN_MS))


def bras_leve(valeur: Any) -> int:
    """-1 (vers l'avant) ou 1 (vers l'arrière) si l'image tient le bras à l'horizontale (en-tête), 0 sinon. Un mode
    aléatoire ne le tient que si TOUTE sa plage y est d'un même côté ; sinon il bouge."""
    if isinstance(valeur, dict):
        valeurs = (valeur.get("random move min"), valeur.get("random move max"))
    else:
        # Même quirk que Servo.set_target : ]0, 1] est une fraction.
        valeurs = (valeur * 100 if donnees.est_nombre(valeur) and 0 < valeur <= 1 else valeur,) * 2
    if not all(donnees.est_nombre(v) for v in valeurs):
        return 0
    return -1 if all(v <= BRAS_HAUT_AVANT for v in valeurs) else int(all(v >= BRAS_HAUT_ARRIERE for v in valeurs))


def bras_trop_tenus(images: List[Tuple[float, str, int]], fin_ms: float,
                    repos_min_ms: float = 0) -> List[Tuple[str, float, float, float]]:
    """[(bras, tenu depuis, de trop à partir de, constaté à)] (ms), une fois par tenue de plus de
    BRAS_SEUL_MAX_MS. `images` = [(instant_ms, bras, bras_leve)], dans l'ordre. Un bras sans image est au repos.

    `repos_min_ms` (geste composé : BRAS_REPOS_MIN_MS) : la tenue ne repart de zéro qu'après ce temps baissé, ou les
    deux levés ; plus court, il compte dedans, car la rampe du servo n'a pas eu le temps de descendre. L'AUTRE bras,
    renversé d'avant en arrière, repasse par le bas : pendant ce temps il ne compte pas comme levé."""
    trop: List[Tuple[str, float, float, float]] = []
    instants = sorted({i[0] + d for i in images for d in (0, repos_min_ms) if i[0] + d < fin_ms})
    for bras, autre in (PISTES_BRAS, PISTES_BRAS[::-1]):
        leves, autre_des = dict.fromkeys(PISTES_BRAS, 0), 0.0
        situation, debut, depuis, dit = "bas", -math.inf, None, False
        for t in instants + [fin_ms]:
            for instant, piste, leve in images:
                if instant == t:
                    if piste == autre and leve * leves[autre] < 0:
                        autre_des = t + repos_min_ms
                    leves[piste] = leve
            nouvelle = "bas" if not leves[bras] else "deux" if leves[autre] and t >= autre_des else "seul"
            if nouvelle == situation and t < fin_ms:
                continue
            if situation != "seul":
                if t - debut >= repos_min_ms - EPS:
                    depuis, dit = None, False
            elif t - depuis > BRAS_SEUL_MAX_MS + EPS and not dit:
                trop.append((bras, depuis, max(debut, depuis + BRAS_SEUL_MAX_MS), t))
                dit = True
            if nouvelle != "bas" and depuis is None:
                depuis = t
            situation, debut = nouvelle, t
    return sorted(trop, key=lambda tenue: tenue[2])


def verifier_bras_seul(sequence: Dict[str, Any], duree_ms: Optional[float], erreurs: List[str],
                       repos_min_ms: float = 0) -> None:
    """Jamais un bras seul levé et tenu (en-tête). `repos_min_ms` : bras_trop_tenus."""
    if duree_ms is None:
        return
    # Arrondi : i[0] est un instant déjà divisé par la durée, deux images du même instant doivent le rester.
    images = sorted((round(float(i[0]) * duree_ms, 6), piste, bras_leve(i[1]))
                    for piste in PISTES_BRAS for i in (sequence.get(piste) or [])
                    if isinstance(i, list) and len(i) == 2 and donnees.est_nombre_fini(i[0]))
    for seul, depuis, _, t in bras_trop_tenus(images, duree_ms, repos_min_ms):
        erreurs.append("{} : levé seul à l'horizontale pendant {:g} ms à partir de {:g} ms{}, au-delà de "
                       "{} ms (BRAS_SEUL_MAX_MS)".format(
                           seul, round(t - depuis), round(depuis),
                           ", repos de moins de {:g} ms compris".format(repos_min_ms) if repos_min_ms else "",
                           BRAS_SEUL_MAX_MS))


def _verifier_canaux(sequence: Dict[str, Any], erreurs: List[str]) -> None:
    """Un bug se lit sans voir le visage : les trois canaux (étude bugs théâtraux §7)."""
    if not any(bouge(v) for p in PISTES_MOUVEMENT for v in _valeurs(sequence.get(p))):
        erreurs.append("mouvement obligatoire : aucune piste neck, left_arm ou right_arm ne bouge "
                       "(une piste qui reste au repos ne compte pas)")
    if not any(isinstance(v, str) and v != donnees.COMMANDE_AUDIO_STOP for v in _valeurs(sequence.get("audios"))):
        erreurs.append("son obligatoire : la piste audios ne joue aucun fichier")
    if not any(v != REPOS for p in PISTES_LUMIERE for v in _valeurs(sequence.get(p))):
        erreurs.append("lumière obligatoire : ni faces ni robot_lights n'affiche autre chose que « {} »".format(REPOS))


def verifier_mouvement(sequence: Dict[str, Any], erreurs: List[str]) -> None:
    """L'amplitude du cou et le retour au repos du cou et des bras."""
    _verifier_cou(sequence.get("neck"), erreurs)
    for piste in PISTES_MOUVEMENT:
        valeurs = _valeurs(sequence.get(piste))
        if any(isinstance(v, dict) and "default" in v for v in valeurs):
            erreurs.append("{} : « default » interdit (il déplace le repos du servo après le bug)".format(piste))
        fins = (ARRET, CENTRE) if piste == "neck" else (ARRET,)
        if valeurs and valeurs[-1] not in fins:
            erreurs.append("{} : la dernière image doit ramener {}".format(
                piste, "le cou au centre ({} ou « stop »)".format(CENTRE) if piste == "neck"
                else "le bras au repos (« stop »)"))


def _intervalles_audio(sequence: Dict[str, Any], duree_ms: Optional[float], manifeste: Dict[str, Any],
                       erreurs: List[str]) -> List[Tuple[float, float]]:
    """[(début_s, fin_s)] des sons de la piste `audios` ; erreurs pour un son sans durée
    connue ou trop long. Une valeur hors forme est jugée par donnees.verifier_sequence."""
    intervalles: List[Tuple[float, float]] = []
    son_max_s = _son_max_s(sequence)
    for i, image in enumerate(sequence.get("audios") or []):
        if not (isinstance(image, list) and len(image) == 2 and donnees.est_nombre(image[0])):
            continue
        fichier = image[1]
        if fichier == donnees.COMMANDE_AUDIO_STOP or not isinstance(fichier, str):
            continue
        duree = (manifeste.get(fichier) or {}).get("duree_s")
        if not (donnees.est_nombre_fini(duree) and isinstance(duree, (int, float))):
            erreurs.append("audios[{}] : durée de {} inconnue au manifeste (wav attendu) : "
                           "un bug joué ne cite que des sons de {} s au plus".format(i, fichier, son_max_s))
            continue
        if duree > son_max_s:
            erreurs.append("audios[{}] : {} dure {:g} s, au-delà de {} s (SON_MAX_S)".format(
                i, fichier, duree, son_max_s))
            continue
        if duree_ms is not None:
            debut = image[0] * duree_ms / 1000.0
            intervalles.append((debut, debut + duree))
    return intervalles


def _verifier_repetitions(sequence: Dict[str, Any], duree_ms: Optional[float], erreurs: List[str]) -> None:
    """Un son redemandé trop tôt après lui-même est IGNORÉ par audio_node (anti-rebond) : le public ne
    l'entendrait pas. Un autre son entre les deux lève l'anti-rebond."""
    images = [i for i in sequence.get("audios") or []
              if isinstance(i, list) and len(i) == 2 and donnees.est_nombre(i[0]) and isinstance(i[1], str)]
    for (avant, son), (apres, suivant) in zip(images, images[1:]):
        if duree_ms is not None and son == suivant and (apres - avant) * duree_ms / 1000.0 < ANTI_REBOND_S - EPS:
            erreurs.append("audios : {} redemandé moins de {} s après lui-même, il serait ignoré "
                           "(alterner deux fichiers)".format(son, ANTI_REBOND_S))


def _son_d_affilee(intervalles: List[Tuple[float, float]]) -> float:
    """Plus longue plage de son continu (s) : deux sons qui se touchent ou se chevauchent
    tiennent la porte audio fermée d'un seul tenant."""
    plus_long = 0.0
    debut = fin = 0.0
    premier = True
    for a, b in sorted(intervalles):
        if premier or a > fin:
            debut, fin, premier = a, b, False
        else:
            fin = max(fin, b)
        plus_long = max(plus_long, fin - debut)
    return plus_long


def verifier_sons(sequence: Dict[str, Any], duree_ms: Optional[float], manifeste: Dict[str, Any],
                  erreurs: List[str]) -> List[Tuple[float, float]]:
    """Durée connue et bornée de chaque son, d'affilée comprise, et anti-rebond. -> les intervalles joués (s)."""
    intervalles = _intervalles_audio(sequence, duree_ms, manifeste, erreurs)
    _verifier_repetitions(sequence, duree_ms, erreurs)
    affilee, son_max_s = _son_d_affilee(intervalles), _son_max_s(sequence)
    if affilee > son_max_s + EPS:
        erreurs.append("audios : {:g} s de son d'affilée, au-delà de {} s (SON_MAX_S)".format(affilee, son_max_s))
    return intervalles


def _verifier_parole(sequence: Dict[str, Any], duree_ms: Optional[float], intervalles: List[Tuple[float, float]],
                     erreurs: List[str]) -> None:
    """La consigne de la bouche et l'instant de sa voix (en-tête)."""
    direction, debut = sequence.get("direction"), sequence.get("direction_ms")
    if (direction is None) != (debut is None):
        erreurs.append("direction et direction_ms : les deux ensemble, ou aucun")
    if direction is not None and not (
            isinstance(direction, str) and direction.strip() and len(direction) <= DIRECTION_MAX_CHARS):
        erreurs.append("direction : texte non vide de {} caractères au plus, ou absente".format(DIRECTION_MAX_CHARS))
    if debut is None:
        return
    if type(debut) is not int:
        erreurs.append("direction_ms : entier attendu, en millisecondes")
        return
    if duree_ms is None:
        return
    if not 0 <= debut <= duree_ms - PAROLE_MIN_MS:
        erreurs.append("direction_ms : {} hors de 0..{:g} (la durée moins PAROLE_MIN_MS)".format(
            debut, duree_ms - PAROLE_MIN_MS))
    for a, b in intervalles:
        if b - a > SON_SOUS_VOIX_S + EPS and a * 1000 < debut + PAROLE_LIBRE_MS - EPS and b * 1000 > debut + EPS:
            erreurs.append("direction_ms : un son de {:g} s, à {:g} ms, recouvre la voix ({} ms à partir de {} ms)".format(
                round(b - a, 3), round(a * 1000), PAROLE_LIBRE_MS, debut))


def verifier_repos(piste: object, table: Dict[str, Any], nom_piste: str, erreurs: List[str]) -> None:
    """La dernière entrée marquée `"default": true` jouée par la piste doit être REPOS."""
    dernier = None
    for image in piste if isinstance(piste, list) else []:
        if isinstance(image, list) and len(image) == 2 and isinstance(image[1], str):
            entree = table.get(image[1])
            if isinstance(entree, dict) and entree.get("default"):
                dernier = image[1]
    if dernier is not None and dernier != REPOS:
        erreurs.append("{} : « {} » devient le repos (\"default\": true) et rien ne rejoue « {} » "
                       "après lui — Didier resterait ainsi après le bug".format(nom_piste, dernier, REPOS))


def _duree_ms(sequence: Dict[str, Any]) -> Optional[float]:
    duree = sequence.get("duration")
    return float(duree) if donnees.est_nombre(duree) and isinstance(duree, (int, float)) and duree > 0 else None


def verifier_deroule(sequence: Dict[str, Any]) -> List[str]:
    """Tout ce qui borne le MOUVEMENT : type, durée, roues, relais, cou et bras, forme comprise. Sans aucune
    référence (sons, expressions) : animations_node le rejuge au moment de jouer (T196), un fichier posé à la
    main n'étant passé ni par l'écrivain du robot ni par l'inventaire."""
    erreurs = []
    if not est_bug_joue(sequence):
        erreurs.append("types : {!r} absent (tout fichier de {}/ est un bug joué)".format(TYPE, DOSSIER))
    duree_ms = _duree_ms(sequence)
    if duree_ms is None:
        erreurs.append("champ 'duration' (ms > 0) obligatoire")
    elif duree_ms > (DANSE_DUREE_MAX_MS if est_danse(sequence) else DUREE_MAX_MS):
        erreurs.append("duration {} ms au-delà de {} ms (DUREE_MAX_MS) : au-delà, c'est une panne".format(
            sequence["duration"], DANSE_DUREE_MAX_MS if est_danse(sequence) else DUREE_MAX_MS))
    if est_danse(sequence) and sequence.get(MARQUE_VRAI_ROBOT) is not True:
        erreurs.append("{} : true exigé d'une danse (micro sourd pendant la chanson : simulation seulement)".format(
            MARQUE_VRAI_ROBOT))
    if "wheels" in sequence:
        erreurs += donnees.verifier_piste("wheels", sequence["wheels"], duree_ms, {})
    if not any(v for _, paire in _images_roues(sequence.get("wheels")) for v in paire):
        erreurs.append("roues obligatoires : la piste wheels ne fait tourner aucune roue")
    verifier_roues(sequence.get("wheels"), duree_ms, erreurs)
    for piste in PISTES_INTERDITES:
        if piste in sequence:
            erreurs.append("piste {} interdite dans un bug joué (même vide)".format(piste))
    _verifier_canaux(sequence, erreurs)
    verifier_mouvement(sequence, erreurs)
    verifier_bras_seul(sequence, duree_ms, erreurs)
    return erreurs


def verifier_bug_joue(sequence: object, references: Dict[str, Any]) -> List[str]:
    """Les garanties du §2.1 sur UNE séquence (toutes les fautes, liste vide = conforme). Du contrat
    général des séquences (donnees.verifier_sequence l'appelle), ne refait que la piste roues."""
    if not isinstance(sequence, dict):
        return ["bug joué : objet JSON attendu"]
    erreurs = verifier_deroule(sequence)
    duree_ms = _duree_ms(sequence)
    if not isinstance(sequence.get(MARQUE_VRAI_ROBOT), bool):
        erreurs.append("{} : true ou false attendu (true = pas sur le vrai robot avant le protocole caméra)".format(
            MARQUE_VRAI_ROBOT))
    desc = sequence.get("desc")
    if not (isinstance(desc, str) and desc.strip() and len(desc) <= DESC_MAX_CHARS):
        erreurs.append("desc : texte non vide de {} caractères au plus".format(DESC_MAX_CHARS))
    intervalles = verifier_sons(sequence, duree_ms, references["audios_manifeste"], erreurs)
    _verifier_parole(sequence, duree_ms, intervalles, erreurs)
    verifier_repos(sequence.get("faces"), references["expressions"], "faces", erreurs)
    verifier_repos(sequence.get("robot_lights"), references["robot_lights"], "robot_lights", erreurs)
    return erreurs


# ================================================================ avis de David (lot B2 bis)
def avis_valide(valeur: object, note: object) -> bool:
    return valeur in AVIS and isinstance(note, str) and len(note) <= NOTE_MAX_CHARS


def avis_en_cours(registre: Dict[str, Any], nom: str, empreinte: Optional[str]) -> Optional[Dict[str, str]]:
    """L'avis {valeur, note, empreinte} de David sur la version `empreinte` du bug `<dossier>/<nom>` ;
    None = pas encore vu (ou modifié depuis). Hors forme = ValueError : on ne devine pas un avis."""
    entree = registre["sequence"].get(nom, {})
    avis = entree.get("avis") if isinstance(entree, dict) else entree
    if avis is None:
        return None
    if not (isinstance(avis, dict) and avis_valide(avis.get("valeur"), avis.get("note"))
            and isinstance(avis.get("empreinte"), str)):
        raise ValueError("avis illisible au registre : {}".format(nom))
    return avis if avis["empreinte"] == empreinte else None


def lire_avis(data_dir: "os.PathLike[str] | str", ids: Iterable[str]) -> Dict[str, Optional[Dict[str, str]]]:
    """{id: avis en cours ou None} des bugs `ids`, relu DU DISQUE (registre et séquences). Lève OSError
    ou ValueError si le registre ou une séquence est illisible."""
    registre = donnees.lire_registre(data_dir)
    noms = {id_: "{}/{}".format(DOSSIER, id_) for id_ in ids}
    return {id_: avis_en_cours(registre, nom, donnees.empreinte_contenu("sequence", nom, data_dir))
            for id_, nom in noms.items()}


def garde_par_david(registre: Dict[str, Any], nom: str, empreinte: str) -> bool:
    """Vrai seulement si David a dit « garder » de cette version ; le doute ne fait pas bouger."""
    try:
        avis = avis_en_cours(registre, nom, empreinte)
    except ValueError:
        return False
    return avis is not None and avis["valeur"] == AVIS_GARDER


# ================================================================ inventaire du dossier
@dataclass(frozen=True)
class BugJoue:
    id: str                    # nom du fichier = nom joué par animations_node
    chemin: str                # relatif au dossier des séquences
    desc: str
    apres_protocole_camera: bool
    duree_s: float
    direction: Optional[str]   # consigne de jeu pour la bouche, et quand sa voix commence ; les deux ou aucun
    direction_ms: Optional[int]
    pistes: Tuple[str, ...]    # pistes non vides, triées (ce que le bug touche)
    danse: bool = False        # jamais choisie par Didier


@dataclass(frozen=True)
class Inventaire:
    acceptes: Tuple[BugJoue, ...]
    refuses: Tuple[Tuple[str, Tuple[str, ...]], ...]   # (chemin, erreurs)


def fichiers(data_dir: "os.PathLike[str] | str") -> Dict[str, Tuple[int, int, int]]:
    """{nom: (inode, date, taille)} des fichiers de bugs-joues/, sans en lire aucun : ce qui dit qu'un bug a été
    ajouté ou modifié, et quels noms sont ceux de bugs quand aucun JSON n'est lisible. OSError possible."""
    vus = {}
    for dossier, _, noms in os.walk(os.path.join(str(data_dir), donnees.DOSSIER_SEQUENCES, DOSSIER)):
        for nom in (n for n in noms if n.endswith(".json")):
            etat = os.stat(os.path.join(dossier, nom))
            vus[nom[:-len(".json")]] = (etat.st_ino, etat.st_mtime_ns, etat.st_size)
    return vus


PISTES: Tuple[str, ...] = donnees.PISTES_SERVOS + donnees.AUTRES_PISTES


def lire(data_dir: "os.PathLike[str] | str", dossier_audios: "os.PathLike[str] | str | None" = None) -> Inventaire:
    """Inventaire des bugs joués de `data_dir` : chaque fichier de json/sequences/bugs-joues/
    jugé par le contrat COMPLET des séquences (qui applique les garanties ci-dessus) ; une
    séquence de type "bug-joue" rangée ailleurs est refusée aussi, comme un homonyme d'une autre
    séquence (animations_node résout par le nom de fichier et n'en garde qu'un). Un refus ne
    fait jamais tomber les autres. Ne lève que si le robot est cassé (fichier de référence
    illisible), comme charger_references."""
    references = donnees.charger_references(data_dir, dossier_audios)
    racine = os.path.join(str(data_dir), donnees.DOSSIER_SEQUENCES)
    acceptes: List[BugJoue] = []
    refuses: List[Tuple[str, Tuple[str, ...]]] = []
    noms: Dict[str, List[str]] = {}
    candidats: List[Tuple[str, str, Any, bool]] = []
    for dossier, _, fichiers in sorted(os.walk(racine)):
        for fichier in sorted(f for f in fichiers if f.endswith(".json")):
            chemin = os.path.relpath(os.path.join(dossier, fichier), racine).replace(os.sep, "/")
            nom = fichier[:-len(".json")]
            noms.setdefault(nom, []).append(chemin)
            dans_dossier = chemin.split("/")[0] == DOSSIER
            try:
                with open(os.path.join(dossier, fichier), encoding="utf-8") as f:
                    sequence = json.load(f)
            except (OSError, ValueError) as e:
                if dans_dossier:
                    refuses.append((chemin, ("illisible : {}".format(e),)))
                continue
            if dans_dossier or est_bug_joue(sequence):
                candidats.append((chemin, nom, sequence, dans_dossier))
    for chemin, nom, sequence, dans_dossier in candidats:
        erreurs = [] if dans_dossier else ["type {!r} hors du dossier {}/".format(TYPE, DOSSIER)]
        erreurs += donnees.verifier_sequence(sequence, references)
        if not est_bug_joue(sequence):
            # verifier_sequence n'applique les garanties qu'aux séquences TYPÉES bug-joue.
            erreurs += [e for e in verifier_bug_joue(sequence, references) if e not in erreurs]
        if len(noms[nom]) > 1:
            erreurs.append("nom « {} » en double ({}) : animations_node n'en jouerait qu'un".format(
                nom, ", ".join(noms[nom])))
        if erreurs:
            refuses.append((chemin, tuple(erreurs)))
            continue
        acceptes.append(BugJoue(
            id=nom, chemin=chemin, desc=sequence["desc"].strip(), apres_protocole_camera=sequence[MARQUE_VRAI_ROBOT],
            duree_s=sequence["duration"] / 1000.0, direction=sequence.get("direction"),
            direction_ms=sequence.get("direction_ms"),
            pistes=tuple(sorted(p for p in PISTES if sequence.get(p))), danse=est_danse(sequence)))
    return Inventaire(tuple(acceptes), tuple(refuses))
