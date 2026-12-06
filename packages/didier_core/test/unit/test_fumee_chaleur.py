"""Pauses de chaleur et bilan thermique de la fumée (06/12, décision de David après la nuit du 06/12 :
départ à 73 °C, 88 °C pendant `namespace`, tout le reste sauté). Jamais d'impasse : on attend et on
reprend. Thermomètre et horloge factices (le `Faux` du programme) ; valeurs GRAVÉES.
"""
import json
import re

import pytest

# D'abord le module du programme : il pose machines/sim dans le chemin (et prête Faux et ses fixtures).
from test.unit.test_fumee_programme import (PLAN, Faux, FauxProc, _appels, _banc_ppc, asus, banc, contexte,  # noqa: F401 (fixtures)
                                            ppc, statuts)
from fumee import __main__ as programme, epreuve, gardiens, plan as plans, rapport  # noqa: E402

fp = rapport.fp
REGIME = {"profil": "balanced", "courbe": True, "coeurs": "8-15"}


def _journal(tmp_path):
    lignes = (tmp_path / "etat" / "journal.log").read_text(encoding="utf-8").splitlines()
    return [re.sub(r"[0-9]{2}:[0-9]{2}:[0-9]{2}", "HH:MM:SS", l.split(" ", 1)[1]) for l in lignes
            if l.split(" ", 1)[1].startswith("chaleur ")]


# --- Seuils (purs) --------------------------------------------------------------------------

def test_seuils_graves():
    assert (gardiens.ENTRE_C, gardiens.FRAIS_C, gardiens.CHAUD_C, gardiens.ARRET_C) == (80.0, 70.0, 85.0, 88.0)
    assert gardiens.ATTENTE_FRAIS_S == 1200 and gardiens.PART_PAUSES_MAX == 0.10
    assert gardiens.PERIODE_S == 1   # T76 (06/12) : 5 s laissaient passer un saut de moins de 85 à 88 °C


def test_saut_de_84_a_89_en_5_s_pris_par_le_gardien_des_85(tmp_path):
    """T76, la nuit du 06/12 : 84 °C, puis 86 °C 2 s plus tard, puis 89 °C 5 s après le lancement.
    Relevé toutes les secondes : l'épreuve est interrompue à 86 °C (invalide, rejouée), la fumée
    continue. Relevé toutes les 5 s : le 1er relevé chaud était déjà 89 °C, tout s'arrêtait."""
    lancements = []
    sy = Faux()
    lancer = sy.lancer

    def lancer_long(cmd, journal):   # un script qui tourne 30 s (assez pour que le PC chauffe)
        lancer(cmd, journal)
        lancements.append(sy.t)
        return FauxProc(0, tours=30)
    sy.lancer = lancer_long

    def thermo(sy):
        if sy.en_cours != "validate-namespace.sh" or len(lancements) != 1:
            return 60.0
        ecoule = sy.t - lancements[0]
        return 84.0 if ecoule < 2 else 86.0 if ecoule < 5 else 89.0
    sy.chaud = thermo
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, plans.choisir(PLAN, ["namespace"]))
    assert statuts(r)["namespace"] == "vert" and r[-1]["detail"] == "vert — après 1 rejeu(x)"
    assert "chaleur HH:MM:SS : « namespace » interrompue à 86 °C" in _journal(tmp_path)
    assert not any(e["type"] == "arret" for e in f.evenements) and f.max_c == 86.0


@pytest.mark.parametrize("t, entamee, rejeu, voulu", [
    (None, False, False, None),
    (70.0, False, False, None),                 # pas AU-DESSUS de 70 : on part
    (70.5, False, False, ("depart", 70.0)),
    (73.0, False, False, ("depart", 70.0)),     # la nuit du 06/12
    (80.0, True, False, None),                  # pas au-dessus de 80 : on enchaîne
    (80.5, True, False, ("entre", 70.0)),
    (65.0, True, False, None),
    (50.0, True, True, ("rejeu", 70.0)),        # un rejeu passe toujours par refroidir
    (None, True, True, ("rejeu", 70.0)),
])
def test_pause_voulue(t, entamee, rejeu, voulu):
    assert gardiens.pause_voulue(t, entamee, rejeu) == voulu


