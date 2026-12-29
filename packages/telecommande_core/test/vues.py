"""Les treize vues de référence (les 9 écrans de la maquette de L4a, « conduite », manche armé, de
L4b, et « eteindre », la confirmation de L4d-1c c-3, spec L4 décision 58,
« boutons » et « appui », les boutons du gant, décision 79) : construites par la
LOGIQUE, jamais écrites à la main, à une horloge fixe — test_ecran.py les compare au pixel près aux
PNG de references/ ; `python3 test/vues.py` les REGÉNÈRE (à ne faire qu'en connaissance de cause :
un PNG qui change est un écran qui change, à relire à l'œil avant de commiter)."""
import json
import pathlib
import sys

PKG = pathlib.Path(__file__).resolve().parents[1]
MONO = PKG.parents[1]
for chemin in (PKG, MONO / "packages" / "theatre_contrats", MONO / "packages" / "theatre_gabarit"):
    if str(chemin) not in sys.path:
        sys.path.insert(0, str(chemin))

from telecommande_core import logique  # noqa: E402
from telecommande_core.pilotes import sim  # noqa: E402
from theatre_contrats import objets  # noqa: E402

REFERENCES = pathlib.Path(__file__).resolve().parent / "references"
CONFIG = {"ecran": {"png": ""}, "rendu_ms": 200,
          "manche": {"modele": "boitier", "lineaire_max": 0.25},
          "gant": {"touches": {"suivant": 4, "stop": 1, "stop_impro": 6, "c_est_moi": 7, "bug": 10}}}
FILS = [
    {"nom": "eternel-short", "repliques": [{"label": nom, "audio": f"e/{i}.mp3", "duration": 3000} for i, nom in
                                           enumerate(["appel eternel", "demarrage eternel", "c'est quoi ce merdier",
                                                      "pas gagné", "Vas y commence", "motivation court",
                                                      "transfer impossible", "n'hésitez plus"])]},
    {"nom": "didier20_bis", "repliques": [{"label": "motivation long", "audio": "d/0.mp3"}] * 37},
    {"nom": "grandlieu", "repliques": [{"label": "je recadre", "audio": "g/0.mp3"}] * 8},
    {"nom": "maker_fair", "repliques": [{"label": "intro", "audio": "m/0.mp3"}] * 66},
    {"nom": "pub1", "repliques": [{"label": "voulez vous finir", "audio": "p/0.mp3"}] * 6},
]
CORPS = {"v": 2, "t_ms": 0, "marche": "en_route", "cause": "aucune", "qui_relance": None, "repart_dans_s": None,
         "geste": None, "ici": {"sur": None, "proches": []}, "phrase": "ok"}
T = 1500


def telecommande(seance="en_cours", cause="aucune"):
    tc = logique.Telecommande(sim.fabrique(CONFIG), CONFIG, lambda *a: None, heure=lambda t_ms: "20:32")
    tc.catalogue(json.dumps({"playlists": FILS}), 0)
    for t in (600, 800, 1000):                     # L4d-1a : la liaison (périmée à 2000 : « coupe » à 9000) ;
        tc.battement(t)                            # trois battements : armer les exige (décision 62)
    tc.corps(json.dumps(dict(CORPS, cause=cause)), 1000)
    tc.seance(json.dumps({"seance": seance}), 1000)
    tc.objets(objets.encoder([objets.Objet(id=f"{n}-1", nom=n) for n in
                              ("banc", "grue", "poubelles", "flaque", "éléphant")], None, 1000), 1000)
    tc.i_fil = 2
    return tc


def vues():
    """{nom: vue} — T = 1500 ms, sauf « coupe » : l'écran Conduire, liaison perdue (9000 ms). Depuis
    L4d-1c c-2 (décision 64), plus de voile : la coupure se lit au point rouge et à la 3e ligne."""
    out = {}
    tc = telecommande()
    out["jeu"] = tc.vue(T)
    tc.action("onglet", "ecran", "ordres", T)
    out["ordres"] = tc.vue(T)
    tc.action("choisir", "ecran", 0, T)
    out["cibles"] = tc.vue(T)
    tc.action("onglet", "ecran", "reglages", T)
    out["reglages"] = tc.vue(T)
    tc.action("choisir", "ecran", 0, T)
    out["fils"] = tc.vue(T)
    tc.action("retour", "ecran", None, T)
    tc.action("choisir", "ecran", 3, T)
    out["eteindre"] = tc.vue(T)
    tc.action("retour", "ecran", None, T)
    tc.action("choisir", "ecran", 4, T)
    out["boutons"] = tc.vue(T)
    tc.action("reassigner", "ecran", "suivant", T)
    out["appui"] = tc.vue(T)
    tc.action("onglet", "ecran", "conduire", T)
    out["armer"] = tc.vue(T)
    tc.tic(T)                                      # un rendu : l'écran n'est pas figé
    tc.pilotes.manche.injecter(0.0, 0.0)
    tc.tic(T + 50)                                 # le manche est lu, au centre
    tc.action("armer", "ecran", None, T + 50)
    tc.pilotes.manche.injecter(-0.3, 0.6)          # pousse en avant, un peu à gauche
    tc.tic(T + 100)
    out["conduite"] = tc.vue(T + 100)
    out["pret"] = telecommande(seance="attente").vue(T)
    tc = telecommande(cause="david_stop_console")
    tc.action("onglet", "ecran", "ordres", T)
    out["stop"] = tc.vue(T)
    tc = telecommande()
    tc.action("onglet", "ecran", "conduire", 9000)
    out["coupe"] = tc.vue(9000)
    return out


if __name__ == "__main__":
    from telecommande_core import ecran
    REFERENCES.mkdir(exist_ok=True)
    for nom, vue in vues().items():
        ecran.rendre(vue).save(REFERENCES / f"{nom}.png")
        print("écrit", REFERENCES / f"{nom}.png")
