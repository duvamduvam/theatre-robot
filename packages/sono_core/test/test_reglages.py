"""Geste G3 : réglages de la sono (spec L3 §5) — le YAML de la machine chargé = dictionnaire
GRAVÉ ; bornes refusées à leur limite (tenue_ms 99 et 10 001)."""
import json

import pytest
import yaml

from conftest import MONO, PKG
from sono_core import reglages

MACHINE = {
    "audio": {"audios_dir": "/home/ros2_ws/src/sono/medias/audios",
              "manifeste": "/home/ros2_ws/src/sono/medias/audios-prives.json"},
    "relais": {"pcf8574_adresse": 32,
               "cut_voice": {"canal": 0, "tenue_ms": 500, "actif": "haut"}},
}


def test_yaml_de_la_machine_grave():
    assert reglages.charger(MONO / "machines" / "sono" / "sono.yaml") == MACHINE


def test_defauts_du_package_sans_relais():
    assert reglages.charger(PKG / "config" / "sono.yaml") == {
        "audio": MACHINE["audio"], "relais": {"pcf8574_adresse": 32}}


def _avec(**relais):
    return {"audio": dict(MACHINE["audio"]), "relais": {"pcf8574_adresse": 0x20, **relais}}


@pytest.mark.parametrize("tenue", [100, 10_000])
def test_tenue_aux_bornes_acceptee(tenue):
    r = reglages.valider(_avec(cut_voice={"canal": 0, "tenue_ms": tenue, "actif": "haut"}))
    assert r["relais"]["cut_voice"]["tenue_ms"] == tenue


@pytest.mark.parametrize("relais", [
    {"cut_voice": {"canal": 0, "tenue_ms": 99, "actif": "haut"}},
    {"cut_voice": {"canal": 0, "tenue_ms": 10_001, "actif": "haut"}},
    {"cut_voice": {"canal": 0, "tenue_ms": 500.0, "actif": "haut"}},
    {"cut_voice": {"canal": 8, "tenue_ms": 500, "actif": "haut"}},
    {"cut_voice": {"canal": -1, "tenue_ms": 500, "actif": "haut"}},
    {"cut_voice": {"canal": 0, "tenue_ms": 500, "actif": "oui"}},
    {"cut_voice": {"canal": 0, "tenue_ms": 500}},
    {"cut_voice": {"canal": 0, "tenue_ms": 500, "actif": "haut", "inverse": True}},
    {"stop": {"canal": 0, "tenue_ms": 500, "actif": "haut"}},
    {"Klaxon": {"canal": 0, "tenue_ms": 500, "actif": "haut"}},
    {"a": {"canal": 1, "tenue_ms": 500, "actif": "haut"}, "b": {"canal": 1, "tenue_ms": 500, "actif": "bas"}},
])
def test_relais_refuses(relais):
    with pytest.raises(reglages.ReglagesError):
        reglages.valider(_avec(**relais))


@pytest.mark.parametrize("adresse,admise", [(0x1F, False), (0x20, True), (0x27, True), (0x28, False),
                                            (0x38, True), (0x3F, True), (0x40, False)])
def test_adresse_pcf8574(adresse, admise):
    brut = {"audio": dict(MACHINE["audio"]), "relais": {"pcf8574_adresse": adresse}}
    if admise:
        assert reglages.valider(brut)["relais"]["pcf8574_adresse"] == adresse
    else:
        with pytest.raises(reglages.ReglagesError):
            reglages.valider(brut)


def test_quinze_relais_au_plus():
    quinze = {f"r{i}": {"canal": i % 8, "tenue_ms": 500, "actif": "haut"} for i in range(15)}
    with pytest.raises(reglages.ReglagesError):    # canaux partagés au-delà de 8
        reglages.valider(_avec(**quinze))
    assert reglages.RELAIS_MAX == 15
    seize = {f"r{i}": {"canal": 0, "tenue_ms": 500, "actif": "haut"} for i in range(16)}
    with pytest.raises(reglages.ReglagesError, match="15 au plus"):
        reglages.valider(_avec(**seize))


