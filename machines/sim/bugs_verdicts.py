"""Verdicts B1 à B10 et R1 à R6 de l'épreuve `bugs` de la fumée (étude docs/etudes/etude-bugs-theatraux.md
§8, étage 1, et §11.6, les roues) : Python PUR, sans ROS, testé par packages/didier_core/test/unit/test_bugs_verdicts.py. Le
pilote (validate-bugs.sh) joue chaque bug dans la sim, note ce qu'il observe dans un `Releve`, et
demande ici ce que ça vaut.

Un verdict est (bon, détail) : `True` vert, `False` rouge, `None` = NON JUGEABLE, parce que le
sélecteur a lancé une séquence de repos par-dessus la mesure. Un None n'est jamais un vert : le
pilote rejoue, puis déclare le banc faux. Rien d'observé après l'arrivée de cette séquence ne
compte : elle pourrait ramener au repos un corps que le bug avait laissé de travers. Un verdict de
roues sans mesure (positions, vitesses ou consignes absentes, trouées ou non finies) rend aussi None,
jamais un vert ; une consigne non finie (NaN) envoyée aux moteurs est un rouge (T305).

Les roues se jugent sur DEUX choses : la consigne finale envoyée aux moteurs (`cmd_vel`) et la
vitesse vraie, dérivée des positions de la vérité terrain (pas du `twist` de gz, moyenné sur une
demi-seconde : il mentirait sur « à zéro en moins de 0,5 s »).

Unités : secondes (horloge monotone du pilote), degrés, mètres, rad/s.
"""
import math
from collections import Counter

ARTICULATIONS = ("neck", "left_arm", "right_arm")
# Repos des servos en sim : consigne 50 sur 0..99 entre -90° et +90° (servos_sim_node).
REPOS_DEG = 0.9
TOL_REPOS_DEG = 3.0
MOUVEMENT_MIN_DEG = 10.0
SON_MAX_S = 4.0
DANSE_SON_MAX_S = 43.0         # une danse (type "danse") se joue sur une chanson
TOL_DUREE_S = 1.0
# Roues (§11.6). L'essieu est 10 cm devant base_link (URDF, corps_sur x_essieu) : un pivot fait
# décrire à base_link un cercle de 20 cm de diamètre, « il ne s'éloigne pas » se mesure à l'essieu.
X_ESSIEU_M = 0.10
EXCURSION_MIN_DEG = 20.0
DERIVE_MAX_M = 0.15
CAP_FINAL_MAX_DEG = 20.0
V_ROUE_1RADS = 0.29            # consigne de roue pour 1 rad/s (essieu de 0,58 m)
GLISSEMENT_MAX = 0.10          # le corps simulé tourne de 6 à 8 % de moins que sa consigne (mesuré le 26/12)
TOL_CAP_DEG = 3.0             # « aucune rotation »
V_NULLE_MS, W_NULLE_RADS = 0.03, 0.05     # = bug.immobile_* des réglages
VX_PIVOT_MAX_MS = 0.08        # en pivot, avance tolérée (= bug.avance_max_ms)
W_PIVOT_RADS = 0.2            # il pivote vraiment (les fichiers consignent 0,69 rad/s au moins)
ROULE_MS = 0.1                # sur sa route
ARRET_ROUTE_S = 1.0           # B8 : en route, à zéro en moins de 1 s
COUPURE_ROUES_S = 0.5         # B6, R4, R5 : roues à zéro
REPRISE_MAX_S = 45.0          # repart seul : reprise tirée entre 10 et 40 s, et sa marge
TOL_CONSIGNE_S = 0.5          # B9 : la consigne part à l'heure
VITESSE_BASE_NS = 100_000_000  # base de temps (0,1 s de sim) d'une vitesse dérivée
STOP_AVANT_PILOTE_S = 1.5     # bug.STOP_AVANT_S et sa marge : avant de lancer, après un ordre
TROU_MAX_S = 0.5              # positions ou vitesses : un trou plus long, au bord ou dedans = pas mesuré
CONSIGNE_MUETTE_MAX_S = 1.0   # cmd_vel : une consigne tient 0,4 s de sim avant les zéros du deadman (0,52 s
                              # au plus relevé sur 14 fumées) ; plus longtemps sans rien = pas mesuré