@pytest.mark.parametrize("t, attendu", [(84.9, None), (85.0, "chaud"), (87.9, "chaud"), (88.0, "arret")])
def test_chaleur_inchangee(t, attendu):
    assert gardiens.chaleur(t) == attendu


class _F:
    """Un contexte réduit à ce que lit refroidir : thermomètre (suite de valeurs) et horloge."""

    def __init__(self, valeurs):
        self.valeurs, self.pauses = list(valeurs), 0
        self.sy = type("Sy", (), {})()
        self.sy.t = 0.0
        self.sy.horloge = lambda: self.sy.t

    def temperature(self):
        return self.valeurs.pop(0) if len(self.valeurs) > 1 else self.valeurs[0]

    def pause(self, s):
        self.pauses += 1
        self.sy.t += s


def test_refroidir_repart_strictement_sous_le_seuil():
    f = _F([72.0, 70.0, 69.9])
    assert gardiens.refroidir(f) is True and f.pauses == 2   # 70,0 n'est pas « sous 70 »


def test_refroidir_plafonne_a_20_minutes():
    f = _F([75.0])
    assert gardiens.refroidir(f) is False
    assert (f.sy.t, f.pauses) == (1200.0, 80)



# --- Bilan (pur) ----------------------------------------------------------------------------

def _pause(quand, duree_s):
    return {"type": "fin_pause", "quand": quand, "avant": "x", "c": 69.0, "duree_s": duree_s, "ok": True}


def test_bilan_efficace_et_ses_mesures():
    ev = [{"type": "depart", "c": 55.0}, _pause("entre", 60), _pause("entre", 39)]
    b = gardiens.bilan(ev, 83.0, 1000, 0.91, REGIME)
    assert b == {"verdict": "efficace", "recommandation": None, "depart_c": 55.0, "max_c": 83.0,
                 "pauses": {"depart": {"nombre": 0, "duree_s": 0}, "entre": {"nombre": 2, "duree_s": 99},
                            "rejeu": {"nombre": 0, "duree_s": 0}},
                 "pause_s": 99, "part_pauses": 0.099, "rejeux_thermiques": [], "plafond": False, "arret_88": False,
                 "regime": {"profil": "balanced", "courbe": True, "coeurs": "8-15"}, "rtf_min_lu": 0.91}


def test_bilan_a_surveiller_a_10_pourcent_de_pauses():
    b = gardiens.bilan([{"type": "depart", "c": 73.0}, _pause("depart", 100)], 80.0, 1000, None, REGIME)
    assert (b["verdict"], b["part_pauses"], b["recommandation"]) == ("à surveiller", 0.1, None)


@pytest.mark.parametrize("issue", ["vert", "rouge"])
def test_bilan_rejeu_thermique_mene_a_son_terme_a_surveiller(issue):
    # rouge au rejeu : la chaleur n'y est pour rien (compteur faux), la stratégie a tenu
    ev = [{"type": "fin_rejeu", "id": "a1", "rejeux": 1, "issue": issue}]
    b = gardiens.bilan(ev, 86.0, 1000, 0.9, REGIME)
    assert b["verdict"] == "à surveiller" and b["rejeux_thermiques"] == [{"id": "a1", "rejeux": 1, "issue": issue}]


