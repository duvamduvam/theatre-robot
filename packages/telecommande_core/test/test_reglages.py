"""Geste G3 : les réglages — le YAML de la machine chargé = dictionnaire gravé ; bornes refusées.
Le plafond de vitesse (L4b) : 0,25 m/s et 1,0 rad/s dans la conf de la machine, jamais au-delà des
maxima du robot (0,5 m/s, 1,0 rad/s : `max_linear` / `max_angular` du pont web, spec L4 décision 17)."""
import pytest
import yaml

from conftest import MONO, PKG
from telecommande_core import reglages
from telecommande_core.reglages import ReglagesError


SANS_PORT = {"port": "", "centre": None, "zone_morte": None}
MANCHE = {"modele": "boitier", "lineaire_max": 0.25, **SANS_PORT}
# Spec L4 décision 50 : chemins vides par défaut (famille absente), pas de coins sans toucher ; pas
# d'extinction de l'hôte (décision 58) ; pas de gant (décision 57).
SANS_GANT = {"port": "", "touches": None, "memoire": ""}
DEFAUTS = {"ecran": {"png": "", "fb": ""}, "toucher": {"peripherique": "", "coins": None}, "rendu_ms": 200,
           "manche": MANCHE, "hote": {"demande": ""}, "gant": SANS_GANT}
# Les coins bruts du 02/12 (spec L4 §13.0 fait 3), tels que le YAML les écrit.
COINS_02_12 = {"haut_gauche": [427, 599], "haut_droite": [3764, 507], "bas_droite": [3752, 3572],
               "bas_gauche": [378, 3345]}


def test_defauts_surs_du_package_graves():
    assert reglages.charger(PKG / "config" / "telecommande.yaml") == DEFAUTS


def test_fichier_de_la_machine_grave():
    """Le câblage du Pi `c`, lu aussi par la sim : le PNG sort par le dossier des journaux ; le
    framebuffer et le toucher par le /dev de l'hôte, monté sous /hote/dev."""
    assert reglages.charger(MONO / "machines" / "telecommande" / "telecommande.yaml") == {
        "ecran": {"png": "/home/ros2_ws/log/ecran.png", "fb": "/hote/dev/fb0"},
        "toucher": {"peripherique": "/hote/dev/input/didier-toucher",
                    "coins": {"haut_gauche": (392, 689), "haut_droite": (3715, 638),
                              "bas_droite": (3694, 3583), "bas_gauche": (380, 3583)}},   # E1, 02/12
        "rendu_ms": 200, "manche": {**MANCHE, "modele": "faders", "port": "/hote/dev/didier-manche",
                                       "centre": (-105, -118), "zone_morte": 357},   # E2, 03/12
        "hote": {"demande": "/hote/extinction/demande"},              # décision 58, docker-compose-arm.yml
        "gant": {"memoire": "/home/ros2_ws/log/gant-touches.json",      # décision 79
                 "port": "/hote/dev/didier-gant",   # relevé E4 du 04/12, disposition de David (T53)
                 "touches": {"suivant": 4, "stop": 1, "stop_impro": 6, "c_est_moi": 7, "regard_libre": 9}}}


def test_l_epreuve_de_la_sim_pousse_le_modele_de_la_machine():
    """Spec L4 décision 55 : l'épreuve `telecommande` pousse {"gauche", "droite"} parce que la machine
    dit `faders` ; un modèle changé d'un côté seulement rougit ici, pas à la fumée."""
    epreuve = (MONO / "machines" / "sim" / "validate-telecommande.sh").read_text(encoding="utf-8")
    modele = reglages.charger(MONO / "machines" / "telecommande" / "telecommande.yaml")["manche"]["modele"]
    assert f'\nMODELE = "{modele}"\n' in epreuve


@pytest.mark.parametrize("brut", [{"hote": {"demande": 3}}, {"hote": {"fichier": "/x"}}, {"hote": "/x"}])
def test_hote_demande_est_un_texte_seul(brut):
    with pytest.raises(ReglagesError, match="hote"):
        reglages.valider(brut)


def test_fichier_vide_ou_none_donne_les_defauts():
    assert reglages.valider(None) == DEFAUTS
    assert reglages.valider({}) == DEFAUTS