@pytest.mark.parametrize("brut", [
    {"audio": {"audios_dir": "medias/audios", "manifeste": "/m.json"}, "relais": {"pcf8574_adresse": 32}},
    {"audio": {"audios_dir": "/a"}, "relais": {"pcf8574_adresse": 32}},
    {"audio": {"audios_dir": "/a", "manifeste": "/m.json"}, "relais": {}},
    {"audio": {"audios_dir": "/a", "manifeste": "/m.json"}, "relais": {"pcf8574_adresse": 32}, "volume": 3},
    [],
])
def test_formes_refusees(brut):
    with pytest.raises(reglages.ReglagesError):
        reglages.valider(brut)


def test_fichier_illisible(tmp_path):
    with pytest.raises(reglages.ReglagesError, match="illisibles"):
        reglages.charger(tmp_path / "absent.yaml")
    (tmp_path / "casse.yaml").write_text("audio: [", encoding="utf-8")
    with pytest.raises(reglages.ReglagesError):
        reglages.charger(tmp_path / "casse.yaml")


def test_manifeste_du_depot_lu():
    durees = reglages.charger_manifeste(MONO / "data" / "json" / "audios-prives.json")
    # 257 au 28/11, 238 depuis le ménage du 29/11 (random/, song/ et déchets archivés), 252 avec
    # les 14 sons des huit bugs joués (25/12), 265 avec les 13 des quatre partitions (26/12), 267 avec les 2 danses (27/12).
    assert len(durees) == 267
    assert durees["bugs-joues/begaiement.wav"] == 2160
    # 219 mp3 sans durée au manifeste (236 au 28/11) -> None (durée inconnue), pas un refus.
    assert sum(d is None for d in durees.values()) == 219
    assert durees["didier20/Je-sens-plus-rien.mp3"] is None


@pytest.mark.parametrize("contenu", [
    "pas du json", json.dumps({"version": 2, "audios": {}}), json.dumps({"version": 1}),
    json.dumps({"version": 1, "audios": {"a.wav": {"duree_s": "2"}}}),
    json.dumps({"version": 1, "audios": {"a.wav": {"duree_s": -1}}}),
    json.dumps({"version": 1, "audios": {"a.wav": {"taille": 3}}}),
    json.dumps({"version": 1, "audios": {"a.wav": 2.0}}),
])
def test_manifeste_refuse(tmp_path, contenu):
    f = tmp_path / "m.json"
    f.write_text(contenu, encoding="utf-8")
    with pytest.raises(reglages.ReglagesError):
        reglages.charger_manifeste(f)


def test_yaml_hexadecimal_lu_en_entier(tmp_path):
    # Piège YAML : « 0x20 » doit rester l'entier 32 (YAML 1.1 de PyYAML), pas une chaîne.
    assert yaml.safe_load("a: 0x20") == {"a": 32}


def test_duree_arrondie_a_la_ms(tmp_path):
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"version": 1, "audios": {"a.wav": {"duree_s": 1.9996}}}), encoding="utf-8")
    assert reglages.charger_manifeste(f) == {"a.wav": 2000}


def test_charger_config_rend_reglages_puis_manifeste(tmp_path):
    """Bilan L3d : ce que theatre_gabarit.noeud lit AVANT le pilote, passé à la fabrique."""
    m = tmp_path / "m.json"
    m.write_text(json.dumps({"version": 1, "audios": {"a.wav": {"duree_s": 2.0}}}), encoding="utf-8")
    f = tmp_path / "sono.yaml"
    f.write_text(f"audio: {{audios_dir: /a, manifeste: {m}}}\nrelais: {{pcf8574_adresse: 0x20}}\n",
                 encoding="utf-8")
    assert reglages.charger_config(f) == ({"audio": {"audios_dir": "/a", "manifeste": str(m)},
                                           "relais": {"pcf8574_adresse": 32}}, {"a.wav": 2000})
    m.unlink()
    with pytest.raises(reglages.ReglagesError, match="manifeste illisible"):
        reglages.charger_config(f)
