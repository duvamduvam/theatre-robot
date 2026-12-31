"""Tests de didier_vision/ai/outils.py — les outils de la bouche (lot S4-a, 08/12). Module PUR.

Gravé : la liste fermée (§4.1 de l'étude S4), son étalonnage (banc S4-0, note ¹), la traduction
de chaque appel en demande du contrat chat_move, la lecture au fil de l'eau de `dire.texte`, et
l'historique au format de l'API. Valeurs attendues écrites en dur.
"""
import json

import pytest

from didier_vision.ai import outils


def test_liste_fermee_des_outils():
    assert [o["name"] for o in outils.OUTILS_GESTES] == [
        "aller_voir", "faire_le_tour", "tourner_vers", "tourner", "avancer", "regarder",
        "s_arreter", "repartir"]
    assert outils.EMOTIONS == ("happy", "love", "surprise", "neutral", "sad", "disgust", "anger")
    for o in outils.OUTILS_GESTES + [outils.outil_dire(True)]:
        assert o["input_schema"]["additionalProperties"] is False


def test_etalonnage_repris_du_prompt_de_prod():
    """Banc S4-0, note ¹ : sans étalonnage, « avance un peu » donnait 3 m et « c'est quoi ce
    panneau ? » un aller_voir. Les distances sont dans `avancer`, le recul et les questions dans
    la consigne générale."""
    desc = {o["name"]: o["description"] for o in outils.OUTILS_GESTES}
    assert "« avance un peu » = 1" in desc["avancer"] and "« avance » = 3" in desc["avancer"]
    assert "Reculer" in outils.CONSIGNE_OUTILS and "il ne sait pas" in outils.CONSIGNE_OUTILS
    assert "pour répondre à une question : `dire`" in outils.CONSIGNE_OUTILS


def test_une_question_n_est_pas_une_demande_de_geste():
    """Banc de cohérence de S4-a (relecture Fable, C2) : « qu'est-ce que tu vois devant toi ? »,
    « tu la vois, la flaque ? » et « tu as vu la grue ? » rendaient tourner_vers 6 fois sur 6 —
    tourner_vers disait « dès que tu connais le nom de ce qu'on veut que tu voies », regarder
    donnait « tu as vu ? » en exemple."""
    desc = {o["name"]: o["description"] for o in outils.OUTILS_GESTES}
    assert "quand on te demande" in desc["tourner_vers"]
    assert "tu as vu" not in desc["regarder"]
    assert "pour répondre à une question : `dire`" in outils.CONSIGNE_OUTILS


def test_un_objet_absent_ne_se_remplace_pas():
    """Banc S4-0 : « regarde le tabouret » donnait regarder(table_basse). La consigne est dans le
    champ de chaque outil qui nomme un objet."""
    champs = [o["input_schema"]["properties"].get("objet") or o["input_schema"]["properties"].get("cible")
              for o in outils.OUTILS_GESTES if o["name"] in
              ("aller_voir", "faire_le_tour", "tourner_vers", "regarder")]
    assert len(champs) == 4
    for c in champs:
        assert "si la chose n'y est pas" in c["description"] and "tel quel" in c["description"]


@pytest.mark.parametrize("nom, entree, attendu", [
    ("aller_voir", {"objet": " anneaux "}, {"cmd": "aller_voir", "objet": "anneaux", "origine": "david"}),
    ("faire_le_tour", {"objet": "poubelle_tri", "sens": "droite"},
     {"cmd": "tour_de", "objet": "poubelle_tri", "sens": "droite", "origine": "david"}),
    ("tourner_vers", {"objet": "banc"}, {"cmd": "tourner_vers", "objet": "banc", "origine": "david"}),
    ("tourner", {"cote": "gauche"}, {"cmd": "tourner", "angle_deg": 90, "origine": "david"}),
    ("tourner", {"cote": "droite"}, {"cmd": "tourner", "angle_deg": -90, "origine": "david"}),
    ("tourner", {"cote": "un_peu_droite"}, {"cmd": "tourner", "angle_deg": -30, "origine": "david"}),
    ("tourner", {"cote": "un_peu_gauche"}, {"cmd": "tourner", "angle_deg": 30, "origine": "david"}),
    ("tourner", {"cote": "droite", "degres": 45}, {"cmd": "tourner", "angle_deg": -45, "origine": "david"}),
    ("tourner", {"cote": "un_peu_gauche", "degres": 10.5}, {"cmd": "tourner", "angle_deg": 10.5, "origine": "david"}),
    ("tourner", {"cote": "gauche", "degres": 180}, {"cmd": "tourner", "angle_deg": 180, "origine": "david"}),
    ("tourner", {"cote": "gauche", "degres": None}, {"cmd": "tourner", "angle_deg": 90, "origine": "david"}),
    ("tourner", {"cote": "demi_tour", "degres": 90}, {"cmd": "tourner", "angle_deg": 180, "origine": "david"}),
    ("tourner", {"cote": "demi_tour"}, {"cmd": "tourner", "angle_deg": 180, "origine": "david"}),
    ("avancer", {"metres": 1}, {"cmd": "avancer", "metres": 1, "origine": "david"}),
    ("avancer", {"metres": 5}, {"cmd": "avancer", "metres": 5, "origine": "david"}),
    ("repartir", {}, {"cmd": "go", "origine": "david"}),
    ("regarder", {"cible": "banc"}, {"cmd": "pause", "origine": "david", "objet": "banc"}),
    ("regarder", {"cible": "tabouret"}, {"cmd": "pause", "origine": "david", "objet": "tabouret"}),
    # Un arrêt de la bouche est une PROPOSITION (lot S1), quelle que soit l'origine du tour.
    ("s_arreter", {}, {"cmd": "stop", "origine": "didier"}),
])
def test_appel_vers_demande_du_contrat(nom, entree, attendu):
    d = outils.demande(nom, entree, "david")
    assert (d.payload, d.refus) == (attendu, None)


