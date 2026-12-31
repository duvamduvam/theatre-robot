"""Verdicts B1 à B10 et R1 à R6 de l'épreuve `bugs` de la fumée (machines/sim/bugs_verdicts.py, lots B2 bis
et B5e), sans ROS : cas vert, cas rouge et limite, mesures écrites à la main.

Le bug d'essai `essai` dure 4 s, de t = 10 à t = 14 ; il joue un son de 1 s à t = 10,5 et pivote de 10,8 à 11,8
(1 rad/s, donc 57°) puis revient de 12,0 à 13,0.
"""
import json
import math
import sys
from pathlib import Path

import pytest

SIM = Path(__file__).resolve().parents[4] / "machines" / "sim"
sys.path.insert(0, str(SIM))

import bugs_verdicts as v  # noqa: E402

REPOS = {"neck": 0.9, "left_arm": 0.9, "right_arm": 0.9}
PARTI = {"neck": 30.0, "left_arm": 0.9, "right_arm": -82.0}


def mouvement(profil, debut=9.0, fin=17.0, pas=0.05):
    """(poses, vitesses, consignes) à 20 Hz d'un robot qui suit `profil(t) -> (vx, w)` : pivot autour de
    l'essieu, 10 cm devant base_link."""
    poses, vitesses, cmd = [], [], []
    x, y, cap = 1.0, 2.0, 0.0                     # l'essieu ; cap en radians
    for i in range(int(round((fin - debut) / pas)) + 1):
        t = round(debut + i * pas, 3)
        vx, w = profil(t)
        poses.append((t, x - 0.1 * math.cos(cap), y - 0.1 * math.sin(cap), (math.degrees(cap) + 180) % 360 - 180))
        vitesses.append((t, vx, w))
        cmd.append((t, vx, w))
        cap += w * pas
        x, y = x + vx * pas * math.cos(cap), y + vx * pas * math.sin(cap)
    return poses, vitesses, cmd


def aller_retour(t):
    return (0.0, 1.0) if 10.8 <= t < 11.8 else (0.0, -1.0) if 12.0 <= t < 13.0 else (0.0, 0.0)


def avec(r, profil):
    r.poses, r.vitesses, r.cmd = mouvement(profil)
    r.demande = list(r.cmd)
    return r


def releve(retour=14.3, fin=14.0, son_lance=True, corps=PARTI, profil=aller_retour):
    """Un bug réussi : corps parti de 10,2 jusqu'à `retour`, visage et rubans à l'alerte jusqu'à la fin."""
    r = v.Releve()
    r.etats = [(5.0, ""), (10.0, "essai"), (fin, "")]
    pas = [9.0 + i * 0.05 for i in range(160)]                      # 9 s à 17 s, à 20 Hz
    r.joints = [(t, dict(corps) if 10.2 <= t < retour else dict(REPOS)) for t in pas]
    r.faces = [(9.0, "stop"), (10.1, "warning"), (fin, "stop")]
    r.lumieres = [(9.0, "stop"), (10.1, "color cycle"), (fin, "stop")]
    r.audios = [(10.5, "a.wav")]
    r.charges = [(10.52, "a.wav")] if son_lance else []
    return avec(r, profil)


def test_b1_vert_et_rouge():
    assert v.b1_il_bouge(releve(), 10.0, 14.0)[0] is True
    # 8° de cou seulement : sous les 10°.
    peu = releve(corps={"neck": 8.9, "left_arm": 0.9, "right_arm": 0.9})
    assert v.b1_il_bouge(peu, 10.0, 14.0)[0] is False


def test_b2_vert():
    bon, detail = v.b2_il_fait_du_bruit(releve(), ["a.wav"], {"a.wav": 1.0}, 10.0, 14.0)
    assert bon is True, detail


@pytest.mark.parametrize("attendus, durees, motif", [
    (["a.wav", "a.wav"], {"a.wav": 1.0}, "a.wav lancé 1 fois sur 2"),   # le 2e « bzzt » avalé
    (["a.wav"], {"a.wav": 4.5}, "4.5 s de son d'affilée"),
    (["a.wav", "b.wav"], {"a.wav": 1.0, "b.wav": 1.0}, "b.wav ordonné 0 fois sur 1"),
    (["a.wav"], {}, "durée illisible"),
    ([], {}, "aucun son dans le fichier"),
])
def test_b2_rouge(attendus, durees, motif):
    bon, detail = v.b2_il_fait_du_bruit(releve(), attendus, durees, 10.0, 14.0)
    assert bon is False and motif in detail


@pytest.mark.parametrize("duree,bon", [(43.0, True), (43.2, False)])
def test_b2_une_danse_a_droit_a_sa_chanson(duree, bon):
    assert v.b2_il_fait_du_bruit(releve(), ["a.wav"], {"a.wav": duree}, 10.0, 14.0, danse=True)[0] is bon


