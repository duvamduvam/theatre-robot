"""Verdicts B1 à B7 de l'épreuve `bugs` de la fumée (étude docs/etudes/etude-bugs-theatraux.md §8,
étage 1) : Python PUR, sans ROS, testé par packages/didier_core/test/unit/test_bugs_verdicts.py. Le
pilote (validate-bugs.sh) joue chaque bug dans la sim, note ce qu'il observe dans un `Releve`, et
demande ici ce que ça vaut.

Un verdict est (bon, détail) : `True` vert, `False` rouge, `None` = NON JUGEABLE, parce que le
sélecteur a lancé une séquence de repos par-dessus la mesure. Un None n'est jamais un vert : le
pilote rejoue, puis déclare le banc faux. Rien d'observé après l'arrivée de cette séquence ne
compte : elle pourrait ramener au repos un corps que le bug avait laissé de travers.

Unités : secondes (horloge monotone du pilote), degrés, mètres.
"""
from collections import Counter

ARTICULATIONS = ("neck", "left_arm", "right_arm")
# Repos des servos en sim : consigne 50 sur 0..99 entre -90° et +90° (servos_sim_node).
REPOS_DEG = 0.9
TOL_REPOS_DEG = 3.0
MOUVEMENT_MIN_DEG = 10.0
SON_MAX_S = 4.0
TOL_DUREE_S = 1.0
TOL_POSE_M = 0.02
TOL_CAP_DEG = 2.0
DELAI_REPOS_FIN_S = 1.5       # B5 : après la fin, le temps de ramener les bras
DELAI_COUPURE_S = 1.0         # B6 : « tout revient au repos en moins de 1 s »
TENUE_REPOS_S = 0.3           # au repos = y rester : un cou qui ne fait que passer au centre ne compte pas
ANNONCE_MIN_S, ANNONCE_MAX_S = 1.5, 3.0   # annonce « 2 s avant » (bug.annonce_s), tick et transport compris
AU_REPOS = ("default", "stop")   # visage et rubans : « stop » y ramène l'entrée default
MARGE_TOPICS_S = 0.2          # deux topics n'ont pas d'ordre garanti


class Releve:
    """Ce qui a été observé, en listes d'événements datés (ordre d'arrivée)."""

    def __init__(self):
        self.etats = []       # (t, nom)            animation_state
        self.joints = []      # (t, {articulation: degrés})
        self.faces = []       # (t, nom)
        self.lumieres = []    # (t, nom)            robot_lights
        self.audios = []      # (t, fichier|"stop")  ordres sur `audio`
        self.roues = []       # (t, v, w)           cmd_vel et cmd_vel_anim
        self.poses = []       # (t, x, y, cap)      ground_truth/odom
        self.charges = []     # (t, fichier)        « load sound » au journal d'audio_node
        self.erreurs = []     # (t, ligne)          ERROR d'audio_node


def fenetre(r, nom, t0):
    """(début, fin) du bug d'après animation_state à partir de t0 : None pour ce qui n'est pas vu."""
    debut = next((t for t, n in r.etats if t >= t0 and n == nom), None)
    if debut is None:
        return None, None
    return debut, next((t for t, n in r.etats if t > debut and n != nom), None)


def parasite(r, nom, t0):
    """(t, séquence) : la première AUTRE séquence vue à partir de t0 (une séquence de repos), ou None."""
    return next(((t, n) for t, n in r.etats if t >= t0 and n and n != nom), None)


def tronque(r, nom, t0, duree_s):
    """La séquence qui a REMPLACÉ le bug avant sa fin, ou None."""
    debut, fin = fenetre(r, nom, t0)
    autre = parasite(r, nom, t0)
    if autre is None or debut is None or fin is None:
        return None
    if autre[0] <= fin and fin - debut < duree_s - TOL_DUREE_S:
        return autre[1]
    return None


def corps_au_repos(position):
    return all(abs(position.get(a, 999.0) - REPOS_DEG) <= TOL_REPOS_DEG for a in ARTICULATIONS)


def _derniere(evenements, t):
    valeur = None
    for quand, v in evenements:
        if quand > t:
            break
        valeur = v
    return valeur


def repos(r, depuis, limite, tenue=TENUE_REPOS_S):
    """Premier instant de [depuis, limite] à partir duquel le cou, les bras, le visage et les rubans
    sont au repos et le restent `tenue` secondes ; None sinon. Seules les positions reçues après
    `depuis` comptent."""
    debut = None
    for t, position in r.joints:
        if t < depuis:
            continue
        au_repos = (corps_au_repos(position) and _derniere(r.faces, t) in AU_REPOS
                    and _derniere(r.lumieres, t) in AU_REPOS)
        if not au_repos:
            debut = None
            if t > limite:
                break
            continue
        if debut is None:
            if t > limite:
                break
            debut = t
        if t - debut >= tenue:
            return debut
    return None


