"""Contrat de l'improvisation (lot I0, theatre_contrats.impro) : sorties de fil GRAVÉES en
littéral, chaque décodeur nourri de payloads hostiles (il ne lève jamais, il rend le sens sûr)."""
import json

import pytest

from theatre_contrats import impro


# ---------------------------------------------------------------- jeu/impro
def test_commande_encodee_en_json_chaine():
    assert impro.encoder_commande("on") == '"on"'
    assert impro.encoder_commande("off") == '"off"'
    with pytest.raises(ValueError):
        impro.encoder_commande("ON")


@pytest.mark.parametrize("brut,attendu", [
    ('"on"', "on"), ('"off"', "off"), ("on", "on"), ("off", "off"),   # JSON ou tapé à la main
    (" ON ", "on"), ('"Off"', "off"),
    ('"marche"', None), ("true", None), ("null", None), ("", None), ("[", None),
    ('{"impro": "on"}', None), (None, None), (b'"on"', None),
])
def test_commande_decodee(brut, attendu):
    assert impro.decoder_commande(brut) == attendu


# ---------------------------------------------------------------- jeu/impro_state
def test_etat_encode_grave():
    assert impro.encoder_etat("off", "demarrage", 0) == '{"impro": "off", "cause": "demarrage", "t_ms": 0}'
    assert impro.encoder_etat("on", "cmd", 1234) == '{"impro": "on", "cause": "cmd", "t_ms": 1234}'


@pytest.mark.parametrize("args", [("on", "inconnue", 0), ("allume", "cmd", 0), ("on", "cmd", -1),
                                  ("on", "cmd", 1.5), ("on", "cmd", True)])
def test_etat_encodeur_refuse(args):
    with pytest.raises(ValueError):
        impro.encoder_etat(*args)


def test_le_battement_et_la_peremption_graves():
    assert (impro.PERIODE_MAX_S, impro.PEREMPTION_S) == (2.0, 3.0)
    assert impro.encore_allumee(10.0, 13.0) is True
    assert impro.encore_allumee(10.0, 13.01) is False
    assert impro.encore_allumee(None, 0.0) is False


def test_les_causes_et_etats_graves():
    assert impro.CAUSES == ("demarrage", "cmd", "stop_contenus", "sans_superviseur", "e_stop", "corps_sur")
    assert impro.ETATS == ("on", "off")


def test_etat_decode_aller_retour():
    e = impro.decoder_etat(impro.encoder_etat("on", "cmd", 99))
    assert e == impro.EtatImpro("on", "cmd", 99)
    assert impro.impro_allumee(e) is True
    assert impro.impro_allumee(impro.decoder_etat('{"impro": "off", "cause": "e_stop", "t_ms": 5}')) is False


@pytest.mark.parametrize("brut", [
    "", "on", '"on"', "[]", '{"impro": "on"}', '{"impro": "on", "cause": "cmd"}',
    '{"impro": "on", "cause": "panne", "t_ms": 1}', '{"impro": "ON", "cause": "cmd", "t_ms": 1}',
    '{"impro": "on", "cause": "cmd", "t_ms": -3}', '{"impro": "on", "cause": "cmd", "t_ms": true}',
    '{"impro": "on", "cause": "cmd", "t_ms": 1.0}', "[" * 100_000,
])
def test_etat_illisible_se_lit_eteint(brut):
    assert impro.decoder_etat(brut) is None
    assert impro.impro_allumee(impro.decoder_etat(brut)) is False


# ---------------------------------------------------------------- jeu/proposition
def test_proposition_encodee_gravee():
    assert impro.encoder_proposition("mise_a_jour", None, " il a dit qu'il était fatigué ") == (
        '{"quoi": "mise_a_jour", "cible": null, "pourquoi": "il a dit qu\'il était fatigué"}')
    assert impro.encoder_proposition("lubie", "banc", "x") == '{"quoi": "lubie", "cible": "banc", "pourquoi": "x"}'
    with pytest.raises(ValueError):
        impro.encoder_proposition("", None, "x")
    with pytest.raises(ValueError):
        impro.encoder_proposition("a" * 65, None, "x")


def test_proposition_de_geste_encodee_gravee():
    assert impro.encoder_proposition("jouer", None, "il rit", 7, {"temps": [{"a": 0, "tete": 9}]}) == (
        '{"quoi": "jouer", "cible": null, "pourquoi": "il rit", "n": 7, "geste": {"temps": [{"a": 0, "tete": 9}]}}')
    for n in (True, 7.0, "7"):
        with pytest.raises(ValueError):
            impro.encoder_proposition("jouer", None, "x", n, {})


def test_proposition_que_le_selecteur_ne_lirait_pas_n_est_pas_encodee():
    def essai(taille):
        return impro.encoder_proposition("jouer", None, "", 7, {"desc": "x" * taille})
    assert len(essai(16305)) == 16384
    for geste in ({"desc": "x" * 16306}, {"desc": "\ud800"}):
        with pytest.raises(ValueError):
            impro.encoder_proposition("jouer", None, "", 7, geste)