@pytest.mark.parametrize("ev, reco", [
    ([{"type": "fin_rejeu", "id": "a1", "rejeux": 2, "issue": "invalide"}],
     "« a1 » chauffe à chaque essai : épreuve qui chauffe toujours, moins de cœurs pour la sim"),
    ([{"type": "plafond", "avant": "a1", "sous_c": 70.0, "c": 74.0}],
     "PC pas redescendu sous 70 °C en 20 min avant « a1 » : ventilateurs (courbe forte posée ?) ou moins de cœurs pour la sim"),
    ([{"type": "arret", "id": "namespace", "c": 88.0}],
     "88 °C atteint pendant « namespace » : seuil de pause plus bas (entre épreuves, 80 °C) ou départ plus froid (70 °C)"),
    # plusieurs causes : le plafond d'abord (le PC ne refroidit plus), puis l'arrêt
    ([{"type": "arret", "id": "a1", "c": 88.0}, {"type": "plafond", "avant": "a1", "sous_c": 70.0, "c": 74.0}],
     "PC pas redescendu sous 70 °C en 20 min avant « a1 » : ventilateurs (courbe forte posée ?) ou moins de cœurs pour la sim"),
])
def test_bilan_a_adapter_avec_sa_recommandation(ev, reco):
    b = gardiens.bilan(ev, 88.0, 1000, 0.9, REGIME)
    assert (b["verdict"], b["recommandation"]) == ("à adapter", reco)


def test_bilan_sans_thermometre_non_mesure():
    assert gardiens.bilan([], None, 1000, None, REGIME)["verdict"] == "non mesuré"


# --- La fumée, de bout en bout (Faux) ---------------------------------------------------------

def _refroidit(depart, plancher, par_minute):
    """Le paquet descend de `par_minute` °C par minute d'horloge factice, jusqu'au plancher."""
    return lambda sy: max(plancher, depart - par_minute * sy.t / 60)


def test_depart_a_73_degres_attend_70_puis_joue(tmp_path):
    sy = Faux(chaud=_refroidit(73.0, 50.0, 1.0))
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, plans.choisir(PLAN, ["namespace"]))
    assert statuts(r) == {"image": "vert", "demarrage": "vert", "rtf": "vert", "namespace": "vert"}
    assert _journal(tmp_path) == [
        "chaleur HH:MM:SS : départ de la fumée à 73 °C",
        "chaleur HH:MM:SS : refroidissement au départ avant « image » : 73 °C → 70 °C",
        "chaleur HH:MM:SS : fin du refroidissement avant « image » : 69.8 °C en 3 min 15 s"]
    assert [e["type"] for e in f.evenements] == ["depart", "debut_pause", "fin_pause"]


def test_entre_deux_epreuves_au_dessus_de_80_la_sim_est_arretee_et_le_pc_attendu(tmp_path):
    # 82 °C tant que la sim tourne après namespace, 65 °C sim arrêtée : la pause baisse la charge.
    sy = Faux(chaud=lambda sy: 82.0 if sy.sim_up and "validate-namespace.sh" in sy.lances else 55.0)
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, plans.choisir(PLAN, ["namespace", "catalogue"]))
    assert statuts(r)["catalogue"] == "vert"
    assert sy.lances == ["validate-namespace.sh", "validate-catalogue.sh"]
    assert len(sy.ups()) == 2   # sim arrêtée pour la pause, sim neuve pour catalogue
    assert _journal(tmp_path) == [
        "chaleur HH:MM:SS : départ de la fumée à 55 °C",
        "chaleur HH:MM:SS : refroidissement entre deux épreuves avant « catalogue » : 82 °C → 70 °C",
        "chaleur HH:MM:SS : fin du refroidissement avant « catalogue » : 55 °C en 0 min 00 s"]


def test_a_80_degres_entre_deux_epreuves_on_enchaine(tmp_path):
    sy = Faux(chaud=lambda sy: 80.0 if "validate-namespace.sh" in sy.lances else 55.0)
    epreuve.derouler(contexte(tmp_path, sy), plans.choisir(PLAN, ["namespace", "catalogue"]))
    assert len(sy.ups()) == 1


def _chaud_pendant(script, fois, sinon=60.0):
    return lambda sy: 86.0 if sy.en_cours == script and sy.lances.count(script) <= fois else sinon