def test_b2_rouge_son_non_lance_ou_erreur():
    assert v.b2_il_fait_du_bruit(releve(son_lance=False), ["a.wav"], {"a.wav": 1.0}, 10.0, 14.0)[0] is False
    r = releve()
    r.erreurs = [(10.52, "audio_node AudioManager play_sound: ERROR audio a.wav don't exist")]
    bon, detail = v.b2_il_fait_du_bruit(r, ["a.wav"], {"a.wav": 1.0}, 10.0, 14.0)
    assert bon is False and "don't exist" in detail


def test_son_d_affilee_de_deux_sons_qui_se_touchent():
    assert v.plus_long_son([(0.0, 3.0), (2.5, 5.0), (6.0, 7.0)]) == 5.0


def test_b3_vert_et_rouge():
    assert v.b3_il_s_eclaire(releve(), 10.0, 14.0)[0] is True
    r = releve()
    r.lumieres = [(9.0, "stop"), (10.1, "default")]                  # visage seul : rouge
    bon, detail = v.b3_il_s_eclaire(r, 10.0, 14.0)
    assert bon is False and "rubans : rien" in detail


def tourne(angle_deg, retour_deg=None, derive_ms=0.0):
    """Profil : `angle_deg` en 1 s à partir de 10,5, puis `retour_deg` (défaut : autant en sens inverse)."""
    retour_deg = -angle_deg if retour_deg is None else retour_deg
    def profil(t):
        if 10.5 <= t < 11.5:
            return derive_ms, math.radians(angle_deg)
        if 12.0 <= t < 13.0:
            return 0.0, math.radians(retour_deg)
        return 0.0, 0.0
    return profil


def test_vitesse_entre_et_cap_deplie():
    vx, w = v.vitesse_entre((0.0, 0.0, 179.0), (0.0, 0.0, -179.0), 0.1)
    assert vx == 0.0 and w == pytest.approx(math.radians(20.0))
    assert v.vitesse_entre((0.0, 0.0, 90.0), (0.0, 0.03, 90.0), 0.1)[0] == pytest.approx(0.3)
    assert v.cap_deplie([(0, 0, 0, c) for c in (170.0, -170.0, -10.0, 110.0, -130.0)]) == [0.0, 20.0, 180.0, 300.0, 420.0]



@pytest.mark.parametrize("debut_s", [10, 70, 130, 200, 1030])
def test_chaque_position_donne_une_vitesse_quelle_que_soit_l_heure_de_la_sim(debut_s):
    """T205 : à 130 s de sim, 4 positions sur 20 seulement donnaient une vitesse (arrondi des secondes)."""
    traces = []
    rendues = [v.vitesse_derivee(traces, debut_s * 10**9 + i * 50_000_000, (0.01 * i, 0.0, 0.0)) for i in range(400)]
    assert rendues[:2] == [None, None]
    assert [r[0] for r in rendues[2:]] == pytest.approx([0.2] * 398)
    assert len(traces) == 3

def test_l_essieu_du_banc_est_celui_de_la_sim():
    conf = (SIM / "robot" / "corps_sur.yaml").read_text(encoding="utf-8")
    assert "x_essieu: {:.2f}".format(v.X_ESSIEU_M) in conf


def test_b4_vert_meme_en_demi_tour():
    """Un demi-tour autour de l'essieu écarte base_link de 20 cm : ce n'est pas s'éloigner."""
    r = releve(profil=tourne(180.0))
    bon, detail = v.b4_les_roues_jouent(r, 10.0, 14.0)
    assert bon is True, detail


def test_b4_un_tour_complet_finit_a_son_cap():
    assert v.b4_les_roues_jouent(releve(profil=tourne(180.0, 180.0)), 10.0, 14.0)[0] is True


@pytest.mark.parametrize("profil, motif", [
    (tourne(19.0), "tourne de 19°"),                       # sous les 20°
    (tourne(60.0, -39.0), "finit à 21.0°"),                # reste de travers
    (tourne(30.0, derive_ms=0.2), "essieu à 0.198 m"),     # il a avancé
    (lambda t: (0.0, 0.7) if t >= 10.5 else (0.0, 0.0), "bouge encore à la fin"),
])
def test_b4_rouge(profil, motif):
    bon, detail = v.b4_les_roues_jouent(releve(profil=profil), 10.0, 14.0)
    assert bon is False and motif in detail


def test_b4_limites():
    assert v.b4_les_roues_jouent(releve(profil=tourne(20.01)), 10.0, 14.0)[0] is True
    assert v.b4_les_roues_jouent(releve(profil=tourne(60.0, -40.01)), 10.0, 14.0)[0] is True
    assert v.b4_les_roues_jouent(releve(profil=tourne(30.0, derive_ms=0.149)), 10.0, 14.0)[0] is True


