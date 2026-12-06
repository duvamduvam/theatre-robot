"""Tests du catalogue pur du pont web W0 (didier_web.web_catalog) CONTRE LES
VRAIS FICHIERS json/ du dépôt -- même motif que test_expressions_json.py /
test_sequences_assets.py : les contrats de données courent sur les vrais
assets, pas sur des fixtures synthétiques qui masqueraient une dérive de
structure (ex. si expressions.json changeait de forme demain).
"""

import json
import pathlib

from didier_web.web_catalog import build_catalog, read_deploy_sha

# data/ du mono-dépôt (données du robot, L1e-4b) : le json/ que le robot publie.
JSON_DIR = pathlib.Path(__file__).resolve().parents[3] / "data" / "json"


def test_json_dir_existe_bien_sous_le_depot():
    # Si ce test échoue, tous les autres de ce fichier sont sans objet :
    # mieux vaut un échec explicite ici qu'un catalogue vide silencieux.
    assert JSON_DIR.is_dir()


# --- faces -------------------------------------------------------------------

def test_faces_couvre_les_cles_de_expressions_json():
    catalogue = build_catalog(JSON_DIR)
    with (JSON_DIR / "expressions.json").open() as f:
        expressions = json.load(f)
    assert set(catalogue["faces"]) == set(expressions.keys())
    assert "joie" in catalogue["faces"]  # exemple cité dans docs/interfaces.md


def test_faces_est_trie():
    catalogue = build_catalog(JSON_DIR)
    assert catalogue["faces"] == sorted(catalogue["faces"])


# --- robot_lights (PAS lights.json, voir docstring de web_catalog) ----------

def test_robot_lights_couvre_les_cles_de_robot_lights_json():
    catalogue = build_catalog(JSON_DIR)
    with (JSON_DIR / "robot_lights.json").open() as f:
        robot_lights = json.load(f)
    assert set(catalogue["robot_lights"]) == set(robot_lights.keys())
    assert "trip" in catalogue["robot_lights"]  # exemple cité dans docs/interfaces.md


def test_robot_lights_n_est_pas_lights_json():
    """Garde-fou anti-régression : lights.json est un AUTRE projet de
    séquences (liste, pas dict, et pas le fichier chargé par Lights pour le
    topic robot_lights -- voir robot/robot_config.py JSON_LIGHTS='robot_lights.json')."""
    with (JSON_DIR / "lights.json").open() as f:
        lights = json.load(f)
    assert isinstance(lights, list)  # confirme que ce n'est structurellement pas la même chose


# --- audios --------------------------------------------------------------------

def test_audios_porte_label_et_value_exacte_a_publier():
    catalogue = build_catalog(JSON_DIR)
    with (JSON_DIR / "audios.json").open() as f:
        audios = json.load(f)

    # Chaque entrée catalogue doit être {"label": clé, "value": chemin exact}.
    for entree in catalogue["audios"]:
        assert set(entree.keys()) == {"label", "value"}
        assert audios[entree["label"]]["path"] == entree["value"]


def test_audios_exclut_les_entrees_a_path_vide():
    """"stop" (audios.json) a un path vide : c'est un mapping clavier legacy
    (KEY), pas une valeur AUDIO publiable -- publier "" casserait play_sound()
    sans rien jouer. Le bouton STOP CONTENUS couvre déjà l'arrêt audio."""
    catalogue = build_catalog(JSON_DIR)
    labels = {entree["label"] for entree in catalogue["audios"]}
    assert "stop" not in labels


# --- animations ------------------------------------------------------------------

def test_animations_couvre_les_noms_de_sequences_sans_extension():
    catalogue = build_catalog(JSON_DIR)
    noms_attendus = {p.stem for p in (JSON_DIR / "sequences").glob("**/*.json")}
    assert set(catalogue["animations"]) == noms_attendus
    assert "parle" in catalogue["animations"]  # json/sequences/didier/parle.json


# --- relays ----------------------------------------------------------------------

def test_relays_couvre_les_cles_de_relays_json():
    catalogue = build_catalog(JSON_DIR)
    with (JSON_DIR / "relays.json").open() as f:
        relays = json.load(f)
    assert set(catalogue["relays"]) == set(relays.keys())


# --- Robustesse : dossier/fichier manquant ---------------------------------------

def test_dossier_json_manquant_donne_un_catalogue_vide_sans_exception(tmp_path):
    catalogue = build_catalog(tmp_path / "inexistant")
    assert catalogue == {
        "faces": [], "audios": [], "animations": [], "relays": [], "robot_lights": [],
        "visuals": [], "playlists": [],
    }


def test_fichier_illisible_donne_une_entree_vide_sans_exception(tmp_path):
    (tmp_path / "expressions.json").write_text("{ceci n'est pas du json")
    catalogue = build_catalog(tmp_path)
    assert catalogue["faces"] == []


def test_sequences_dossier_absent_donne_animations_vides_sans_exception(tmp_path):
    (tmp_path / "expressions.json").write_text("{}")
    catalogue = build_catalog(tmp_path)
    assert catalogue["animations"] == []


# --- visuals (L1c) ----------------------------------------------------------------

def test_catalogue_a_les_sept_familles():
    assert set(build_catalog(JSON_DIR)) == {
        "faces", "audios", "animations", "relays", "robot_lights", "visuals", "playlists"}


def test_visuals_couvre_les_noms_de_visuals_json_trie():
    catalogue = build_catalog(JSON_DIR)
    with (JSON_DIR / "visuals.json").open() as f:
        noms = {v["name"] for v in json.load(f)["visual"]}
    assert set(catalogue["visuals"]) == noms
    assert catalogue["visuals"] == sorted(catalogue["visuals"])
    assert "mferme1" in catalogue["visuals"]  # json/visuals.json, bouche fermée