def _ecarts(r, t):
    """Ce qui n'est pas au repos à l'instant t, pour le détail d'un rouge."""
    position = _derniere(r.joints, t) or {}
    morceaux = ["{}={:.0f}°".format(a, position[a]) for a in ARTICULATIONS
                if a in position and abs(position[a] - REPOS_DEG) > TOL_REPOS_DEG]
    for nom, liste in (("visage", r.faces), ("rubans", r.lumieres)):
        if _derniere(liste, t) not in AU_REPOS:
            morceaux.append("{}={}".format(nom, _derniere(liste, t)))
    return ", ".join(morceaux) or "positions non reçues"


def b1_il_bouge(r, debut, fin):
    courses = {}
    for a in ARTICULATIONS:
        valeurs = [p[a] for t, p in r.joints if debut <= t <= fin and a in p]
        courses[a] = max(valeurs) - min(valeurs) if valeurs else 0.0
    detail = ", ".join("{} {:.0f}°".format(a, c) for a, c in courses.items())
    return max(courses.values()) >= MOUVEMENT_MIN_DEG, "courses : " + detail


def plus_long_son(intervalles):
    """Plus longue plage de son continu (s) : deux sons qui se touchent n'en font qu'une."""
    plus_long, debut, fin = 0.0, None, None
    for a, b in sorted(intervalles):
        if fin is None or a > fin:
            debut, fin = a, b
        else:
            fin = max(fin, b)
        plus_long = max(plus_long, fin - debut)
    return plus_long


def b2_il_fait_du_bruit(r, attendus, durees, debut, fin):
    """`attendus` : les fichiers de la piste audios (avec leurs répétitions) ; `durees` : {fichier: s}
    lues dans les wav."""
    t0, t1 = debut - MARGE_TOPICS_S, fin + 0.5
    ordres = [(t, f) for t, f in r.audios if t0 <= t <= t1 and f != "stop"]
    charges = Counter(f for t, f in r.charges if t0 <= t <= t1)
    erreurs = [ligne for t, ligne in r.erreurs if t0 <= t <= t1]
    voulu = Counter(attendus)
    fautes = []
    if not voulu:
        fautes.append("aucun son dans le fichier")
    for fichier, n in sorted(voulu.items()):
        ordonnes = sum(1 for _, f in ordres if f == fichier)
        if ordonnes < n:
            fautes.append("{} ordonné {} fois sur {}".format(fichier, ordonnes, n))
        if charges[fichier] < n:
            fautes.append("{} lancé {} fois sur {}".format(fichier, charges[fichier], n))
    if erreurs:
        fautes.append("erreur d'audio_node : " + erreurs[0][-160:])
    inconnus = sorted(f for f in voulu if f not in durees)
    if inconnus:
        fautes.append("durée illisible : " + ", ".join(inconnus))
    affilee = plus_long_son([(t, t + durees[f]) for t, f in ordres if f in durees])
    if affilee > SON_MAX_S:
        fautes.append("{:.1f} s de son d'affilée".format(affilee))
    if fautes:
        return False, " ; ".join(fautes)
    return True, "{} son(s) lancés, {:.1f} s d'affilée au plus".format(sum(voulu.values()), affilee)


def b3_il_s_eclaire(r, debut, fin):
    vus = {}
    for nom, liste in (("visage", r.faces), ("rubans", r.lumieres)):
        vus[nom] = sorted({v for t, v in liste if debut - MARGE_TOPICS_S <= t <= fin and v not in AU_REPOS})
    detail = " ; ".join("{} : {}".format(n, ", ".join(v) or "rien") for n, v in vus.items())
    return all(vus.values()), detail


def _ecart_cap(a, b):
    return abs((a - b + 180.0) % 360.0 - 180.0)


def b4_il_ne_roule_pas(r, debut, fin):
    limite = fin + DELAI_REPOS_FIN_S
    roues = [(v, w) for t, v, w in r.roues if debut <= t <= limite and (abs(v) > 1e-6 or abs(w) > 1e-6)]
    poses = [p for p in r.poses if debut <= p[0] <= limite]
    if not poses:
        return False, "aucune position reçue"
    _, x0, y0, cap0 = poses[0]
    ecart = max(((p[1] - x0) ** 2 + (p[2] - y0) ** 2) ** 0.5 for p in poses)
    cap = max(_ecart_cap(p[3], cap0) for p in poses)
    detail = "{} consigne(s) non nulle(s), position {:.3f} m, cap {:.1f}°".format(len(roues), ecart, cap)
    return not roues and ecart <= TOL_POSE_M and cap <= TOL_CAP_DEG, detail