def test_b4_sans_mesure_n_est_jamais_vert():
    r = releve()
    r.poses = []
    assert v.b4_les_roues_jouent(r, 10.0, 14.0)[0] is None
    r = releve()
    r.poses = [p for p in r.poses if p[0] < 12.0]          # la vérité terrain s'arrête en route
    assert v.b4_les_roues_jouent(r, 10.0, 14.0)[0] is None


SEQUENCE = {"duration": 10000, "wheels": [[0.0, [0, 0]], [0.1, [0.2, -0.2]], [0.12, [0.2, -0.2]],
                                          [0.13, [0, 0]], [0.3, [-0.2, 0.2]], [0.4, [0, 0]]]}


def test_pivots_lus_du_fichier():
    assert v.pivots(SEQUENCE) == [(1.0, pytest.approx(1.3)), (3.0, 4.0)]
    assert v.instant_pivot(SEQUENCE) == (3.5, 4.0)                  # le premier d'au moins 0,5 s
    assert v.instant_pivot(SEQUENCE, 0.3)[0] == pytest.approx(1.15)
    assert v.instant_pivot(SEQUENCE, 5.0) == (3.5, 4.0)             # aucun assez long : le plus long
    assert v.reste_a_pivoter(SEQUENCE, 3.5) == pytest.approx(0.5)


def test_les_vrais_bugs_ont_un_instant_de_pivot():
    for f in sorted((SIM.parents[1] / "data/json/sequences/bugs-joues").glob("*.json")):
        sequence = json.loads(f.read_text(encoding="utf-8"))
        instant, fin = v.instant_pivot(sequence)
        assert any(a <= instant < b == fin for a, b in v.pivots(sequence)), f.name
        assert fin < sequence["duration"] / 1000.0


def test_roues_a_zero():
    immobile = releve(profil=lambda t: (0.0, 0.0))
    assert v.roues_a_zero(immobile, 10.0, 14.0, 0.5)[0] is True
    bon, detail = v.roues_a_zero(releve(), 10.0, 14.0, 0.5)
    assert bon is False and "aux moteurs" in detail and "bouge encore" in detail and "cap changé" in detail
    # Une consigne aux moteurs sans mouvement reste un rouge ; un mouvement sans consigne aussi.
    r = releve(profil=lambda t: (0.0, 0.0))
    r.cmd = [(11.0, 0.0, 0.2)]
    assert "aux moteurs" in v.roues_a_zero(r, 10.0, 14.0, 0.5)[1]
    r.cmd = [(10.2, 0.0, 0.2)]                              # la dernière envoyée reste celle-là
    assert v.roues_a_zero(r, 10.0, 14.0, 0.5)[0] is False
    r = releve()
    r.cmd = []
    assert v.roues_a_zero(r, 10.0, 14.0, 0.5)[0] is False
    r.poses = r.vitesses = []
    assert v.roues_a_zero(r, 10.0, 14.0, 0.5)[0] is None


def test_roues_pivotent():
    r = releve()
    assert v.roues_pivotent(r, 10.8, 13.0)[0] is True
    assert v.roues_pivotent(releve(profil=tourne(30.0, derive_ms=0.2)), 10.0, 14.0)[0] is False   # il avance
    assert v.roues_pivotent(releve(profil=lambda t: (0.0, 0.0)), 10.0, 14.0)[0] is False
    assert v.roues_pivotent(releve(profil=lambda t: (0.0, 0.19)), 10.0, 14.0)[0] is False         # sous 0,2 rad/s
    r.cmd = []
    assert v.roues_pivotent(r, 10.0, 14.0)[0] is None


NAN = float("nan")


def immobile():
    return releve(profil=lambda t: (0.0, 0.0))


@pytest.mark.parametrize("cmd", [(11.0, NAN, 0.0), (11.0, 0.0, NAN), (11.0, float("inf"), 0.0)])
def test_roues_a_zero_consigne_non_finie_rouge(cmd):
    """T305 (revue Astra 8.6) : NaN > seuil est faux, une consigne NaN passait pour nulle."""
    r = immobile()
    r.cmd = sorted(r.cmd + [cmd])
    bon, detail = v.roues_a_zero(r, 10.0, 14.0, 0.5)
    assert bon is False and detail.startswith("1 consigne(s)")
    r = releve()
    r.cmd = sorted(r.cmd + [cmd])
    assert v.roues_pivotent(r, 10.8, 13.0)[0] is False