def test_coins_ecartes_de_1000_bruts_admis_axes_dans_les_deux_sens():
    """1 000 bruts tout juste entre gauche et droite, entre haut et bas : admis ; un axe inversé
    aussi (la conversion bilinéaire le suit)."""
    coins = {"haut_gauche": [0, 0], "haut_droite": [1000, 0], "bas_droite": [1000, 1000], "bas_gauche": [0, 1000]}
    assert reglages.valider({"toucher": {"peripherique": "/x", "coins": coins}})["toucher"]["coins"] == {
        "haut_gauche": (0, 0), "haut_droite": (1000, 0), "bas_droite": (1000, 1000), "bas_gauche": (0, 1000)}
    miroir = {"haut_gauche": [4095, 0], "haut_droite": [0, 0], "bas_droite": [0, 4095], "bas_gauche": [4095, 4095]}
    assert reglages.valider({"toucher": {"coins": miroir}})["toucher"]["peripherique"] == ""


def _coins(**changes):
    return {**COINS_02_12, **changes}


def test_faders_et_plafonds_aux_bornes_admis():
    """D46 (décision 68) : plus de plafond angulaire ; le linéaire s'arrête à 0,29 m/s, pour que la
    rotation dérivée (2 × 0,29 / 0,58 = 1,0) reste au maximum du robot."""
    assert reglages.valider({"manche": {"modele": "faders", "lineaire_max": 0.29}})["manche"] == {
        "modele": "faders", "lineaire_max": 0.29, **SANS_PORT}
    assert reglages.valider({"manche": {"lineaire_max": 0.01}})["manche"] == {
        "modele": "boitier", "lineaire_max": 0.01, **SANS_PORT}


def _faders(**changes):
    return {"manche": {"modele": "faders", "port": "/hote/dev/didier-manche", "centre": [-169, -146],
                       "zone_morte": 150, **changes}}


def test_port_des_faders_avec_centre_et_zone_morte_aux_bornes_admis():
    """Spec L4 décisions 50 et 54 (T4) : centre en millièmes dans [-300 ; 300], zone morte dans
    [100 ; 300] ; le pilote en reçoit un tuple."""
    manche = reglages.valider(_faders())["manche"]
    assert (manche["port"], manche["centre"], manche["zone_morte"]) == ("/hote/dev/didier-manche", (-169, -146), 150)
    for centre, zone in (([-300, 300], 100), ([300, -300], 300), ([0, 0], 100)):
        manche = reglages.valider(_faders(centre=centre, zone_morte=zone))["manche"]
        assert (manche["centre"], manche["zone_morte"]) == (tuple(centre), zone)


@pytest.mark.parametrize("brut", [
    _faders(centre=None), _faders(zone_morte=None), _faders(centre=[-301, 0]), _faders(centre=[0, 301]),
    _faders(centre=[0]), _faders(centre=[0, 0, 0]), _faders(centre=[0.0, 0]), _faders(centre=(0, 0)),
    _faders(centre=[True, 0]), _faders(zone_morte=99), _faders(zone_morte=401), _faders(zone_morte=150.0),
    _faders(modele="boitier"), _faders(port=3),
    {"manche": {"modele": "faders", "port": "/x"}},                     # ni centre ni zone morte
])
def test_port_des_faders_refuse_sans_centre_mesure(brut):
    with pytest.raises(ReglagesError):
        reglages.valider(brut)


TOUCHES = {"suivant": 0, "stop": 2, "stop_impro": 5, "c_est_moi": 9, "regard_libre": 11}


def _gant(**changes):
    return {"gant": {"port": "/hote/dev/didier-gant", "touches": TOUCHES, **changes}}


def test_gant_cinq_actions_cinq_touches_distinctes_de_0_a_11_admis():
    """Spec L4 décisions 50 et 57 : la table touche -> action, relevée par `calibrer.py gant`."""
    assert reglages.valider(_gant())["gant"] == {"port": "/hote/dev/didier-gant", "touches": {
        "suivant": 0, "stop": 2, "stop_impro": 5, "c_est_moi": 9, "regard_libre": 11}, "memoire": ""}
    assert reglages.valider({"gant": {"port": ""}})["gant"] == SANS_GANT