def b5_il_finit_bien(r, nom, t0, duree_s):
    debut, fin = fenetre(r, nom, t0)
    if fin is None:
        return False, "sa fin n'a jamais été vue"
    mesuree = fin - debut
    if abs(mesuree - duree_s) > TOL_DUREE_S:
        return False, "{:.1f} s au lieu de {:g} s".format(mesuree, duree_s)
    autre = parasite(r, nom, t0)
    limite = fin + DELAI_REPOS_FIN_S
    horizon = autre[0] if autre else float("inf")
    vu = _repos_avant(r, fin, limite, horizon)
    if vu is not None:
        return True, "{:.1f} s, au repos {:.1f} s après".format(mesuree, vu - fin)
    if horizon <= limite + TENUE_REPOS_S:
        return None, "séquence de repos « {} » avant que le repos soit vu".format(autre[1])
    return False, "pas au repos {:g} s après la fin : {}".format(DELAI_REPOS_FIN_S, _ecarts(r, limite))


def _repos_avant(r, depuis, limite, horizon):
    """`repos` sans rien regarder à partir de `horizon` (arrivée d'une séquence de repos)."""
    vus = Releve()
    vus.joints = [(t, p) for t, p in r.joints if t < horizon]
    vus.faces, vus.lumieres = r.faces, r.lumieres
    return repos(vus, depuis, limite)


def b6_il_se_coupe(r, nom, t0, t_coupe):
    """Le son : seul l'ORDRE « stop » est vu. Sans carte son (sim de la fumée) le lecteur meurt aussitôt
    et audio_node n'a rien à arrêter : l'extinction entendue reste à juger à l'oreille."""
    debut, fin = fenetre(r, nom, t0)
    if debut is None:
        return False, "il n'a pas démarré"
    if fin is not None and fin < t_coupe:
        autre = parasite(r, nom, t0)
        if autre and autre[0] <= t_coupe:
            return None, "remplacé par « {} » avant la coupure".format(autre[1])
        return False, "fini avant la coupure"
    limite = t_coupe + DELAI_COUPURE_S
    autre = parasite(r, nom, t_coupe)
    horizon = autre[0] if autre else float("inf")
    fautes = []
    if not any(t_coupe - MARGE_TOPICS_S <= t <= limite and f == "stop" for t, f in r.audios):
        fautes.append("aucun « stop » envoyé au son")
    vu = _repos_avant(r, t_coupe, limite, horizon)
    if vu is None:
        if horizon <= limite + TENUE_REPOS_S and not fautes:
            return None, "séquence de repos « {} » avant que le repos soit vu".format(autre[1])
        fautes.append("pas au repos en {:g} s : {}".format(DELAI_COUPURE_S, _ecarts(r, min(limite, horizon - 1e-3))))
    if fautes:
        return False, " ; ".join(fautes)
    return True, "au repos {:.2f} s après la coupure".format(vu - t_coupe)


def b7_il_part_seul(eteint_au_demarrage, sortis_eteint, sortis_verrou, t_annonce, t_jeu, nom):
    """`sortis_*` : les bugs annoncés ou joués pendant la phase ; `t_annonce` / `t_jeu` : l'annonce et
    le départ de celui sorti une fois permis."""
    fautes = []
    if not eteint_au_demarrage:
        fautes.append("l'interrupteur n'est pas éteint au démarrage")
    if sortis_eteint:
        fautes.append("interrupteur éteint, il sort quand même : " + ", ".join(sortis_eteint))
    if sortis_verrou:
        fautes.append("sous le verrou « stop », il sort quand même : " + ", ".join(sortis_verrou))
    if t_jeu is None:
        fautes.append("permis, aucun bug n'est sorti")
    elif t_annonce is None:
        fautes.append("« {} » est sorti sans annonce".format(nom))
    elif not ANNONCE_MIN_S <= t_jeu - t_annonce <= ANNONCE_MAX_S:
        fautes.append("annoncé {:.1f} s avant au lieu de 2 s".format(t_jeu - t_annonce))
    if fautes:
        return False, " ; ".join(fautes)
    return True, "rien éteint ni sous « stop » ; « {} » seul, annoncé {:.1f} s avant".format(nom, t_jeu - t_annonce)