DELAI_REPOS_FIN_S = 1.5       # B5 : après la fin, le temps de ramener les bras
DELAI_COUPURE_S = 1.0         # B6 : « tout revient au repos en moins de 1 s »
TENUE_REPOS_S = 0.3           # au repos = y rester : un cou qui ne fait que passer au centre ne compte pas
ANNONCE_MIN_S, ANNONCE_MAX_S = 1.5, 3.0   # annonce « 2 s avant » (bug.annonce_s), tick et transport compris
AU_REPOS = ("default", "stop")   # visage et rubans : « stop » y ramène l'entrée default
MARGE_TOPICS_S = 0.2          # deux topics n'ont pas d'ordre garanti
# B7 : ce que le sélecteur annonce quand il prend une initiative ; « rien » et « regarder » n'en sont pas.
INITIATIVES = ("accueil", "spontanee", "approcher", "aller_voir", "lubie", "bug")
# Écoute impro éteinte : l'ennui est plein en 10 s, deux expressions sont à 8 s au moins. En 60 s il en
# sortirait plusieurs, et la route fait passer des objets à lubie (12 m à 0,2 m/s) ; 20 s n'en laissaient qu'une.
ECOUTE_ETEINTE_S = 60.0


class Releve:
    """Ce qui a été observé, en listes d'événements datés (ordre d'arrivée)."""

    def __init__(self):
        self.etats = []       # (t, nom)            animation_state
        self.joints = []      # (t, {articulation: degrés})
        self.faces = []       # (t, nom)
        self.lumieres = []    # (t, nom)            robot_lights
        self.audios = []      # (t, fichier|"stop")  ordres sur `audio`
        self.cmd = []         # (t, v, w)           cmd_vel : la consigne finale, envoyée aux moteurs
        self.demande = []     # (t, v, w)           cmd_vel_anim : ce que la piste roues demande
        self.poses = []       # (t, x, y, cap)      ground_truth/odom (base_link)
        self.temps_sim = []   # (t, s de sim)       horloge de la sim, prise sur les positions
        self.vitesses = []    # (t, vx, w)          dérivées des positions (vitesse_entre)
        self.consignes = []   # (t, id du bug)      chat_prompt
        self.prompts = []     # (t, direction)      chat_prompt : tous, consignes de bug comprises
        self.gestes = []      # (t, ordre)          jeu/chat_move
        self.intentions = []  # (t, intention)      jeu/intention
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


def b2_il_fait_du_bruit(r, attendus, durees, debut, fin, danse=False):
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
    if affilee > (DANSE_SON_MAX_S if danse else SON_MAX_S):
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


def vitesse_entre(avant, apres, dt_s):
    """(vx, w) entre deux positions (x, y, cap°) séparées de `dt_s` secondes de SIM : vx dans l'axe du
    corps (m/s), w en rad/s. En pivot, base_link glisse de côté (essieu devant lui) : vx reste nul."""
    cap = math.radians(apres[2])
    vx = ((apres[0] - avant[0]) * math.cos(cap) + (apres[1] - avant[1]) * math.sin(cap)) / dt_s
    return vx, math.radians((apres[2] - avant[2] + 180.0) % 360.0 - 180.0) / dt_s


def vitesse_derivee(traces, t_ns, pose):
    """Ajoute `pose` (x, y, cap°), datée `t_ns` de SIM, et rend son (vx, w) sur VITESSE_BASE_NS ; None tant
    que la base manque. Temps ENTIERS : en secondes flottantes, 0,1 s tombait souvent juste sous la base et
    16 positions sur 20 étaient perdues, selon l'heure de la sim (T205)."""
    traces.append((t_ns, pose))
    while len(traces) > 2 and traces[1][0] <= t_ns - VITESSE_BASE_NS:
        traces.pop(0)
    dt = t_ns - traces[0][0]
    return vitesse_entre(traces[0][1], pose, dt * 1e-9) if dt >= VITESSE_BASE_NS else None


def cap_deplie(poses):
    """Cap cumulé (°) depuis la première position, tours compris."""
    cumul, sortie = 0.0, []
    for i, p in enumerate(poses):
        if i:
            cumul += (p[3] - poses[i - 1][3] + 180.0) % 360.0 - 180.0
        sortie.append(cumul)
    return sortie


def _essieu(pose):
    cap = math.radians(pose[3])
    return pose[1] + X_ESSIEU_M * math.cos(cap), pose[2] + X_ESSIEU_M * math.sin(cap)