def test_mesure_non_finie_jamais_verte():
    r = immobile()
    r.vitesses = [(t, NAN, NAN) for t, _, _ in r.vitesses]
    assert v.roues_a_zero(r, 10.0, 14.0, 0.5) == (None, v.RIEN)
    r = immobile()
    r.poses[60] = (r.poses[60][0], NAN, 0.0, 0.0)
    assert v.roues_a_zero(r, 10.0, 14.0, 0.5) == (None, v.RIEN)
    r = releve()
    r.vitesses = [(t, NAN, NAN) if t > 14.0 else (t, vx, w) for t, vx, w in r.vitesses]
    assert v.b4_les_roues_jouent(r, 10.0, 14.0) == (None, v.RIEN)
    r = en_route()
    r.vitesses = [(t, NAN, NAN) if 10.0 <= t <= 14.0 else (t, vx, w) for t, vx, w in r.vitesses]
    assert v.b8_il_pile(r, "essai", 10.0, 0.8)[0] is False                    # jamais vu à l'arrêt
    assert v.b10_il_ne_force_pas(obstacle(demande=[(11.0, NAN, NAN)]), "essai", 9.9, 4.0)[0] is None


def test_un_zero_tardif_n_efface_pas_la_consigne_a_l_echeance():
    """T305 (revue Astra 8.7) : roues bloquées, dernière consigne non nulle à +0,4 s, zéro à +1,55 s seulement."""
    r = immobile()
    r.cmd = [(10.4, 0.0, 0.7)] + [(11.55 + i * 0.05, 0.0, 0.0) for i in range(60)]
    bon, detail = v.roues_a_zero(r, 10.0, 12.0, 0.5)
    assert bon is False and "dernière à +0.40 s" in detail
    r.cmd.insert(1, (10.5, 0.0, 0.0))                                         # le zéro arrive à l'échéance même
    assert v.roues_a_zero(r, 10.0, 12.0, 0.5)[0] is None                      # puis 1,0 s et plus sans rien
    r.cmd.insert(2, (11.0, 0.0, 0.0))
    assert v.roues_a_zero(r, 10.0, 12.0, 0.5)[0] is True


def test_roues_a_zero_sans_consigne_mesuree():
    """T305 (revue Astra 8.8) : un cmd_vel absent ou devenu muet ne dit pas « zéro »."""
    r = immobile()
    toutes = r.cmd
    for cmd in ([], [c for c in toutes if c[0] < 12.9], [c for c in toutes if c[0] >= 11.0],
                [c for c in toutes if not 11.0 < c[0] < 12.1]):
        r.cmd = cmd
        assert v.roues_a_zero(r, 10.0, 14.0, 0.5) == (None, v.CONSIGNE_MUETTE), len(cmd)


def test_un_trou_dans_les_mesures_n_est_jamais_vert():
    """T305 (revue Astra 8.8) : seuls les bords étaient regardés, un trou de 1,4 s passait."""
    for nom in ("poses", "vitesses"):
        r = immobile()
        setattr(r, nom, [e for e in getattr(r, nom) if not 11.0 < e[0] < 12.4])
        assert v.roues_a_zero(r, 10.0, 14.0, 0.5) == (None, v.RIEN), nom
    r = immobile()
    r.vitesses = r.vitesses[60:61]
    assert v.roues_a_zero(r, 10.0, 14.0, 0.5) == (None, v.RIEN)


def test_roues_pivotent_exige_une_consigne_entendue_de_bout_en_bout():
    """R1 à R3 : un seul message suffisait à dire « jamais d'avance aux moteurs »."""
    r = releve()
    toutes = r.cmd
    for cmd in ([], [c for c in toutes if c[0] >= 10.9], [c for c in toutes if c[0] <= 11.5],
                [c for c in toutes if not 11.0 < c[0] < 12.1], [next(c for c in toutes if c[0] > 10.8 and c[2])]):
        r.cmd = cmd
        assert v.roues_pivotent(r, 10.8, 13.0) == (None, v.CONSIGNE_MUETTE), len(cmd)
    r.cmd = [(11.0, 0.2, 0.7)]                                                # l'avance vue, elle, est rouge
    assert v.roues_pivotent(r, 10.8, 13.0)[0] is False
    r = geste()
    r.cmd = [c for c in r.cmd if not 11.0 < c[0] < 12.1]
    assert r3(r) == (None, "pendant : " + v.CONSIGNE_MUETTE)


def test_roues_pivotent_vitesses_trouees_ou_isolees_non_jugeables():
    """`_couverts` : quelques vitesses hautes ne disent pas qu'il n'a jamais avancé entre elles."""
    for garder in (lambda t: not 11.0 < t < 11.8, lambda t: t < 11.5, lambda t: 11.0 <= t <= 11.05):
        r = releve()
        r.vitesses = [e for e in r.vitesses if garder(e[0])]
        assert v.roues_pivotent(r, 10.8, 13.0) == (None, v.RIEN)


