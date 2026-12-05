"""Lot L3a (28/11) — tuile « Appareils » de la page scène : jugement pur (didier_web.panneau_appareils).

Spec docs/spec-L3-gabarit-sono.md décisions 18-19. Valeurs GRAVÉES (jamais recalculées avec la
fonction testée) : la ligne rendue est le contrat de la tuile ; fraîcheur à 4,9 / 5,1 s.
"""

import pytest

from didier_web import panneau_appareils as pap

ETAT_SIM = {"v": 1, "appareil": "sono", "pilote": "sim", "sha": "dev", "t_ms": 1764300000000,
            "organes": [{"nom": "audio", "type": "audio", "valeur": "bugs-joues/begaiement.wav",
                         "debut_ms": 1764299999500, "duree_ms": 2160, "sante": "ok"},
                        {"nom": "cut_voice", "type": "relais", "valeur": True, "sante": "ok"}],
            "refus": None}

ETAT_MATERIEL = {"v": 1, "appareil": "sono", "pilote": "materiel", "sha": "0123456789abcdef-dirty",
                 "t_ms": 5,
                 "organes": [{"nom": "audio", "type": "audio", "valeur": "", "debut_ms": None,
                              "duree_ms": None, "sante": "erreur"},
                             {"nom": "cut_voice", "type": "relais", "valeur": False, "sante": "absent"}],
                 "refus": {"code": "audio_absent", "detail": "a/b.mp3", "t_ms": 4}}

LIGNE_SIM = {
    "appareil": "sono", "presence": "vue", "presence_texte": "", "pilote": "sim",
    "pilote_texte": "simulé", "version": {"sha": "dev", "differente": False, "texte": ""},
    "organes": [
        {"nom": "audio", "type": "audio", "actif": True, "texte": "bugs-joues/begaiement.wav",
         "valeur": "bugs-joues/begaiement.wav", "debut_ms": 1764299999500, "duree_ms": 2160,
         "barre": False, "sante_texte": "", "topic_ordre": "sono/audio"},
        {"nom": "cut_voice", "type": "relais", "actif": True, "texte": "cut_voice", "valeur": True,
         "debut_ms": None, "duree_ms": None, "barre": False, "sante_texte": "",
         "topic_ordre": "sono/relais"}],
    "refus_texte": None,
}

# Lot L4a (29/11) : la télécommande, 2e appareil du registre, sans ordre ; ses organes sont des
# TÉMOINS (booléens en lecture seule). Jamais reçue : la ligne vide des appareils absents.
VIDE_TELECOMMANDE = {"appareil": "telecommande", "pilote": None, "pilote_texte": "", "version": None,
                     "organes": [], "refus_texte": None,
                     "presence": "jamais_vue", "presence_texte": "jamais vue"}
ETAT_TELECOMMANDE = {"v": 1, "appareil": "telecommande", "pilote": "sim", "sha": "dev", "t_ms": 7,
                     "organes": [{"nom": "liaison", "type": "temoin", "valeur": True, "sante": "ok"},
                                 {"nom": "manche", "type": "temoin", "valeur": False, "sante": "absent"}],
                     "refus": None}
LIGNE_TELECOMMANDE = {
    "appareil": "telecommande", "presence": "vue", "presence_texte": "", "pilote": "sim",
    "pilote_texte": "simulé", "version": {"sha": "dev", "differente": False, "texte": ""},
    "organes": [
        {"nom": "liaison", "type": "temoin", "actif": True, "texte": "liaison", "valeur": True,
         "debut_ms": None, "duree_ms": None, "barre": False, "sante_texte": "", "topic_ordre": None},
        {"nom": "manche", "type": "temoin", "actif": False, "texte": "manche", "valeur": False,
         "debut_ms": None, "duree_ms": None, "barre": True, "sante_texte": "absent", "topic_ordre": None}],
    "refus_texte": None,
}


def test_ligne_sim_gravee():
    lignes = pap.lignes({"sono/etat": {"msg": ETAT_SIM, "age_s": 0.3}})
    assert lignes == [LIGNE_SIM, VIDE_TELECOMMANDE]
    assert [l["appareil"] for l in lignes] == ["sono", "telecommande"]


def test_ligne_des_temoins_de_la_telecommande_gravee():
    """Un témoin n'a aucun topic d'ordre : la page n'y met aucun bouton."""
    lignes = pap.lignes({"telecommande/etat": {"msg": ETAT_TELECOMMANDE, "age_s": 0.3}})
    assert lignes[1] == LIGNE_TELECOMMANDE