def derive_essieu(poses):
    """Plus grand éloignement (m) de l'essieu depuis la première position."""
    x0, y0 = _essieu(poses[0])
    return max(math.hypot(x - x0, y - y0) for x, y in map(_essieu, poses))


def _entre(evenements, depuis, jusqu):
    return [e for e in evenements if depuis <= e[0] <= jusqu]


def _finie(evenement):
    return all(math.isfinite(x) for x in evenement[1:])


def _troue(instants, trou_max_s):
    return any(b - a > trou_max_s for a, b in zip(instants, instants[1:]))


def _couverts(evenements, depuis, jusqu):
    """Événements de [depuis, jusqu], ou None si rien n'est mesuré : moins de trois, un trou de plus de
    TROU_MAX_S (bords compris), ou une valeur non finie."""
    vus = _entre(evenements, depuis, jusqu)
    if len(vus) < 3 or _troue([depuis] + [e[0] for e in vus] + [jusqu], TROU_MAX_S) or not all(map(_finie, vus)):
        return None
    return vus


def _mesure(r, depuis, jusqu):
    """Positions de [depuis, jusqu], ou None : rien n'est mesuré."""
    return _couverts(r.poses, depuis, jusqu)


# Écrits à l'envers (« pas nulle », « pas arrêté ») : un NaN, faux à toute comparaison, n'est jamais un zéro.
def _non_nulle(cmd):
    return not (abs(cmd[1]) <= 1e-6 and abs(cmd[2]) <= 1e-6)


def _bouge_encore(vitesse):
    return not (abs(vitesse[1]) <= V_NULLE_MS and abs(vitesse[2]) <= W_NULLE_RADS)


def _pivote_a(r, t):
    """Il tournait, mesuré, à l'instant d'un ordre."""
    return any(abs(w) >= W_PIVOT_RADS for _, _, w in _entre(r.vitesses, t - 0.3, t + 0.05))


RIEN = "rien mesuré (positions de la vérité terrain absentes, trouées ou non finies)"
CONSIGNE_MUETTE = "consigne aux moteurs non mesurée (cmd_vel absent, ou muet plus de {:g} s)".format(CONSIGNE_MUETTE_MAX_S)


def rythme(r, debut, fin):
    """Secondes de sim par seconde vraie pendant le bug (1 sans mesure). Le bug se joue à l'heure vraie :
    dans une sim à 85 %, un tour complet ne fait que 306°."""
    temps = _entre(r.temps_sim, debut, fin)
    if len(temps) < 2 or temps[-1][0] - temps[0][0] < 1.0:
        return 1.0
    return min(1.0, max(0.5, (temps[-1][1] - temps[0][1]) / (temps[-1][0] - temps[0][0])))


def rotation_nette(sequence):
    """Degrés commandés par la piste `wheels`, retours déduits : 0 pour un bug qui revient, 360 pour un tour."""
    duree = sequence["duration"] / 1000.0
    images = sequence["wheels"]
    return sum((d - g) / V_ROUE_1RADS / 2 * (images[i + 1][0] - t) * duree * 180 / math.pi
               for i, (t, (g, d)) in enumerate(images[:-1]))


def b4_les_roues_jouent(r, debut, fin, nette_deg=0.0):
    """`nette_deg` : la rotation nette écrite. Sans retour, le glissement ne se compense pas : 10 % en sont admis."""
    limite = fin + DELAI_REPOS_FIN_S
    poses = _mesure(r, debut, limite)
    a_la_fin = _couverts(r.vitesses, fin + 0.5, limite)
    if poses is None or a_la_fin is None:
        return None, RIEN
    caps = cap_deplie(poses)
    excursion = max(abs(c) for c in caps)
    derive = derive_essieu(poses)
    allure = rythme(r, debut, fin)
    final = _ecart_cap(caps[-1] / allure, 0.0)     # le cap qu'il aurait à l'heure vraie
    cap_max = max(CAP_FINAL_MAX_DEG, GLISSEMENT_MAX * abs(nette_deg))
    encore = [v for v in a_la_fin if _bouge_encore(v)]
    detail = ("tourne de {:.0f}° (au moins {:g}), essieu à {:.3f} m au plus ({:g}), finit à {:.1f}° de son cap "
              "({:g}, sim à {:.0%}), {}").format(excursion, EXCURSION_MIN_DEG, derive, DERIVE_MAX_M, final, cap_max, allure,
                                   "bouge encore à la fin : vx {:.2f} m/s, {:.2f} rad/s".format(
                                       encore[-1][1], encore[-1][2]) if encore else "à l'arrêt à la fin")
    bon = (excursion >= EXCURSION_MIN_DEG and derive <= DERIVE_MAX_M and final <= cap_max
           and not encore)
    return bon, detail