def test_b8_vitesses_trouees_non_jugeables():
    """`_couverts` : positions entières, vitesses muettes en plein pivot."""
    r = en_route()
    assert v.b8_il_pile(r, "essai", 10.0, 0.8)[0] is True
    r.vitesses = [e for e in r.vitesses if not 11.6 < e[0] < 12.4]
    assert v.b8_il_pile(r, "essai", 10.0, 0.8) == (None, v.RIEN)


def geste(arret=10.4, lance=True, pendant=0.0, apres=0.0):
    """Il avance à 0,2 m/s, le bug « essai » (pivots de 10,8 à 13,0) est lancé à 10,0, le geste s'arrête à
    `arret` ; `pendant` : avance pendant les pivots ; `apres` : rotation une fois le bug fini."""
    def profil(t):
        if t < arret:
            return 0.2, 0.0
        if t >= 14.0:
            return 0.0, apres
        vx, w = aller_retour(t)
        return (pendant if w else 0.0), w
    r = releve(profil=profil)
    if not lance:
        r.etats = []
    return r


def r3(r):
    return v.r3_geste(r, "essai", 10.0, 4.0, 0.8)


def test_r3_geste():
    assert r3(geste())[0] is True, r3(geste())
    for faux, motif in ((geste(arret=10.7), "avant le pivot"), (geste(pendant=0.1), "pendant"),
                        (geste(apres=0.7), "après")):
        bon, detail = r3(faux)
        assert bon is False and detail.startswith(motif), detail
    assert r3(geste(arret=9.0))[0] is None        # le geste ne roulait pas
    assert r3(geste(lance=False))[0] is None
    sans_roues = releve(profil=lambda t: (0.2, 0.0) if t < 10.4 else (0.0, 0.0))
    assert r3(sans_roues)[0] is False
    coupe_court = geste()
    coupe_court.etats = [(5.0, ""), (10.0, "essai"), (11.0, "")]
    assert r3(coupe_court)[0] is False


def test_b4_ramene_le_cap_a_l_heure_vraie():
    """Un tour complet ne mesure que 306° dans une sim à 85 %."""
    r = releve(profil=tourne(153.0, 153.0))
    assert v.b4_les_roues_jouent(r, 10.0, 14.0)[0] is False
    r.temps_sim = [(p[0], 100.0 + 0.85 * p[0]) for p in r.poses]
    bon, detail = v.b4_les_roues_jouent(r, 10.0, 14.0)
    assert bon is True and "finit à 0.0°" in detail and "sim à 85%" in detail
    r = releve(profil=tourne(60.0, -20.0))        # de travers : une sim lente ne l'excuse pas
    r.temps_sim = [(p[0], 0.85 * p[0]) for p in r.poses]
    assert v.b4_les_roues_jouent(r, 10.0, 14.0)[0] is False


BUGS_JOUES = SIM.parents[1] / "data" / "json" / "sequences" / "bugs-joues"


def test_rotation_nette_des_bugs():
    nettes = {f.stem: v.rotation_nette(json.loads(f.read_text(encoding="utf-8"))) for f in BUGS_JOUES.glob("*.json")}
    assert nettes.pop("mise_a_jour") == pytest.approx(363.8, abs=0.1)
    assert len(nettes) == 8 and all(abs(n) < 0.5 for n in nettes.values()), nettes


def test_b4_un_tour_sans_retour_a_droit_au_glissement():
    r = releve(profil=tourne(167.0, 167.0))                                       # 334° : 26° de travers
    assert v.b4_les_roues_jouent(r, 10.0, 14.0)[0] is False
    assert v.b4_les_roues_jouent(r, 10.0, 14.0, 363.8)[0] is True
    assert v.b4_les_roues_jouent(releve(profil=tourne(156.0, 156.0)), 10.0, 14.0, 363.8)[0] is False    # 48°


def test_les_crans_de_mise_a_jour_tiennent_sur_le_pas_des_animations():
    """Lu tous les 50 ms, un cran de 0,524 s était joué 0,50 ou 0,55 s selon l'instant du départ, les huit
    pareil : 349° ou 378° d'une fois à l'autre (mesuré le 26/12)."""
    for debut, fin in v.pivots(json.loads((BUGS_JOUES / "mise_a_jour.json").read_text(encoding="utf-8"))):
        pas = (fin - debut) / 0.05
        assert pas == pytest.approx(round(pas), abs=1e-3), (debut, fin)


def coupure_en_pivot(arret):
    return releve(profil=lambda t: (0.0, 1.0) if 10.8 <= t < arret else (0.0, 0.0))