@pytest.mark.parametrize("cible, cote", [("droite", "droite"), ("gauche", "gauche"), ("devant", "devant"),
                                         ("Droite", "droite"), ("moi", "personne")])
def test_regarder_un_cote_est_une_pause_avec_son_cote(cible, cote):
    # S4-b (T100) : la bouche ne tourne plus la tête elle-même ; le sélecteur, seul auteur du
    # regard demandé, lit le côté (« moi » = la personne qu'il voit).
    d = outils.demande("regarder", {"cible": cible}, "david")
    assert (d.payload, d.refus) == ({"cmd": "pause", "origine": "david", "cote": cote}, None)


@pytest.mark.parametrize("nom, entree, raison", [
    ("avancer", {"metres": 0}, "recul"),
    ("avancer", {"metres": -2}, "recul"),
    ("avancer", {"metres": 6}, "hors_bornes"),
    ("avancer", {"metres": True}, "illisible"),
    ("avancer", {"metres": float("nan")}, "illisible"),
    ("aller_voir", {"objet": "  "}, "illisible"),
    ("tourner", {"cote": "derriere"}, "illisible"),
    ("tourner", {"cote": "droite", "degres": 181}, "hors_bornes"),
    ("tourner", {"cote": "droite", "degres": 0}, "illisible"),
    ("tourner", {"cote": "droite", "degres": -45}, "illisible"),
    ("tourner", {"cote": "droite", "degres": float("nan")}, "illisible"),
    ("tourner", {"cote": "droite", "degres": "45"}, "illisible"),
    ("regarder", {}, "illisible"),
    ("voler", {}, "illisible"),
])
def test_appel_hors_contrat_devient_un_refus_jamais_un_geste(nom, entree, raison):
    d = outils.demande(nom, entree, "david")
    assert d.payload is None
    assert d.refus == {"effect": "invalid", "reason": raison, "name": None, "source": "chat"}


def test_tour_sans_sens_par_la_gauche():
    assert outils.demande("faire_le_tour", {"objet": "banc"}, "david").payload["sens"] == "gauche"


def _par_morceaux(json_brut, taille):
    lecteur, sortie = outils.TexteEnFlux(), []
    for i in range(0, len(json_brut), taille):
        sortie.append(lecteur.feed(json_brut[i:i + taille]))
    return sortie


@pytest.mark.parametrize("taille", [1, 2, 3, 7, 1000])
def test_texte_au_fil_de_l_eau_echappements_coupes(taille):
    brut = json.dumps({"emotion": "happy", "texte": "Il a dit \"non\".\nÇa, c'est 😀 *rit* !"},
                      ensure_ascii=True)
    assert "".join(_par_morceaux(brut, taille)) == "Il a dit \"non\".\nÇa, c'est 😀 *rit* !"


def test_texte_rendu_des_qu_il_arrive():
    lecteur = outils.TexteEnFlux()
    assert lecteur.feed('{"emotion": "sad", "te') == ""
    assert lecteur.feed('xte": "Bon') == "Bon"
    assert lecteur.feed('jour.\\') == "jour."
    assert lecteur.feed('u00e9"}') == "é"
    assert lecteur.feed(' "apres": "rien"') == ""


def test_tronque_jamais_un_resultat_ni_didier_en_tete():
    h = [{"role": "user", "content": "A"},
         {"role": "assistant", "content": [{"type": "tool_use", "id": "1", "name": "avancer", "input": {}}]},
         {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "1", "content": "PARTI"}]},
         {"role": "assistant", "content": [{"type": "tool_use", "id": "2", "name": "dire", "input": {}}]},
         {"role": "user", "content": "B"}]
    assert outils.tronque(h, 4) == [{"role": "user", "content": "B"}]
    assert outils.tronque(h, 5) == h
    assert outils.tronque(h, 0) == []


def test_vers_api_resultat_dit_et_fusion():
    messages = [{"role": "user", "content": "A"},
                {"role": "assistant", "content": [{"type": "tool_use", "id": "d1", "name": "dire",
                                                   "input": {"texte": "x"}}]},
                {"role": "user", "content": "B"},
                {"role": "user", "content": "C"}]
    assert outils.vers_api(messages) == [
        {"role": "user", "content": [{"type": "text", "text": "A"}]},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "d1", "name": "dire",
                                           "input": {"texte": "x"}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "d1", "content": "Dit."},
                                     {"type": "text", "text": "B"}, {"type": "text", "text": "C"}]}]


def test_vers_openai_messages():
    tours = [{"role": "user", "content": [{"type": "text", "text": "Va."}]},
             {"role": "assistant", "content": [{"type": "tool_use", "id": "g", "name": "aller_voir",
                                                "input": {"objet": "banc"}}]},
             {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "g", "content": "PARTI"},
                                          {"type": "text", "text": "(rappel)"}]}]
    assert outils.vers_openai_messages("SYS", tours) == [
        {"role": "system", "content": "SYS"},
        {"role": "user", "content": "Va."},
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": "g", "type": "function", "function": {"name": "aller_voir",
                                                         "arguments": '{"objet": "banc"}'}}]},
        {"role": "tool", "tool_call_id": "g", "content": "PARTI"},
        {"role": "user", "content": "(rappel)"}]