def pivots(sequence):
    """[(début_s, fin_s)] des pivots d'un seul tenant et de même sens de la piste `wheels`."""
    duree = sequence["duration"] / 1000.0
    images = sequence["wheels"]
    plages = []
    for i, (t, (gauche, _)) in enumerate(images):
        if not gauche:
            continue
        a, b = t * duree, (images[i + 1][0] if i + 1 < len(images) else 1) * duree
        if plages and a - plages[-1][1] < 1e-3 and plages[-1][2] == (gauche > 0):
            plages[-1][1] = b
        else:
            plages.append([a, b, gauche > 0])
    return [(a, b) for a, b, _ in plages]


def instant_pivot(sequence, min_s=0.5):
    """(instant_s, fin_s) au milieu du premier pivot assez long pour y couper : calculé du fichier."""
    plages = pivots(sequence)
    a, b = next((p for p in plages if p[1] - p[0] >= min_s), max(plages, key=lambda p: p[1] - p[0]))
    return (a + b) / 2.0, b


def reste_a_pivoter(sequence, depuis_s):
    """Secondes de pivot encore écrites après `depuis_s`."""
    return sum(b - max(a, depuis_s) for a, b in pivots(sequence) if b > depuis_s)


def _consigne_muette(r, depuis, jusqu):
    """Vrai si cmd_vel ne dit pas ce qui valait aux moteurs sur TOUT [depuis, jusqu] : rien avant, ou un trou."""
    avant = [c[0] for c in r.cmd if c[0] <= depuis][-1:]
    return not avant or _troue(avant + [c[0] for c in r.cmd if depuis < c[0] <= jusqu] + [jusqu], CONSIGNE_MUETTE_MAX_S)


def roues_a_zero(r, depuis, jusqu, delai_s):
    """(bon, détail) : à partir de depuis + delai_s et jusqu'à `jusqu`, ni consigne aux moteurs, ni
    vitesse vraie, ni changement de cap. La consigne qui vaut à l'échéance est la dernière envoyée avant
    elle : un zéro arrivé plus tard ne l'efface pas (T305)."""
    limite = depuis + delai_s
    poses = _mesure(r, limite, jusqu)
    vitesses = _couverts(r.vitesses, limite, jusqu)
    if poses is None or vitesses is None:
        return None, RIEN
    fautes = []
    a_l_echeance = [c for c in r.cmd if c[0] <= limite][-1:]
    tenues = a_l_echeance + [c for c in r.cmd if limite < c[0] <= jusqu]
    consignes = [c for c in tenues if _non_nulle(c)]
    if consignes:
        t, v, w = consignes[-1]
        fautes.append("{} consigne(s) non nulle(s) aux moteurs, dernière à +{:.2f} s ({:.2f} m/s, {:.2f} rad/s)".format(
            len(consignes), t - depuis, v, w))
    bouge = [v for v in vitesses if _bouge_encore(v)]
    if bouge:
        t, vx, w = bouge[-1]
        fautes.append("bouge encore à +{:.2f} s (vx {:.2f} m/s, {:.2f} rad/s)".format(t - depuis, vx, w))
    cap = max(abs(c) for c in cap_deplie(poses))
    if cap > TOL_CAP_DEG:
        fautes.append("cap changé de {:.1f}°".format(cap))
    if fautes:
        return False, " ; ".join(fautes)
    if _consigne_muette(r, limite, jusqu):
        return None, CONSIGNE_MUETTE
    return True, "roues à zéro et immobile de +{:g} s à +{:.1f} s (cap {:.1f}°)".format(delai_s, jusqu - depuis, cap)