def test_r4_r5_coupe_en_plein_pivot():
    assert v.r_coupe_en_pivot(coupure_en_pivot(11.4), 11.2, 14.0)[0] is True
    assert v.r_coupe_en_pivot(coupure_en_pivot(11.69), 11.2, 14.0)[0] is True
    assert v.r_coupe_en_pivot(coupure_en_pivot(11.9), 11.2, 14.0)[0] is False
    r = coupure_en_pivot(11.4)
    r.cmd.append((13.0, 0.0, 0.7))                         # un pivot plus loin dans le fichier repart
    assert v.r_coupe_en_pivot(r, 11.2, 14.0)[0] is False
    bon, detail = v.r_coupe_en_pivot(coupure_en_pivot(11.4), 9.5, 14.0)
    assert bon is False and "ne pivotait pas" in detail


def test_r6_sous_stop():
    assert v.r6_sous_stop(releve(profil=lambda t: (0.0, 0.0)), "essai", 9.9, 13.0)[0] is True
    assert v.r6_sous_stop(releve(), "essai", 9.9, 13.0)[0] is False
    r = releve(profil=lambda t: (0.0, 0.0))
    r.etats = []
    assert v.r6_sous_stop(r, "essai", 9.9, 13.0)[0] is None


def en_route(arret=10.6, repart=25.0, pivot=aller_retour):
    """Sur sa route à 0,2 m/s, le bug « essai » de 10 à 14."""
    r = releve()
    def profil(t):
        if t < arret or t >= repart:
            return 0.2, 0.0
        return pivot(t)
    r.poses, r.vitesses, r.cmd = mouvement(profil, fin=70.0)
    return r


def test_b8_vert():
    bon, detail = v.b8_il_pile(en_route(), "essai", 10.0, 0.8)
    assert bon is True, detail


@pytest.mark.parametrize("r, motif", [
    (en_route(arret=11.1, pivot=lambda t: aller_retour(t - 1.0)), "à zéro après 1.10 s"),
    (en_route(arret=10.9), "après le premier pivot"),
    (en_route(pivot=lambda t: (0.0, 0.0)), "ne pivote pas vraiment"),
    (en_route(repart=99.0), "ne repart pas seul"),
    (en_route(repart=60.0), "ne repart pas seul"),                # 46 s après la fin
])
def test_b8_rouge(r, motif):
    bon, detail = v.b8_il_pile(r, "essai", 10.0, 0.8)
    assert bon is False and motif in detail


def test_b8_limite_et_non_mesure():
    assert v.b8_il_pile(en_route(repart=59.0), "essai", 10.0, 0.8)[0] is True
    assert v.b8_il_pile(releve(), "essai", 10.0, 0.8)[0] is None          # il ne roulait pas


def parle(*instants):
    r = releve()
    r.consignes = [(t, "essai") for t in instants]
    return r


def test_b9():
    assert v.b9_il_en_parle(parle(11.0), "essai", 9.9, 3000, 2.0, 4.0)[0] is True
    assert v.b9_il_en_parle(parle(11.49), "essai", 9.9, 3000, 2.0, 4.0)[0] is True
    assert v.b9_il_en_parle(parle(11.6), "essai", 9.9, 3000, 2.0, 4.0)[0] is False
    assert v.b9_il_en_parle(parle(10.1), "essai", 9.9, 0, 2.0, 4.0)[0] is True       # au plus tôt
    assert v.b9_il_en_parle(parle(), "essai", 9.9, 3000, 2.0, 4.0)[0] is False
    assert v.b9_il_en_parle(parle(11.0, 11.1), "essai", 9.9, 3000, 2.0, 4.0)[0] is False
    assert v.b9_il_en_parle(parle(), "essai", 9.9, None, 2.0, 4.0)[0] is True
    assert v.b9_il_en_parle(parle(11.0), "essai", 9.9, None, 2.0, 4.0)[0] is False


def obstacle(**champs):
    r = releve(profil=lambda t: (0.0, 0.0))
    r.demande = [(11.0, 0.0, 0.7)]
    for nom, valeur in champs.items():
        setattr(r, nom, valeur)
    return r


def test_b10():
    assert v.b10_il_ne_force_pas(obstacle(), "essai", 9.9, 4.0)[0] is True
    assert v.b10_il_ne_force_pas(obstacle(cmd=[(11.0, 0.0, 0.3)]), "essai", 9.9, 4.0)[0] is False
    assert v.b10_il_ne_force_pas(releve(), "essai", 9.9, 4.0)[0] is False
    assert v.b10_il_ne_force_pas(obstacle(demande=[]), "essai", 9.9, 4.0)[0] is None
    court = obstacle(etats=[(5.0, ""), (10.0, "essai"), (11.5, "")])
    assert v.b10_il_ne_force_pas(court, "essai", 9.9, 4.0)[0] is False


def test_b5_vert():
    bon, detail = v.b5_il_finit_bien(releve(), "essai", 9.9, 4.0)
    assert bon is True, detail