def test_rejeu_thermique_au_journal_et_au_bilan(tmp_path):
    sy = Faux(chaud=_chaud_pendant("validate-jeu-a1.sh", 1))
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, plans.choisir(PLAN, ["a1"]))
    assert r[-1]["statut"] == "vert" and r[-1]["detail"] == "vert — après 1 rejeu(x)"
    assert _journal(tmp_path) == [
        "chaleur HH:MM:SS : départ de la fumée à 60 °C",
        "chaleur HH:MM:SS : « a1 » interrompue à 86 °C",
        "chaleur HH:MM:SS : « a1 » rejouée (1/2) : sim arrêtée, refroidissement puis sim neuve",
        "chaleur HH:MM:SS : « a1 » après 1 rejeu(x) thermique(s) : vert"]
    b = gardiens.bilan(f.evenements, f.max_c, 1000, f.rtf_bas, REGIME)
    assert (b["verdict"], b["max_c"], b["rejeux_thermiques"]) == ("à surveiller", 86.0,
                                                                  [{"id": "a1", "rejeux": 1, "issue": "vert"}])
    assert b["rtf_min_lu"] == 0.95



def test_rejeu_a_70_degres_tout_juste_attend(tmp_path):
    """70,0 °C n'est pas « sous 70 » : la pause avant rejeu a lieu, et se dit au journal."""
    apres = []

    def thermo(sy):
        if sy.en_cours == "validate-jeu-a1.sh" and sy.lances.count("validate-jeu-a1.sh") == 1:
            return 86.0
        if sy.tues and len(apres) < 2:   # les deux relevés d'avant rejeu (_jouer, puis _pause)
            apres.append(1)
            return 70.0
        return 60.0
    sy = Faux(chaud=thermo)
    epreuve.derouler(contexte(tmp_path, sy), plans.choisir(PLAN, ["a1"]))
    assert "chaleur HH:MM:SS : refroidissement avant rejeu avant « a1 » : 70 °C → 70 °C" in _journal(tmp_path)

def test_rejeu_thermique_echoue_a_adapter(tmp_path):
    sy = Faux(chaud=_chaud_pendant("validate-jeu-a1.sh", 99))
    f = contexte(tmp_path, sy)
    epreuve.derouler(f, plans.choisir(PLAN, ["a1"]))
    b = gardiens.bilan(f.evenements, f.max_c, 1000, f.rtf_bas, REGIME)
    assert b["verdict"] == "à adapter"
    assert b["rejeux_thermiques"] == [{"id": "a1", "rejeux": 2, "issue": "invalide"}]


def test_plafond_avant_un_rejeu_invalide_explicite(tmp_path):
    # 86 pendant a1, 75 ensuite (jamais sous 70) : l'attente du rejeu atteint son plafond.
    sy = Faux(chaud=lambda sy: 55.0 if "validate-jeu-a1.sh" not in sy.lances else
              86.0 if sy.en_cours == "validate-jeu-a1.sh" else 75.0)
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, plans.choisir(PLAN, ["a1"]))
    assert sy.lances == ["validate-jeu-a1.sh"]
    assert r[-1]["detail"] == ("invalide : chaleur, PC pas redescendu sous 70 °C en 20 min (ventilateur en panne ?)"
                               " — après 1 rejeu(x)")
    assert _journal(tmp_path)[-3:] == [
        "chaleur HH:MM:SS : fin du refroidissement avant « a1 » : 75 °C en 20 min 00 s",
        "chaleur HH:MM:SS : plafond d'attente atteint avant « a1 » : pas sous 70 °C en 20 min 00 s (ventilateur ?)",
        "chaleur HH:MM:SS : « a1 » après 1 rejeu(x) thermique(s) : invalide"]
    assert gardiens.bilan(f.evenements, f.max_c, 3000, None, REGIME)["plafond"] is True


def test_plafond_au_depart(tmp_path):
    sy = Faux(chaud=lambda sy: 75.0)
    r = epreuve.derouler(contexte(tmp_path, sy), plans.choisir(PLAN, ["namespace"]))
    assert r[0]["statut"] == "invalide"
    assert r[0]["detail"] == "invalide : chaleur, PC pas redescendu sous 70 °C en 20 min (ventilateur en panne ?)"
    assert statuts(r)["namespace"] == "non_lance" and sy.lances == []