def roues_pivotent(r, depuis, jusqu):
    """R1, R2 : la consigne et la vitesse vraie sont des pivots purs, et il a vraiment tourné."""
    cmd = _entre(r.cmd, depuis, jusqu)
    vitesses = _couverts(r.vitesses, depuis, jusqu)
    if _mesure(r, depuis, jusqu) is None or vitesses is None:
        return None, RIEN
    if not cmd:
        return None, CONSIGNE_MUETTE
    if not all(map(_finie, cmd)):
        return False, "consigne non finie (NaN ou infinie) aux moteurs"
    avance = max(abs(c[1]) for c in cmd)
    tourne_cmd = max(abs(c[2]) for c in cmd)
    vx = max(abs(v[1]) for v in vitesses)
    w = max(abs(v[2]) for v in vitesses)
    detail = "consigne : {:.2f} m/s et {:.2f} rad/s au plus ; vrai : vx {:.2f} m/s, {:.2f} rad/s".format(
        avance, tourne_cmd, vx, w)
    if avance <= 1e-6 and vx <= VX_PIVOT_MAX_MS and _consigne_muette(r, depuis, jusqu):
        return None, CONSIGNE_MUETTE     # une avance VUE reste un rouge ; « jamais d'avance » exige d'avoir écouté
    return avance <= 1e-6 and tourne_cmd > W_NULLE_RADS and vx <= VX_PIVOT_MAX_MS and w >= W_PIVOT_RADS, detail


def r3_geste(r, nom, t0, duree_s, premier_pivot_s):
    """Bug lancé pendant un geste : le geste est abandonné, il s'arrête, PUIS pivote sur place (le pilote
    de route se tait après un geste, comme route éteinte), et reste immobile à la fin."""
    if not any(vx >= V_NULLE_MS for _, vx, _ in _entre(r.vitesses, t0 - 1.0, t0)):
        return None, "le geste ne roulait pas quand le bug a été lancé"
    debut, fin = fenetre(r, nom, t0)
    if debut is None:
        return None, "le bug n'a pas été vu en scène"
    if fin is None or fin - debut < duree_s - TOL_DUREE_S:
        return False, "coupé avant sa fin ({:g} s)".format(duree_s)
    pivot = debut + premier_pivot_s
    zero = roues_a_zero(r, pivot - 0.35, pivot - 0.1, 0.0)     # 0,1 s de marge : deux topics, deux horloges
    tourne = roues_pivotent(r, pivot, fin)
    apres = roues_a_zero(r, fin, fin + ARRET_ROUTE_S, 0.0)
    for titre, (bon, detail) in (("avant le pivot", zero), ("pendant", tourne), ("après", apres)):
        if bon is not True:
            return bon, "{} : {}".format(titre, detail)
    return True, "arrêté avant le premier pivot, puis {}".format(tourne[1])


def r_coupe_en_pivot(r, t_coupe, jusqu):
    """R4, R5 : Route OFF ou curseur à 0 en plein pivot."""
    if _mesure(r, t_coupe, jusqu) is None:
        return None, RIEN
    if not _pivote_a(r, t_coupe):
        return False, "il ne pivotait pas à l'instant de l'ordre"
    return roues_a_zero(r, t_coupe, jusqu, COUPURE_ROUES_S)


def r6_sous_stop(r, nom, t0, jusqu):
    """Bug lancé de la page sous un STOP de David : aucune rotation."""
    if fenetre(r, nom, t0)[0] is None:
        return None, "le bug n'a pas été vu : rien ne dit qu'il a été lancé"
    return roues_a_zero(r, t0, jusqu, 0.0)


def b8_il_pile(r, nom, t_ordre, premier_pivot_s):
    """En route : à zéro en moins de 1 s et avant le premier pivot, il pivote, puis repart seul.
    `t_ordre` : le bug lancé de la page, ou la halte demandée par le sélecteur."""
    if not any(vx >= ROULE_MS for _, vx, _ in _entre(r.vitesses, t_ordre - 1.0, t_ordre)):
        return None, "il ne roulait pas avant le bug"
    debut, fin = fenetre(r, nom, t_ordre)
    if debut is None or fin is None:
        return False, "le bug n'a pas été vu en entier"
    zero = next((t for t, vx, w in _entre(r.vitesses, t_ordre, fin)
                 if not _bouge_encore((t, vx, w))), None)
    if zero is None:
        return False, "jamais à l'arrêt pendant le bug"
    fautes = []
    if zero - t_ordre > ARRET_ROUTE_S:
        fautes.append("à zéro après {:.2f} s".format(zero - t_ordre))
    if zero > debut + premier_pivot_s:
        fautes.append("à zéro {:.2f} s après le premier pivot écrit".format(zero - debut - premier_pivot_s))
    poses, vitesses = _mesure(r, zero, fin), _couverts(r.vitesses, zero, fin)
    if poses is None or vitesses is None:
        return None, RIEN
    excursion = max(abs(c) for c in cap_deplie(poses))
    w = max(abs(v[2]) for v in vitesses)
    if excursion < EXCURSION_MIN_DEG or w < W_PIVOT_RADS:
        fautes.append("ne pivote pas vraiment : {:.0f}°, {:.2f} rad/s".format(excursion, w))
    repart = next((t for t, vx, _ in r.vitesses if t > fin and vx >= ROULE_MS), None)
    if repart is None or repart - fin > REPRISE_MAX_S:
        fautes.append("ne repart pas seul dans les {:g} s".format(REPRISE_MAX_S))
    if fautes:
        return False, " ; ".join(fautes)
    return True, "à zéro en {:.2f} s, tourne de {:.0f}°, repart seul {:.0f} s après la fin".format(
        zero - t_ordre, excursion, repart - fin)