@pytest.mark.parametrize("r, motif", [
    (releve(fin=12.5, retour=12.6), "2.5 s au lieu de 4 s"),
    (releve(retour=99.0), "neck=30°"),                               # le cou reste de travers
    (releve(retour=15.8), "pas au repos"),                           # revenu 1,8 s après : trop tard
])
def test_b5_rouge(r, motif):
    bon, detail = v.b5_il_finit_bien(r, "essai", 9.9, 4.0)
    assert bon is False and motif in detail


def test_b5_rouge_visage_reste_allume():
    r = releve()
    r.faces = [(9.0, "stop"), (10.1, "warning")]
    bon, detail = v.b5_il_finit_bien(r, "essai", 9.9, 4.0)
    assert bon is False and "visage=warning" in detail


def test_b5_un_cou_qui_ne_fait_que_passer_au_centre_n_est_pas_au_repos():
    r = releve(retour=99.0)
    r.joints = [(t, dict(REPOS) if 14.5 <= t < 14.6 else p) for t, p in r.joints]
    assert v.b5_il_finit_bien(r, "essai", 9.9, 4.0)[0] is False


def test_b5_sequence_de_repos():
    # Arrivée après le repos tenu : le vert reste acquis.
    r = releve()
    r.etats.append((14.8, "eye-left"))
    assert v.b5_il_finit_bien(r, "essai", 9.9, 4.0)[0] is True
    # Arrivée avant que le repos soit vu : non jugeable, jamais vert — même si elle recentre le cou.
    r = releve(retour=14.4)
    r.etats.append((14.2, "neck-side-to-side"))
    assert v.b5_il_finit_bien(r, "essai", 9.9, 4.0)[0] is None
    # Arrivée tard, le cou encore de travers : rouge, elle n'excuse rien.
    r = releve(retour=99.0)
    r.etats.append((16.5, "eye-left"))
    assert v.b5_il_finit_bien(r, "essai", 9.9, 4.0)[0] is False


def test_tronque_par_une_sequence_de_repos():
    r = releve()
    r.etats = [(5.0, ""), (10.0, "essai"), (11.0, "eye-left")]
    assert v.tronque(r, "essai", 9.9, 4.0) == "eye-left"
    assert v.tronque(releve(), "essai", 9.9, 4.0) is None
    court = releve(fin=11.0)                                        # fini trop tôt sans remplaçant
    assert v.tronque(court, "essai", 9.9, 4.0) is None


def coupe(retour=12.4, son_coupe=True, etats_apres=(), roues_zero=12.2):
    """Coupé à t = 12 en plein pivot : « stop » au son, roues arrêtées à `roues_zero`, corps revenu à
    `retour`."""
    r = releve(retour=retour, fin=12.05, profil=lambda t: (0.0, 1.0) if 11.0 <= t < roues_zero else (0.0, 0.0))
    r.etats.extend(etats_apres)
    if son_coupe:
        r.audios.append((12.02, "stop"))
    return r


def test_b6_vert():
    bon, detail = v.b6_il_se_coupe(coupe(), "essai", 9.9, 12.0)
    assert bon is True, detail


@pytest.mark.parametrize("r, motif", [
    (coupe(retour=13.3), "pas au repos en 1 s"),                     # 1,3 s : trop lent
    (coupe(son_coupe=False), "aucun « stop »"),
    (coupe(roues_zero=12.7), "roues : "),                            # 0,7 s : trop lent
    (coupe(roues_zero=11.5), "ne pivotait pas"),
    (releve(fin=11.0, retour=11.1), "fini avant la coupure"),
    (v.Releve(), "il n'a pas démarré"),
])
def test_b6_rouge(r, motif):
    bon, detail = v.b6_il_se_coupe(r, "essai", 9.9, 12.0)
    assert bon is False and motif in detail


def test_b6_roues_non_jugeables_se_rejoue():
    """« Non jugeable » était rangé avec les fautes : un rouge définitif, jamais rejoué (validate-bugs.sh)."""
    r = coupe()
    r.cmd = [c for c in r.cmd if c[0] < 11.6]
    r.cmd = [(t, 0.0, 0.0) for t, _, _ in r.cmd]
    assert v.b6_il_se_coupe(r, "essai", 9.9, 12.0) == (None, "roues : " + v.CONSIGNE_MUETTE)
    r.audios.clear()                                                 # une vraie faute reste un rouge
    assert v.b6_il_se_coupe(r, "essai", 9.9, 12.0)[0] is False