def test_88_degres_arrete_tout_et_s_ecrit(tmp_path):
    sy = Faux(chaud=lambda sy: 88.5 if sy.en_cours == "validate-namespace.sh" else 55.0)
    f = contexte(tmp_path, sy)
    r = epreuve.derouler(f, plans.choisir(PLAN, ["namespace", "catalogue"]))
    assert statuts(r)["catalogue"] == "non_lance" and "validate-catalogue.sh" not in sy.lances
    assert _journal(tmp_path)[-1] == "chaleur HH:MM:SS : 88.5 °C pendant « namespace » : arrêt de toute la fumée"
    b = gardiens.bilan(f.evenements, f.max_c, 1000, None, REGIME)
    assert (b["verdict"], b["arret_88"], b["max_c"]) == ("à adapter", True, 88.5)


# --- Page, résultat, historique -----------------------------------------------------------------

def test_bilan_dans_resultat_page_et_historique(banc):
    sy, tmp_path = banc
    sy.chaud = _refroidit(73.0, 50.0, 1.0)
    assert programme.main(["--epreuves", "edition"], sy=sy) == 0
    res = json.loads(next((tmp_path / "brut").glob("*/resultat.json")).read_text())
    th = res["thermique"]
    assert (th["verdict"], th["depart_c"], th["pauses"]["depart"]) == ("à surveiller", 73.0,
                                                                       {"nombre": 1, "duree_s": 195})
    page = (tmp_path / "pages" / res["page"]).read_text()
    assert "<h2>Bilan thermique : à surveiller</h2>" in page
    mesures = re.search(r'<p class="meta">Hors verdict\. (.*?)<br>', page).group(1)
    assert mesures == ("départ 73 °C · maximum 73 °C · régime : profil aucun, courbe forte des ventilateurs non "
                       "posée, cœurs de la sim aucun · RTF minimal lu 0.950")
    ligne = json.loads((tmp_path / "pages" / "historique.jsonl").read_text().splitlines()[-1])
    assert ligne["thermique"] == {"verdict": "à surveiller", "depart_c": 73.0, "max_c": 73.0, "pause_s": 195,
                                  "part_pauses": 0.92, "rejeux": 0, "arret_88": False}   # 195 s sur 212 (horloge factice ;
    # 220 jusqu'au 06/12 : les deux relevés de l'épreuve sont passés de 5 s à 1 s, T76)
    assert res["verdict"] == "vert"   # le bilan n'entre pas dans le verdict


def test_page_a_adapter_dit_la_recommandation():
    th = gardiens.bilan([{"type": "arret", "id": "namespace", "c": 88.0}], 88.0, 1000, None, REGIME)
    html = fp._bilan_thermique(th)
    assert "<h2>Bilan thermique : à adapter</h2>" in html
    assert "à adapter : 88 °C atteint pendant « namespace »" in html
    assert fp._bilan_thermique(None) == ""


def test_historique_relu_garde_le_resume_tel_quel():
    resume = {"verdict": "efficace", "depart_c": 55.0, "max_c": 80.0, "pause_s": 0, "part_pauses": 0.0,
              "rejeux": 0, "arret_88": False}
    ligne = json.loads(fp.ligne_historique({"id": "x", "epreuves": {}, "thermique": resume}))
    assert ligne["thermique"] == resume and list(ligne)[-1] == "thermique"


def test_regime_sobre_au_bilan_et_a_la_page(banc, ppc, asus):
    # 06/12 : 84 °C pendant l'épreuve, jamais de bascule vers performance ; le régime est dit.
    sy, tmp_path = _banc_ppc(banc, ppc, lambda sy: 84.0 if sy.en_cours == "validate-data-edit.sh" else 55.0, asus)
    sy.env["FUMEE_COEURS"] = "8-15"
    assert programme.main(["--epreuves", "edition"], sy=sy) == 0
    assert "set performance" not in _appels(tmp_path)
    res = json.loads(next((tmp_path / "brut").glob("*/resultat.json")).read_text())
    th = res["thermique"]
    assert (th["regime"], th["max_c"], th["verdict"]) == (REGIME, 84.0, "efficace")
    assert "bascules_profil" not in th
    page = (tmp_path / "pages" / res["page"]).read_text()
    assert ("régime : profil balanced, courbe forte des ventilateurs posée, cœurs de la sim 8-15") in page