def b9_il_en_parle(r, nom, t0, direction_ms, avance_s, duree_s):
    """La consigne du bug arrive à la bouche (le message, pas la phrase), une fois, à l'heure.
    Un bug sans consigne écrite n'en envoie aucune."""
    debut = fenetre(r, nom, t0)[0]
    if debut is None:
        return False, "il n'a pas démarré"
    recues = [t for t, id_ in _entre(r.consignes, t0, debut + duree_s + DELAI_REPOS_FIN_S) if id_ == nom]
    if direction_ms is None:
        return not recues, "pas de consigne écrite, {} envoyée(s)".format(len(recues))
    voulu = max(0.0, direction_ms / 1000.0 - avance_s)
    if len(recues) != 1:
        return False, "{} consigne(s) reçue(s) au lieu d'une".format(len(recues))
    ecart = recues[0] - debut - voulu
    return abs(ecart) <= TOL_CONSIGNE_S, "consigne à {:.2f} s du départ, attendue à {:.2f} s".format(
        recues[0] - debut, voulu)


def b10_il_ne_force_pas(r, nom, t0, duree_s):
    """Obstacle dans le cercle de pivot : la piste demande, les moteurs ne reçoivent rien, le bug va
    au bout."""
    debut, fin = fenetre(r, nom, t0)
    if debut is None or fin is None:
        return False, "le bug n'a pas été vu en entier"
    if not any(_finie(d) and _non_nulle(d) for d in _entre(r.demande, debut, fin)):
        return None, "la piste roues n'a rien demandé (cmd_vel_anim muet) : rien n'est prouvé"
    bon, detail = roues_a_zero(r, debut, fin, 0.0)
    if bon and abs((fin - debut) - duree_s) > TOL_DUREE_S:
        return False, "coupé à {:.1f} s au lieu de {:g} s".format(fin - debut, duree_s)
    return bon, detail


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
    """Coupé par un « stop » en plein pivot : roues à zéro en 0,5 s, le reste au repos en 1 s. Le son : seul l'ORDRE « stop » est vu. Sans carte son (sim de la fumée) le lecteur meurt aussitôt
    et audio_node n'a rien à arrêter : l'extinction entendue reste à juger à l'oreille."""
    debut, fin = fenetre(r, nom, t0)
    if debut is None:
        return False, "il n'a pas démarré"
    if fin is not None and fin < t_coupe:
        autre = parasite(r, nom, t0)
        if autre and autre[0] <= t_coupe:
            return None, "remplacé par « {} » avant la coupure".format(autre[1])
        return False, "fini avant la coupure"
    if _mesure(r, t_coupe, t_coupe + DELAI_COUPURE_S) is None:
        return None, RIEN
    limite = t_coupe + DELAI_COUPURE_S
    autre = parasite(r, nom, t_coupe)
    horizon = autre[0] if autre else float("inf")
    fautes = []
    bon, roues = True, "roues à zéro"
    if not _pivote_a(r, t_coupe):
        fautes.append("il ne pivotait pas à l'instant du « stop »")
    else:
        bon, roues = roues_a_zero(r, t_coupe, limite, COUPURE_ROUES_S)
        if bon is False:
            fautes.append("roues : " + roues)
    if not any(t_coupe - MARGE_TOPICS_S <= t <= limite and f == "stop" for t, f in r.audios):
        fautes.append("aucun « stop » envoyé au son")
    vu = _repos_avant(r, t_coupe, limite, horizon)
    if vu is None:
        if horizon <= limite + TENUE_REPOS_S and not fautes:
            return None, "séquence de repos « {} » avant que le repos soit vu".format(autre[1])
        fautes.append("pas au repos en {:g} s : {}".format(DELAI_COUPURE_S, _ecarts(r, min(limite, horizon - 1e-3))))
    if fautes:
        return False, " ; ".join(fautes)
    if bon is None:
        return None, "roues : " + roues
    return True, "au repos {:.2f} s après la coupure ; {}".format(vu - t_coupe, roues)