def test_ligne_materiel_sante_refus_version():
    l, tele = pap.lignes({"sono/etat": {"msg": ETAT_MATERIEL, "age_s": 1.0},
                          "deploy_sha": {"msg": "fedcba9876543210", "age_s": 9.0}})
    assert tele == VIDE_TELECOMMANDE and tele["appareil"] == "telecommande"
    assert l["pilote_texte"] == "matériel"
    assert l["version"] == {"sha": "0123456-dirty", "differente": True,
                            "texte": "version différente du robot"}
    assert [(o["texte"], o["actif"], o["barre"], o["sante_texte"]) for o in l["organes"]] == [
        ("silence", False, True, "erreur"), ("cut_voice", False, True, "absent")]
    assert l["refus_texte"] == "refusé : audio_absent — a/b.mp3"


@pytest.mark.parametrize("age, presence, texte", [
    (4.9, "vue", ""), (5.0, "muette", "muette"), (5.1, "muette", "muette"), (None, "muette", "muette")])
def test_fraicheur_a_cinq_secondes(age, presence, texte):
    l, tele = pap.lignes({"sono/etat": {"msg": ETAT_SIM, "age_s": age}})
    assert tele["appareil"] == "telecommande"
    assert (l["presence"], l["presence_texte"]) == (presence, texte)


def test_jamais_vue_et_illisible():
    vide = {"appareil": "sono", "pilote": None, "pilote_texte": "", "version": None,
            "organes": [], "refus_texte": None}
    assert pap.lignes({}) == [dict(vide, presence="jamais_vue", presence_texte="jamais vue"),
                              VIDE_TELECOMMANDE]
    assert pap.lignes({"sono/etat": {"msg": "pas une enveloppe", "age_s": 0.1}}) == [
        dict(vide, presence="illisible", presence_texte="état illisible"), VIDE_TELECOMMANDE]
    assert pap.lignes({"telecommande/etat": {"msg": "pas une enveloppe", "age_s": 0.1}})[1] == dict(
        vide, appareil="telecommande", presence="illisible", presence_texte="état illisible")


@pytest.mark.parametrize("sha, robot, differente", [
    ("abc1234", "abc1234", False),     # même version
    ("abc1234", "def5678", True),      # différente
    ("dev", "def5678", False),         # appareil en sim : jamais « différente »
    ("abc1234", "dev", False),         # robot en sim
    ("abc1234", None, False),          # robot jamais vu
])
def test_version_differente_du_robot(sha, robot, differente):
    topics = {"sono/etat": {"msg": dict(ETAT_SIM, sha=sha), "age_s": 0.0}}
    assert "telecommande/etat" not in topics
    if robot is not None:
        topics["deploy_sha"] = {"msg": robot, "age_s": 0.0}
    assert pap.lignes(topics)[0]["version"]["differente"] is differente


def test_sha_court():
    assert pap.sha_court("7caeecbc1234") == "7caeecb"
    assert pap.sha_court("7caeecbc1234-dirty") == "7caeecb-dirty"
    assert pap.sha_court("dev") == "dev"


def test_etat_hostile_ou_d_un_autre_appareil_illisible_sans_exception():
    """Relecture adverse du 28/11 : rien de ce qui arrive sur sono/etat ne fait lever le panneau."""
    for msg in ("[" * 20000, dict(ETAT_SIM, appareil="lumieres"), dict(ETAT_SIM, v=True),
                {"organes": [[[]]]}, 12, None):
        l, _ = pap.lignes({"sono/etat": {"msg": msg, "age_s": 0.1}})
        assert l["presence"] == "illisible"
        # Même chose sur telecommande/etat, et l'enveloppe de la sono n'y passe pas pour la sienne.
        tele = pap.lignes({"telecommande/etat": {"msg": msg, "age_s": 0.1}})[1]
        assert tele["presence"] == "illisible"


def test_la_boucle_d_etat_du_pont_survit_au_panneau():
    """_state_loop porte aussi « perte d'écriture -> Twist nul » : l'appel au panneau y est gardé."""
    import pathlib as pl
    src = (pl.Path(pap.__file__).parent / "web_bridge_node.py").read_text(encoding="utf-8")
    assert ("        try:\n            lignes_appareils = panneau_appareils.lignes(topics)\n"
            "        except Exception as erreur:  # noqa: BLE001\n") in src


def test_la_page_montre_un_temoin_comme_une_pastille_sans_bouton():
    """Rendu minimal d'un `temoin` (L4a) : la page n'a pas de test JS, on grave ici ce qu'elle lit :
    la même pastille que le relais, et des boutons seulement pour les types audio et relais."""
    import pathlib as pl
    js = (pl.Path(pap.__file__).parent.parent / "static" / "scene_appareils.js").read_text(encoding="utf-8")
    assert 'if (organe.type === "relais" || organe.type === "temoin") {' in js
    assert 'if (organe.type === "audio") {' in js and '} else if (organe.type === "relais") {' in js