def test_b6_sequence_de_repos():
    assert v.b6_il_se_coupe(coupe(etats_apres=[(12.3, "eye-left")]), "essai", 9.9, 12.0)[0] is None
    # Le son non coupé reste un rouge, séquence de repos ou pas.
    r = coupe(son_coupe=False, etats_apres=[(12.3, "eye-left")])
    assert v.b6_il_se_coupe(r, "essai", 9.9, 12.0)[0] is False


def test_b7_vert():
    bon, detail = v.b7_il_part_seul(True, [], [], 100.0, 102.05, "tic")
    assert bon is True, detail


def test_b7_parti_la_route_finie_non_jugeable_mais_ses_fautes_restent():
    assert v.b7_il_part_seul(True, [], [], 100.0, None, "tic", arrivee=True)[0] is None
    assert v.b7_il_part_seul(True, ["tic"], [], 100.0, None, "tic", arrivee=True)[0] is False


@pytest.mark.parametrize("args, motif", [
    ((False, [], [], 100.0, 102.0, "tic"), "pas éteint au démarrage"),
    ((True, ["tic"], [], 100.0, 102.0, "tic"), "interrupteur éteint, il sort"),
    ((True, [], ["coupure"], 100.0, 102.0, "tic"), "sous le verrou"),
    ((True, [], [], None, None, None), "aucun bug n'est sorti"),
    ((True, [], [], 100.0, None, "tic"), "sans halte"),
    ((True, [], [], None, 102.0, "tic"), "sans annonce"),
    ((True, [], [], 101.8, 102.0, "tic"), "annoncé 0.2 s avant"),
])
def test_b7_rouge(args, motif):
    bon, detail = v.b7_il_part_seul(*args)
    assert bon is False and motif in detail


# --- B7, impro éteinte : toutes les initiatives, et « off » en plein pivot ---------------------

@pytest.mark.parametrize("liste, evenement, vu", [
    ("etats", "eye-left", "séquence eye-left"),
    ("intentions", {"action": "lubie", "cible": "titan"}, "intention lubie titan"),
    ("intentions", {"action": "approcher", "cible": "p1"}, "intention approcher p1"),
    ("intentions", {"action": "spontanee", "cible": None}, "intention spontanee"),
    ("gestes", {"cmd": "go", "origine": "didier"}, "geste go"),
    ("prompts", {"direction": "parle"}, "parole spontanée"),
])
def test_initiatives_chacune_compte(liste, evenement, vu):
    r = v.Releve()
    getattr(r, liste).append((20.0, evenement))
    assert v.initiatives(r, 19.0, 21.0) == [vu]
    assert v.initiatives(r, 20.1, 21.0) == [] == v.initiatives(r, 18.0, 19.9)


def test_initiatives_ni_regard_ni_repos_ni_ordre_de_david():
    r = v.Releve()
    r.etats = [(20.0, "")]
    r.intentions = [(20.0, {"action": "regarder", "cible": "p1"}), (20.1, {"action": "rien"})]
    r.gestes = [(20.0, {"cmd": "stop", "origine": "david"})]
    assert v.initiatives(r, 19.0, 21.0) == []


def eteinte(zero=11.4, fin=11.5, repart=99.0, etats=()):
    """« off » à t = 11,2 en plein pivot ; écoute jusqu'à 16."""
    r = releve(fin=fin, profil=lambda t: (0.0, 1.0) if 10.8 <= t < zero else (0.2, 0.0) if t >= repart else (0.0, 0.0))
    r.etats.extend(etats)
    return r


def test_b7_eteinte_en_pivot_vert():
    bon, detail = v.b7_eteinte_en_pivot(eteinte(), "essai", 9.9, 11.2, 16.0)
    assert bon is True, detail


@pytest.mark.parametrize("r, t_off, motif", [
    (eteinte(zero=11.9), 11.2, "bouge encore"),                           # 0,7 s : trop lent
    (eteinte(repart=15.0), 11.2, "bouge encore"),                         # une reprise
    (eteinte(fin=12.4), 11.2, "le bug continue plus de 1 s"),
    (eteinte(etats=[(14.0, "eye-left")]), 11.2, "encore : séquence eye-left"),
    (eteinte(), 10.5, "ne pivotait pas"),
    (v.Releve(), 11.2, "aucun second bug"),
])
def test_b7_eteinte_en_pivot_rouge(r, t_off, motif):
    bon, detail = v.b7_eteinte_en_pivot(r, "essai", 9.9, t_off, 16.0)
    assert bon is False and motif in detail


def test_b7_eteinte_en_pivot_sans_mesure():
    r = eteinte()
    r.poses = [p for p in r.poses if p[0] < 13.0]                          # positions arrêtées trop tôt
    assert v.b7_eteinte_en_pivot(r, "essai", 9.9, 11.2, 16.0)[0] is None


def test_ecoute_impro_eteinte_dure_une_minute():
    assert v.ECOUTE_ETEINTE_S == 60.0