def initiatives(r, depuis, jusqu):
    """Tout ce que Didier a pris sur lui dans la fenêtre : séquence, intention, geste, parole spontanée."""
    vues = ["séquence " + n for _, n in _entre(r.etats, depuis, jusqu) if n]
    vues += ["intention {} {}".format(i["action"], i.get("cible") or "").strip()
             for _, i in _entre(r.intentions, depuis, jusqu) if i.get("action") in INITIATIVES]
    vues += ["geste " + str(g.get("cmd")) for _, g in _entre(r.gestes, depuis, jusqu)
             if g.get("origine") == "didier"]
    vues += ["parole spontanée"] * len(_entre(r.prompts, depuis, jusqu))
    return sorted(set(vues))


def b7_eteinte_en_pivot(r, nom, t0, t_off, jusqu):
    """« off » de l'impro en plein pivot du bug sorti seul à partir de t0 : roues à zéro comme à B6, bug
    fini, puis ni reprise ni initiative jusqu'à `jusqu`."""
    debut, fin = fenetre(r, nom, t0)
    if debut is None:
        return False, "« off » : aucun second bug à couper"
    bon, detail = r_coupe_en_pivot(r, t_off, jusqu)
    if bon is None:
        return None, detail
    fautes = [] if bon else [detail]
    if fin is None or fin - t_off > DELAI_COUPURE_S:
        fautes.append("le bug continue plus de {:g} s".format(DELAI_COUPURE_S))
    apres = initiatives(r, t_off + DELAI_COUPURE_S, jusqu)
    if apres:
        fautes.append("puis il en prend encore : " + ", ".join(apres))
    if fautes:
        return False, "« off » en plein pivot : " + " ; ".join(fautes)
    return True, "« off » en plein pivot : {}, aucune initiative ensuite".format(detail)


def b7_il_part_seul(eteint_au_demarrage, sortis_eteint, sortis_verrou, t_annonce, t_halte, nom, arrivee=False):
    """`sortis_eteint` : les initiatives prises impro éteinte ; `sortis_verrou` : les bugs annoncés ou joués
    sous « stop » (les expressions y restent permises) ; `t_annonce` / `t_halte` : l'annonce de
    celui sorti une fois permis, et la halte qui l'arrête en route (`nom` : celui joué, ou None).
    `arrivee` : une manœuvre finie l'avait déjà arrêté quand il est parti, sans halte à demander : non jugeable."""
    fautes = []
    if not eteint_au_demarrage:
        fautes.append("l'interrupteur n'est pas éteint au démarrage")
    if sortis_eteint:
        fautes.append("interrupteur éteint, il sort quand même : " + ", ".join(sortis_eteint))
    if sortis_verrou:
        fautes.append("sous le verrou « stop », il sort quand même : " + ", ".join(sortis_verrou))
    if nom is None:
        fautes.append("permis, aucun bug n'est sorti")
    elif t_annonce is None:
        fautes.append("« {} » est sorti sans annonce".format(nom))
    elif t_halte is None and not arrivee:
        fautes.append("« {} » est parti sans halte de sa route".format(nom))
    elif t_halte is not None and not ANNONCE_MIN_S <= t_halte - t_annonce <= ANNONCE_MAX_S:
        fautes.append("annoncé {:.1f} s avant au lieu de 2 s".format(t_halte - t_annonce))
    if fautes:
        return False, " ; ".join(fautes)
    if t_halte is None:
        return None, "« {} » est parti après une manœuvre finie, sans halte à juger".format(nom)
    return True, "rien éteint ni sous « stop » ; « {} » seul, annoncé {:.1f} s avant".format(nom, t_halte - t_annonce)