def test_visuals_valeurs_gravees(tmp_path):
    (tmp_path / "visuals.json").write_text(
        '{"visual": [{"name": "b", "path": "x"}, {"name": "a", "path": "y"}, {"path": "z"}]}')
    assert build_catalog(tmp_path)["visuals"] == ["a", "b"]


def test_visuals_mal_formes_donnent_liste_vide_sans_exception(tmp_path):
    (tmp_path / "visuals.json").write_text('{"visual": "pas une liste"}')
    assert build_catalog(tmp_path)["visuals"] == []
    (tmp_path / "visuals.json").write_text("{illisible")
    assert build_catalog(tmp_path)["visuals"] == []


# --- read_deploy_sha (L1c) -----------------------------------------------------------

def test_deploy_sha_fichier_absent_donne_dev(tmp_path):
    assert read_deploy_sha(str(tmp_path / "DEPLOY_SHA")) == "dev"


def test_deploy_sha_chemin_vide_donne_dev():
    assert read_deploy_sha("") == "dev"


def test_deploy_sha_fichier_vide_donne_dev(tmp_path):
    f = tmp_path / "DEPLOY_SHA"
    f.write_text("  \n")
    assert read_deploy_sha(str(f)) == "dev"


def test_deploy_sha_contenu_strippe_et_dirty_conserve(tmp_path):
    f = tmp_path / "DEPLOY_SHA"
    f.write_text("a1b2c3d4e5f6-dirty\n")
    assert read_deploy_sha(str(f)) == "a1b2c3d4e5f6-dirty"


def test_deploy_sha_illisible_donne_dev(tmp_path):
    # Un dossier à la place du fichier : OSError (IsADirectoryError), pas d'exception.
    assert read_deploy_sha(str(tmp_path)) == "dev"


# --- playlists (L4a, 29/11) : les fils de la télécommande --------------------------------------

def test_playlists_valeurs_gravees(tmp_path):
    dossier = tmp_path / "playlists"
    dossier.mkdir()
    (dossier / "b.json").write_text(json.dumps({
        "un": {"audio": "x/un.mp3", "animation": "move", "duration": 5000, "face": "speak",
               "robot_lights": "speak"},
        "muet": {"animation": "eye-left"},
        "bruit": {"audio": "x/bruit.mp3"},
        "touche": {"key": "A&"},                 # ni audio ni animation : pas une réplique
        "faux": "texte",
        "duree_fausse": {"audio": "x/d.mp3", "duration": "long"},
        "duree_negative": {"audio": "x/n.mp3", "duration": -1},
        "duree_booleenne": {"audio": "x/o.mp3", "duration": True}}))
    (dossier / "a.json").write_text(json.dumps({"seul": {"audio": "y.mp3", "duration": 0}}))
    (dossier / "vide.json").write_text("{}")
    (dossier / "casse.json").write_text("{pas du json")
    assert build_catalog(tmp_path)["playlists"] == [
        {"nom": "a", "repliques": [{"label": "seul", "audio": "y.mp3", "duration": 0}]},
        {"nom": "b", "repliques": [
            {"label": "un", "audio": "x/un.mp3", "animation": "move", "duration": 5000},
            {"label": "muet", "animation": "eye-left"},
            {"label": "bruit", "audio": "x/bruit.mp3"},
            {"label": "duree_fausse", "audio": "x/d.mp3"},
            {"label": "duree_negative", "audio": "x/n.mp3"},
            {"label": "duree_booleenne", "audio": "x/o.mp3"}]}]


def test_playlists_gardent_l_ordre_du_fichier(tmp_path):
    """L'ordre des répliques EST l'ordre du jeu : jamais trié."""
    (tmp_path / "playlists").mkdir()
    (tmp_path / "playlists" / "f.json").write_text('{"zeta": {"audio": "z"}, "alpha": {"audio": "a"}}')
    assert [r["label"] for r in build_catalog(tmp_path)["playlists"][0]["repliques"]] == ["zeta", "alpha"]


def test_playlists_du_depot_sont_celles_de_data():
    """Les 7 fils du dépôt (data/json/playlists/, la vérité depuis L4a) sortent tous."""
    fils = {f["nom"]: len(f["repliques"]) for f in build_catalog(JSON_DIR)["playlists"]}
    assert fils == {"didier20_bis": 37, "eternel-short": 38, "eternel-short2": 35, "grandlieu": 8,
                    "maker_fair": 66, "playlist3": 37, "pub1": 6}


def test_l_ecrivain_ne_produit_que_des_fils_au_contrat(tmp_path):
    """D27 (L4c) : la forme des fils vit dans theatre_contrats.fils ; tout ce que l'écrivain publie
    y passe sans rien écarter — le dépôt comme le cas hostile ci-dessus."""
    from theatre_contrats import fils as contrat_fils
    vrais = build_catalog(JSON_DIR)["playlists"]
    assert contrat_fils.decoder(vrais) == (vrais, 0)
    (tmp_path / "playlists").mkdir()
    (tmp_path / "playlists" / "f.json").write_text(json.dumps({
        "": {"audio": "a"}, "x": {"audio": "", "animation": "m", "duration": 1.5}, "y": {"key": "A"}}))
    hostiles = build_catalog(tmp_path)["playlists"]
    assert hostiles == [{"nom": "f", "repliques": [{"label": "", "audio": "a"}, {"label": "x", "animation": "m"}]}]
    assert contrat_fils.decoder(hostiles) == (hostiles, 0)