@pytest.mark.parametrize("brut", [
    _gant(touches=None), {"gant": {"port": "/x"}},                     # un port sans sa table
    _gant(touches={**TOUCHES, "stop": 12}), _gant(touches={**TOUCHES, "stop": -1}),
    _gant(touches={**TOUCHES, "stop": 0}),                             # deux actions sur la touche 0
    _gant(touches={**TOUCHES, "stop": 2.0}), _gant(touches={**TOUCHES, "stop": True}),
    _gant(touches={k: v for k, v in TOUCHES.items() if k != "stop"}),  # le STOP du gant sur aucune touche
    _gant(touches={**TOUCHES, "go": 3}), _gant(touches=[0, 2, 5, 9, 11]), _gant(port=3),
    _gant(touches={}), _gant(memoire=3),
    {"gant": {"port": "", "vibreur": 1}}, {"gant": "/x"},
])
def test_gant_refuse(brut):
    with pytest.raises(ReglagesError, match="gant"):
        reglages.valider(brut)


@pytest.mark.parametrize("touches", [
    {"stop": 1}, {"stop": 11, "suivant": 0},
    {"stop": 1, "suivant": 4, "stop_impro": 6, "c_est_moi": 7, "regard_libre": 9, "coupe": 0, "haut": 2, "bas": 3,
     "bug": 5}])
def test_gant_stop_seul_obligatoire_les_huit_autres_au_choix(touches):
    """Décision 79 (T219 a) : un bouton en panne laisse son action sans touche."""
    assert reglages.valider(_gant(touches=touches))["gant"]["touches"] == touches


@pytest.mark.parametrize("interdite", ["armer", "lacher", "go", "eteindre", "onglet", "envoyer", "choisir"])
def test_gant_jamais_une_action_dangereuse_ou_d_ecran(interdite):
    with pytest.raises(ReglagesError, match="gant"):
        reglages.valider(_gant(touches={"stop": 1, interdite: 3}))


def test_la_memoire_du_gant_est_dans_un_dossier_monte_en_ecriture():
    """Décision 79 : hors du montage, la table changée à l'écran partirait avec le conteneur."""
    fichier = MONO / "machines/telecommande/docker/arm/docker-compose-arm.yml"
    service, = yaml.safe_load(fichier.read_text(encoding="utf-8"))["services"].values()
    montages = {conteneur: hote for hote, conteneur in (v.split(":")[:2] for v in service["volumes"])}
    assert montages["/home/ros2_ws/log"] == "../../../../../log"


# rendu_ms s'arrête à 500 (L4b) : un rendu vieux de plus de 1 s désarme le manche, la période laisse la marge.
@pytest.mark.parametrize("rendu", [100, 500])
def test_rendu_aux_bornes_admis(rendu):
    assert reglages.valider({"rendu_ms": rendu})["rendu_ms"] == rendu


@pytest.mark.parametrize("brut", [
    {"rendu_ms": 99}, {"rendu_ms": 501}, {"rendu_ms": 200.0}, {"rendu_ms": True}, {"rendu_ms": "200"},
    {"manche": {"lineaire_max": 0.291}}, {"manche": {"lineaire_max": 0.5}}, {"manche": {"angulaire_max": 1.0}},
    {"manche": {"lineaire_max": 0}},
    {"manche": {"lineaire_max": -0.1}}, {"manche": {"lineaire_max": float("nan")}},
    {"manche": {"lineaire_max": float("inf")}}, {"manche": {"lineaire_max": True}},
    {"manche": {"lineaire_max": "0.25"}}, {"manche": {"modele": "gant"}}, {"manche": {"vitesse": 1}},
    {"manche": "boitier"},
    {"ecran": {"png": 3}}, {"ecran": {"png": "x", "pixels": 1}}, {"ecran": "x"}, {"ecran": {"fb": 0}},
    {"inconnue": 1}, ["liste"], "texte",
    # Le toucher (décision 50) : chemin texte, coins obligatoires avec lui, quatre coins nommés,
    # entiers de 0 à 4095, 1 000 bruts au moins entre gauche et droite et entre haut et bas.
    {"toucher": "x"}, {"toucher": {"peripherique": 3}}, {"toucher": {"peripherique": "/x"}},
    {"toucher": {"peripherique": "/x", "coins": COINS_02_12, "pmax": 1}},
    {"toucher": {"coins": [[427, 599], [3764, 507], [3752, 3572], [378, 3345]]}},
    {"toucher": {"coins": {k: v for k, v in COINS_02_12.items() if k != "bas_gauche"}}},
    {"toucher": {"coins": _coins(milieu=[2000, 2000])}},
    {"toucher": {"coins": _coins(haut_gauche=[427])}}, {"toucher": {"coins": _coins(haut_gauche=[427, 599, 0])}},
    {"toucher": {"coins": _coins(haut_gauche=[-1, 599])}}, {"toucher": {"coins": _coins(bas_droite=[4096, 3572])}},
    {"toucher": {"coins": _coins(haut_gauche=[427.0, 599])}}, {"toucher": {"coins": _coins(haut_gauche=[True, 599])}},
    {"toucher": {"coins": _coins(haut_gauche=(427, 599))}},
    {"toucher": {"coins": _coins(haut_droite=[1426, 507])}},           # 999 entre les deux coins du haut
    {"toucher": {"coins": _coins(bas_gauche=[2753, 3345])}},           # 999 entre les deux coins du bas
    {"toucher": {"coins": _coins(bas_gauche=[378, 1598])}},            # 999 entre les deux coins de gauche
    {"toucher": {"coins": _coins(bas_droite=[3752, 1506])}},           # 999 entre les deux coins de droite
    {"toucher": {"coins": {"haut_gauche": [599, 427], "haut_droite": [507, 3764], "bas_droite": [3572, 3752],
                           "bas_gauche": [3345, 378]}}},              # axes échangés : 92 bruts en haut
])
def test_refus_lisible(brut):
    with pytest.raises(ReglagesError):
        reglages.valider(brut)