def test_proposition_decodee_et_bornee():
    p = impro.decoder_proposition('{"quoi": " coupure ", "cible": 12, "pourquoi": "' + "m" * 300 + '"}')
    assert p == impro.Proposition(quoi="coupure", cible=None, pourquoi="m" * 120)
    assert impro.decoder_proposition('{"quoi": "lubie", "cible": "banc"}') == impro.Proposition("lubie", "banc", "")


@pytest.mark.parametrize("brut", ["", "null", '"coupure"', "{}", '{"quoi": ""}', '{"quoi": 3}',
                                  '{"quoi": "' + "a" * 65 + '"}', '{"cible": "banc"}'])
def test_proposition_sans_quoi_valide_rien_a_peser(brut):
    assert impro.decoder_proposition(brut) is None


# ---------------------------------------------------------------- jeu/repertoire (la palette, lot L3)
PALETTE = {"visage": {"joie": "il rit"}, "lumieres": {"fete": "arc-en-ciel"}, "son": {"a/b.wav": "un « bip »"}}


def test_palette_encodee_gravee_et_relue():
    brut = '{"visage": {"joie": "il rit"}, "lumieres": {"fete": "arc-en-ciel"}, "son": {"a/b.wav": "un « bip »"}}'
    assert impro.encoder_palette(PALETTE) == brut
    assert impro.decoder_palette(brut) == PALETTE


def noms(n, **champs):
    return dict(PALETTE, visage={**{"v{}".format(i): "d" for i in range(n)}, **champs})


@pytest.mark.parametrize("palette", [
    None, [], {}, "x", {"visage": {"joie": "il rit"}, "lumieres": {"fete": "x"}}, dict(PALETTE, tete={"a": "b"}),
    dict(PALETTE, son=[]), noms(0), noms(41), noms(0, **{"a" * 65: "d"}), noms(0, joie="d" * 81), noms(0, joie=""),
    noms(0, joie=3), noms(0, **{" joie": "d"}), noms(0, **{"": "d"}), noms(0, joie="\ud800"),
], ids=lambda p: None)
def test_palette_hors_bornes_l_encodeur_leve_le_decodeur_rend_none(palette):
    with pytest.raises(ValueError):
        impro.encoder_palette(palette)
    assert impro.decoder_palette(json.dumps(palette)) is None


def test_palette_aux_bornes_et_fil_illisible():
    assert len(impro.decoder_palette(json.dumps(noms(40)))["visage"]) == 40
    assert impro.decoder_palette(json.dumps(noms(0, **{"a" * 64: "d" * 80}))) is not None
    for brut in ("", "{", "[" * 100_000, None, 3):
        assert impro.decoder_palette(brut) is None


# ---------------------------------------------------------------- « jouer » un geste composé (lot L2b, 30/12)
def test_proposition_de_geste_decodee_telle_quelle():
    p = impro.decoder_proposition('{"n": 7, "quoi": "jouer", "geste": {"temps": [{"a": 0, "tete": 9}]}, "cible": null}')
    assert p == impro.Proposition("jouer", None, "", 7, {"temps": [{"a": 0, "tete": 9}]})
    for n in ("true", "7.0", '"7"', "null"):
        assert impro.decoder_proposition('{"quoi": "jouer", "n": ' + n + '}').n is None


def test_proposition_de_16_ko_au_plus_en_octets():
    def brut(taille, lettre="x"):
        vide = '{"quoi": "jouer", "x": ""}'
        return vide[:-2] + lettre * ((taille - len(vide)) // len(lettre.encode())) + vide[-2:]
    assert len(brut(16384)) == 16384 and impro.decoder_proposition(brut(16384)) is not None
    assert impro.decoder_proposition(brut(16385)) is None
    assert impro.decoder_proposition(brut(16400, "é")) is None          # 8 213 caractères seulement


def test_proposition_a_demi_caractere_illisible():
    assert impro.decoder_proposition('{"quoi": "jouer", "geste": {"desc": "\\ud800"}}') is None
    assert impro.decoder_proposition('{"quoi": "jouer", "geste": {"desc": "\\ud83d\\ude00"}}').geste == {"desc": "\U0001F600"}


def test_codes_de_refus_d_un_geste_dans_l_ordre():
    assert impro.REFUS_GESTE == ("impro_coupee", "inconnu", "corps", "ordre_david", "calme", "parole", "en_route", "occupe",
                                 "mouvement", "trop_tot")
    assert (impro.COUPE_ORDRE, impro.COUPE_SANS_SUITE, impro.COUPE_INTERROMPU, impro.COUPE_EMPECHE) == (
        "ordre", "sans_suite", "interrompu", "empeche")