def test_fichier_absent_ou_yaml_casse(tmp_path):
    with pytest.raises(ReglagesError, match="illisibles"):
        reglages.charger(tmp_path / "absent.yaml")
    casse = tmp_path / "casse.yaml"
    casse.write_text("a: [1, 2\n")
    with pytest.raises(ReglagesError, match="illisibles"):
        reglages.charger(casse)


def test_le_refus_est_une_valueerror_donc_sortie_code_2():
    assert issubclass(ReglagesError, ValueError)


def test_les_bornes_du_plafond_sont_les_maxima_du_robot():
    """Décision 17 : les maxima du robot sont `max_linear` / `max_angular` du pont web (launch et nœud,
    aucune surcharge dans machines/ ni deploy/). Si le robot les change, ce test rougit."""
    launch = (MONO / "packages" / "didier_web" / "launch" / "web.launch.py").read_text(encoding="utf-8")
    pont = (MONO / "packages" / "didier_web" / "didier_web" / "web_bridge_node.py").read_text(encoding="utf-8")
    assert (reglages.LINEAIRE_MAX, reglages.ANGULAIRE_MAX) == (0.5, 1.0)
    assert reglages.PLAFOND_LINEAIRE_MAX == 0.29                          # D46 : 1,0 × 0,58 / 2
    assert 'DeclareLaunchArgument("max_linear", default_value="0.5"' in launch
    assert 'DeclareLaunchArgument("max_angular", default_value="1.0"' in launch
    assert 'self.declare_parameter("max_linear", 0.5)' in pont and 'self.declare_parameter("max_angular", 1.0)' in pont
    for dossier in ("machines", "deploy"):
        for f in (MONO / dossier).rglob("*"):
            if f.is_file() and f.suffix in (".py", ".yml", ".yaml", ".sh", ".launch"):
                texte = f.read_text(encoding="utf-8", errors="ignore")
                assert "max_linear" not in texte and "max_angular" not in texte, f


@pytest.mark.parametrize("coins", [
    {"haut_gauche": [0, 0], "haut_droite": [3000, 0], "bas_droite": [0, 3000], "bas_gauche": [3000, 3000]},
    {"haut_gauche": [0, 0], "haut_droite": [1500, 1500], "bas_droite": [4000, 4000], "bas_gauche": [1000, 2600]},
], ids=["croises", "alignes"])
def test_coins_croises_ou_alignes_refuses(coins):
    """Revue externe du 31/12 (3.9) : tous les contacts tombaient au milieu de l'écran, STOP compris."""
    with pytest.raises(reglages.ReglagesError, match="croisés ou alignés"):
        reglages.valider({"toucher": {"peripherique": "/x", "coins": coins}})
