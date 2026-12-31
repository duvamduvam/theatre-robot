"""La bouche aux outils dans le moteur de conversation (lot S4-a, 08/12).

CE QUE CES TESTS GRAVENT (étude etude-s4-regisseur-bouche.md §3.3, §4) : un geste demandé par
outil part au corps AVANT toute parole, et la réponse du corps est le RÉSULTAT de l'outil, en
clair, que la réponse suivante lit ; le regard vers un objet absent est refusé, jamais remplacé
(E1, séance du 06/12) ; un stop n'attend rien ; une continuation ne relance pas la route. Le
cerveau est un faux qui rend des événements d'outils scriptés (aucun réseau).
"""
import time

import pytest

from didier_vision.ai import conversation as conv
from didier_vision.ai import outils
from didier_vision.ai.conversation import ConversationEngine
from didier_vision.ai.move_task import CLOSE_FAILED_DIT, MoveTask
from theatre_contrats.objets import Objet, Tableau

PARTI = "Ton corps a commencé. Ce n'est pas fait : tu sauras la suite."


def _dire(texte, **entree):
    return [outils.Dire(texte), outils.DireFini(dict({"emotion": "happy", "texte": texte}, **entree))]


class _Tour:
    def __init__(self, reponses):
        self._reponses = reponses
        self.resultats = []
        self.clos = False

    def reponse(self):
        yield from (self._reponses.pop(0) if self._reponses else [])

    def resultat(self, phrase):
        self.resultats.append(phrase)

    def clore(self):
        self.clos = True


class _Brain:
    def __init__(self, *reponses):
        self._reponses = list(reponses)
        self.tours = []

    def tour(self, texte, **kwargs):
        t = _Tour(self._reponses)
        self.tours.append((texte, kwargs, t))
        return t


class _Mic:
    sample_rate = 16000

    def start(self):
        pass

    def stop(self):
        pass


class _Tts:
    def __init__(self, journal):
        self._journal = journal

    def synthesize(self, texte):
        self._journal.append(("dit", texte))
        return b"", 22050


class _Player:
    def play(self, pcm, rate):
        pass

    def couper_hors_file(self):
        pass

    def drain(self):
        pass

    def interrupt(self):
        pass


def _moteur(brain, *, reponse_du_corps=None, move_task=None, tableau=None, on_reflect=None, numero_depart=0):
    """Moteur de test : le corps répond `reponse_du_corps(demande)` (None = muet) DANS on_move,
    comme le sélecteur en ~20 ms ; tout est noté dans un seul journal ordonné."""
    journal = []
    moteur = None

    def on_move(demande):
        journal.append(("ordre", demande))
        if reponse_du_corps is not None:
            r = reponse_du_corps(demande)
            if r is not None:
                moteur.note_reponse_corps(dict(r, demande=demande))

    moteur = ConversationEngine(numero_depart=numero_depart,   # T108 : 0 → premier « n » = 1
        mic=_Mic(), vad=None, stt=None, brain=brain, tts=_Tts(journal), player=_Player(),
        publish=lambda msg: journal.append(("pub", msg.topic, msg.payload)),
        on_move=on_move,
        on_reflect=on_reflect, move_task=move_task)
    if tableau is not None:
        moteur.set_objets(tableau)
    return moteur, journal


def _accepte(demande):
    return {"effect": "accepted", "source": "jeu"}


def _ordres(journal):
    return [e[1] for e in journal if e[0] == "ordre"]


def test_tour_sans_geste_une_reponse_dite_et_rangee():
    brain = _Brain(_dire("Salut David."))
    moteur, journal = _moteur(brain)
    assert moteur._speak_reply("Bonjour") is True
    texte, kwargs, tour = brain.tours[0]
    assert (texte, kwargs["mode"]) == ("Bonjour", "humain")
    assert ("dit", "Salut David.") in journal
    assert tour.resultats == [] and tour.clos
    assert [e for e in journal if e[:2] == ("pub", "face")][-1] == ("pub", "face", '"joie"')


def test_le_geste_part_avant_toute_parole_et_le_corps_repond_au_llm():
    brain = _Brain([outils.Geste("aller_voir", {"objet": "anneaux"})], _dire("J'y vais."))
    moteur, journal = _moteur(brain, reponse_du_corps=_accepte)
    moteur._speak_reply("Va voir les anneaux.")
    tour = brain.tours[0][2]
    assert tour.resultats == [PARTI]
    i_ordre = journal.index(("ordre", {"cmd": "aller_voir", "objet": "anneaux", "origine": "david", "n": 1}))
    i_dit = journal.index(("dit", "J'y vais."))
    assert i_ordre < i_dit
    assert [e for e in journal if e[0] == "dit"] == [("dit", "J'y vais.")]


@pytest.mark.parametrize("reponse, phrase", [
    ({"effect": "dropped", "reason": "corps_sur_zone", "source": "jeu"},
     "Refusé : quelque chose est trop près devant toi : tu ne peux pas avancer, mais tu peux te tourner."),
    ({"effect": "dropped", "reason": "arrete", "verrou": "console", "source": "jeu"},
     "Refusé : tu es arrêté par David, et seul un geste de lui te relance, un mot ne suffit pas."),
    ({"effect": "corps_indisponible", "reason": None, "source": "director"},
     "Refusé : ton corps redémarre : il ne peut pas bouger pour l'instant."),
])
def test_refus_du_corps_donne_en_clair(reponse, phrase):
    brain = _Brain([outils.Geste("avancer", {"metres": 3})], _dire("Non."))
    moteur, _ = _moteur(brain, reponse_du_corps=lambda d: reponse)
    moteur._speak_reply("Avance.")
    assert brain.tours[0][2].resultats == [phrase]


def test_corps_muet_la_bouche_doute(monkeypatch):
    monkeypatch.setattr(conv, "ATTENTE_CORPS_S", 0.01)
    brain = _Brain([outils.Geste("tourner", {"cote": "droite"})], _dire("Hm."))
    moteur, journal = _moteur(brain)
    moteur._speak_reply("Tourne à droite.")
    assert _ordres(journal) == [{"cmd": "tourner", "angle_deg": -90, "origine": "david", "n": 1}]
    assert brain.tours[0][2].resultats == ["Ton corps n'a pas répondu : tu ne sais pas s'il a bougé."]


def test_s_arreter_part_tout_de_suite_sans_attendre(monkeypatch):
    monkeypatch.setattr(conv, "ATTENTE_CORPS_S", 30.0)       # une attente ici bloquerait le test
    brain = _Brain([outils.Geste("s_arreter", {})], _dire("Je m'arrête."))
    moteur, journal = _moteur(brain)
    moteur._speak_reply("Stop, attends.")
    assert _ordres(journal) == [{"cmd": "stop", "origine": "didier"}]
    assert brain.tours[0][2].resultats == ["Fait : tu t'arrêtes."]


TABLEAU = Tableau(objets=(
    Objet(id="poi_table", nom="table_basse", distance_m=0.8, azimut_deg=180.0, cote="derriere",
          atteignable=True),
    Objet(id="poi_banc", nom="banc", distance_m=4.0, azimut_deg=20.0, cote="gauche", en_vue=True,
          atteignable=True, tour=True)))


def test_e1_regarder_un_objet_absent_est_refuse_jamais_remplace():
    """Séance du 06/12 : « regarde le tabouret » -> regard vers la table basse. Le tabouret n'est
    pas dans le tableau : la demande n'est pas publiée et la bouche lit le refus."""
    brain = _Brain([outils.Geste("regarder", {"cible": "tabouret"})], _dire("Quel tabouret ?"))
    moteur, journal = _moteur(brain, reponse_du_corps=_accepte, tableau=TABLEAU)
    moteur._speak_reply("Regarde le tabouret, là.")
    assert _ordres(journal) == []
    assert brain.tours[0][2].resultats == ["Refusé : tu ne connais pas d'objet de ce nom ici."]


def test_regarder_un_objet_connu_pivote_le_corps():
    # Séance du 14/12 : « regarde le banc » tournait la tête, inutile (caméra sur le buste) ;
    # un objet connu du tableau devient un `tourner_vers`, pas une pause.
    brain = _Brain([outils.Geste("regarder", {"cible": "banc"})], _dire("Je regarde."))
    moteur, journal = _moteur(brain, reponse_du_corps=_accepte, tableau=TABLEAU)
    moteur._speak_reply("Ah, regarde le banc.")
    assert _ordres(journal) == [
        {"cmd": "tourner_vers", "objet": "banc", "origine": "david", "n": 1, "id": "poi_banc"}]


def test_regarder_un_objet_connu_mais_loin_reste_un_regard():
    # Connu, ni en vue ni à portée : `tourner_vers` y serait refusé (« pas ici »), le regard passe.
    loin = Tableau(objets=(Objet(id="poi_banc", nom="banc", distance_m=17.0, azimut_deg=20.0,
                                 cote="gauche", en_vue=False, atteignable=False),))
    brain = _Brain([outils.Geste("regarder", {"cible": "banc"})], _dire("Je regarde."))
    moteur, journal = _moteur(brain, reponse_du_corps=_accepte, tableau=loin)
    moteur._speak_reply("Il y a une lettre sur le banc, tu pourrais regarder ?")
    assert _ordres(journal) == [{"cmd": "pause", "origine": "david", "objet": "banc", "n": 1}]


def test_tourner_un_peu_a_droite_et_a_gauche():
    for cote, angle in (("un_peu_droite", -30), ("un_peu_gauche", 30)):
        brain = _Brain([outils.Geste("tourner", {"cote": cote})], _dire("Hm."))
        moteur, journal = _moteur(brain, reponse_du_corps=_accepte)
        moteur._speak_reply("Tourne un peu.")
        assert _ordres(journal) == [{"cmd": "tourner", "angle_deg": angle, "origine": "david", "n": 1}]


def test_regarder_a_droite_une_pause_avec_son_cote():
    # S4-b (T100) : le côté va au sélecteur, seul auteur du regard ; la bouche ne tourne plus la tête.
    brain = _Brain([outils.Geste("regarder", {"cible": "droite"})], _dire("Tiens."))
    moteur, journal = _moteur(brain, reponse_du_corps=_accepte)
    moteur._speak_reply("Regarde à droite.")
    assert _ordres(journal) == [{"cmd": "pause", "origine": "david", "cote": "droite", "n": 1}]


def test_avancer_en_arriere_refuse_sans_rien_publier():
    brain = _Brain([outils.Geste("avancer", {"metres": -1})], _dire("Je ne sais pas reculer."))
    moteur, journal = _moteur(brain, reponse_du_corps=_accepte)
    moteur._speak_reply("Recule un peu.")
    assert _ordres(journal) == []
    assert brain.tours[0][2].resultats == ["Refusé : tu ne sais pas reculer."]


def test_refus_du_tableau_ferme_la_tache_sans_le_redire():
    """Lot « réglages de parole » (28/11), gardé : le refus local est déjà dit par la bouche (il est
    le résultat de son outil) ; la tâche se ferme sans continuation qui le redirait."""
    tache = MoveTask()
    brain = _Brain([outils.Geste("faire_le_tour", {"objet": "table_basse", "sens": "gauche"})],
                   _dire("Pas de place."))
    moteur, journal = _moteur(brain, reponse_du_corps=_accepte, tableau=TABLEAU, move_task=tache)
    moteur._reply_with_stage("Fais le tour de la table basse.")
    assert _ordres(journal) == []
    assert brain.tours[0][2].resultats == ["Refusé : il n'y a pas la place d'en faire le tour."]
    assert not tache.is_open() and tache.pop_suite() is None
    assert tache.last_close == CLOSE_FAILED_DIT


def test_continuation_ne_relance_pas_la_route():
    brain = _Brain([outils.Geste("repartir", {})], _dire("C'est fini."))
    moteur, journal = _moteur(brain, reponse_du_corps=_accepte)
    moteur._serve_continuation("Ton dernier geste (avancer de 1,0 m) est fini : tu es arrivé après 1,0 m.",
                               "Ta tâche, demandée par David : « avance ».")
    assert brain.tours[0][1]["mode"] == "suite"
    assert _ordres(journal) == []
    assert brain.tours[0][2].resultats == ["Refusé : ta route reprendra d'elle-même après ton geste."]


def test_tour_spontane_mode_dire_seul():
    brain = _Brain(_dire("Il fait beau."))
    moteur, _ = _moteur(brain)
    moteur._speak_reply("(Silence.)", direction="Parle du temps.", spontaneous=True)
    assert brain.tours[0][1] == {"mode": "spontane", "direction": "Parle du temps."}


def test_demande_au_regisseur_transmise():
    demandes = []
    brain = _Brain(_dire("Je réfléchis.", demande_au_regisseur="  Que voit-il à droite ?  "))
    moteur, _ = _moteur(brain, on_reflect=demandes.append)
    moteur._speak_reply("Qu'est-ce qu'il y a à droite ?")
    assert demandes == ["Que voit-il à droite ?"]


def test_seance_09_12_pas_de_demande_au_regisseur_depuis_un_tour_spontane():
    """Séance du 09/12 (Didier parle à l'éléphant sans s'arrêter) : la demande d'un tour spontané
    relançait le régisseur, qui relançait un tour spontané. Ignorée ; un tour humain qui suit la
    transmet de nouveau."""
    demandes = []
    brain = _Brain(_dire("L'éléphant !", demande_au_regisseur="Que pense David de l'éléphant ?"),
                   _dire("Je réfléchis.", demande_au_regisseur="Que voit-il à droite ?"))
    moteur, _ = _moteur(brain, on_reflect=demandes.append)
    moteur._speak_reply("(Silence.)", direction="Parle de l'éléphant.", spontaneous=True)
    assert demandes == []
    moteur._speak_reply("Qu'est-ce qu'il y a à droite ?")
    assert demandes == ["Que voit-il à droite ?"]


# --- Relecture Fable de S4-a ---------------------------------------------------------------

def test_c3_l_accepted_d_un_stop_ne_passe_pas_pour_la_reponse_au_geste():
    """La réponse du corps est appariée à SA demande : un « accepted » du jeu à un stop (tardif,
    d'une garde précédente) arrivé pendant l'attente n'est pas la réponse au geste ; le vrai
    refus qui suit, si."""
    stop = {"cmd": "stop", "origine": "david"}
    refus = {"effect": "dropped", "reason": "corps_sur_zone", "source": "jeu"}
    brain = _Brain([outils.Geste("avancer", {"metres": 3})], _dire("Bloqué."))
    moteur, journal = _moteur(brain)
    retenues = []

    def on_move(demande):
        # Aucune assertion ici : _emit_move avale les exceptions du callback (ordre perdu, jamais
        # le tour) — on relève, on vérifie après.
        journal.append(("ordre", demande))
        retenues.append(moteur.note_reponse_corps({"effect": "accepted", "source": "jeu", "demande": stop}))
        retenues.append(moteur.note_reponse_corps(dict(refus, demande=demande)))
    moteur._on_move = on_move
    moteur._speak_reply("Avance.")
    assert retenues == [False, True]
    assert brain.tours[0][2].resultats == [
        "Refusé : quelque chose est trop près devant toi : tu ne peux pas avancer, mais tu peux te tourner."]


def test_c3_seule_une_reponse_a_une_autre_demande_le_corps_reste_muet(monkeypatch):
    monkeypatch.setattr(conv, "ATTENTE_CORPS_S", 0.01)
    brain = _Brain([outils.Geste("avancer", {"metres": 1})], _dire("Hm."))
    moteur, _ = _moteur(brain, reponse_du_corps=None)
    moteur._on_move = lambda d: moteur.note_reponse_corps(
        {"effect": "accepted", "source": "jeu", "demande": {"cmd": "go", "origine": "david"}})
    moteur._speak_reply("Avance un peu.")
    assert brain.tours[0][2].resultats == ["Ton corps n'a pas répondu : tu ne sais pas s'il a bougé."]


def test_t105_deux_demandes_identiques_ne_se_confondent_plus(monkeypatch):
    """T105 (seconde relecture Fable de S4-a) : deux « avance d'un mètre » de suite. La réponse
    TARDIVE à la première arrive pendant l'attente de la seconde : avant le numéro, l'égalité de
    `demande` la faisait passer pour la réponse à la seconde. Chaque demande porte son numéro
    (« n », gravé des deux côtés du contrat), les réponses le répètent telles quelles.
    Mutation (doit rougir) : numéro retiré des demandes."""
    monkeypatch.setattr(conv, "ATTENTE_CORPS_S", 0.01)
    brain = _Brain([outils.Geste("avancer", {"metres": 1})], _dire("Un."),
                   [outils.Geste("avancer", {"metres": 1})], _dire("Deux."))
    moteur, journal = _moteur(brain, reponse_du_corps=None)
    publiees = []

    def on_move(demande):
        publiees.append(demande)
        if len(publiees) == 2:                     # tardive : la réponse à la PREMIÈRE
            moteur.note_reponse_corps({"effect": "dropped", "reason": "arrete", "source": "jeu",
                                       "demande": publiees[0]})
    moteur._on_move = on_move
    moteur._speak_reply("Avance d'un mètre.")
    moteur._speak_reply("Encore un mètre.")
    assert publiees == [{"cmd": "avancer", "metres": 1, "origine": "david", "n": 1},
                        {"cmd": "avancer", "metres": 1, "origine": "david", "n": 2}]
    assert brain.tours[1][2].resultats == ["Ton corps n'a pas répondu : tu ne sais pas s'il a bougé."]


def test_t108_le_numero_part_de_l_horloge_et_ne_se_repete_pas_au_redemarrage(monkeypatch):
    """T108 (relecture Fable de S4-b) : `corps/etat` garde le dernier geste 60 s ; si le numéro
    repartait de 1 au redémarrage de chat_node, la première demande neuve (« n » = 1) pouvait être
    appariée à la fin d'un geste d'avant. En prod (numero_depart absent), il part de l'horloge en ms.
    Mutation (doit rougir) : départ remis à 0."""
    horloge = {"s": 1765300000.123}
    monkeypatch.setattr(conv.time, "time", lambda: horloge["s"])
    publiees = []
    for _ in range(2):                             # un moteur, puis le même après un redémarrage 5 s plus tard
        brain = _Brain([outils.Geste("avancer", {"metres": 1})], _dire("Un."))
        moteur, _ = _moteur(brain, numero_depart=None)
        moteur._on_move = publiees.append
        moteur._speak_reply("Avance d'un mètre.")
        horloge["s"] += 5.0
    assert [d["n"] for d in publiees] == [1765300000124, 1765300005124]


@pytest.mark.parametrize("geste", [
    outils.Geste("repartir", {}), outils.Geste("aller_voir", {"objet": "banc"}),
    outils.Geste("tourner", {"cote": "gauche"}), outils.Geste("avancer", {"metres": 2}),
    outils.Geste("faire_le_tour", {"objet": "banc", "sens": "gauche"}),
    outils.Geste("tourner_vers", {"objet": "banc"}), outils.Geste("regarder", {"cible": "droite"}),
    outils.Geste("s_arreter", {}),
])
def test_c5_tour_spontane_n_emet_jamais_aucun_geste(geste):
    """Lot S1 (« le régisseur décide, la bouche raconte ») : même si un cerveau rendait un geste
    en tour spontané, rien ne part — aucun ordre, regard compris — et rien n'est raconté. T106
    (S4-b) : l'historique le dit (« rien n'est parti »), jamais « ton corps n'a pas répondu »,
    qui laisserait croire qu'un geste a été demandé. Mutation (doit rougir) : ceinture qui rend None."""
    brain = _Brain([geste], _dire("Je bouge !"))
    moteur, journal = _moteur(brain, reponse_du_corps=_accepte, tableau=TABLEAU)
    moteur._speak_reply("(Silence.)", direction="Bouge.", spontaneous=True)
    assert [e for e in journal if e[0] in ("ordre", "dit")] == []
    assert brain.tours[0][2].resultats == ["Rien n'est parti : ce geste n'a pas été envoyé à ton corps."]


class _GardeArretee:
    """Écoute garde dont l'arrêt vocal vient de tomber."""
    def __init__(self):
        import threading
        self.interrupted, self.lock = threading.Event(), threading.Lock()
        self.interrupted.set()


def test_c9_stop_vocal_entre_le_geste_parti_et_la_reponse_du_corps():
    """Le geste est parti, un « Stop ! » tombe avant la réponse du corps : la bouche ne lit rien,
    ne parle pas, et aucune réponse 2 n'est demandée."""
    brain = _Brain([outils.Geste("aller_voir", {"objet": "banc"})], _dire("J'y vais !"))
    moteur, journal = _moteur(brain, tableau=TABLEAU)

    def on_move(demande):
        journal.append(("ordre", demande))
        moteur._guard = _GardeArretee()        # l'arrêt vocal, juste après la publication
    moteur._on_move = on_move
    moteur._speak_reply("Va voir le banc.")
    assert _ordres(journal) == [{"cmd": "aller_voir", "objet": "banc", "origine": "david", "id": "poi_banc", "n": 1}]
    assert [e for e in journal if e[0] == "dit"] == []
    assert brain.tours[0][2].resultats == []
    assert brain._reponses == [_dire("J'y vais !")]          # la réponse 2 n'a jamais été demandée


def _tache_ouverte(moteur):
    moteur._turn_request = "Va voir le banc."
    moteur._move_task.gesture_emitted("Va voir le banc.", False, 0.0,
                                      gesture={"cmd": "aller_voir", "objet": "banc"})
    assert moteur._move_task.is_open()


def test_c9_s_arreter_ferme_la_tache():
    tache = MoveTask()
    brain = _Brain([outils.Geste("s_arreter", {})], _dire("Je m'arrête."))
    moteur, _ = _moteur(brain, move_task=tache)
    _tache_ouverte(moteur)
    moteur._speak_reply("Attends.")
    assert not tache.is_open() and tache.last_close == "stop"


def test_c9_le_mot_d_arret_reel_part_et_la_tache_est_close():
    """Par le chemin réel du mot d'arrêt (_reply_with_stage -> is_emergency_stop) : le stop de
    David part AVANT le LLM, et la tâche est close — par la parole de David, qui la ferme d'abord
    (« tour humain », lot M4) ; le stop la trouverait déjà close."""
    tache = MoveTask()
    brain = _Brain(_dire("D'accord."))
    moteur, journal = _moteur(brain, move_task=tache)
    _tache_ouverte(moteur)
    moteur._reply_with_stage("Stop !")
    assert not tache.is_open() and tache.last_close == "tour humain"
    assert _ordres(journal) == [{"cmd": "stop", "origine": "david"}]
    assert journal.index(("ordre", {"cmd": "stop", "origine": "david"})) < journal.index(("dit", "D'accord."))


@pytest.mark.parametrize("geste", [("repartir", {}), ("avancer", {"metres": 1})], ids=["repartir", "avancer"])
def test_t207_apres_stop_le_modele_ne_fait_rien_repartir_ce_tour_la(geste):
    """« Stop ! », et le modèle veut repartir : rien ne part, il l'apprend et parle. Au tour suivant, il repart."""
    brain = _Brain([outils.Geste(*geste)], _dire("Bon."), [outils.Geste(*geste)], _dire("J'y vais."))
    moteur, journal = _moteur(brain, reponse_du_corps=_accepte)
    moteur._reply_with_stage("Stop !")
    assert _ordres(journal) == [{"cmd": "stop", "origine": "david"}] and ("dit", "Bon.") in journal
    assert "tu es arrêté" in brain.tours[0][2].resultats[0]
    moteur._reply_with_stage("Allez, vas-y.")
    assert [o["cmd"] for o in _ordres(journal)] == ["stop", {"repartir": "go"}.get(*[geste[0]] * 2)]


def test_t207_apres_stop_un_regard_reste_permis():
    brain = _Brain([outils.Geste("regarder", {"cible": "droite"})], _dire("Quoi ?"))
    moteur, journal = _moteur(brain, reponse_du_corps=_accepte)
    moteur._reply_with_stage("Stop !")
    assert [o["cmd"] for o in _ordres(journal)] == ["stop", "pause"]


# ---------------------------------------------------------------- T164 : le verdict du régisseur gagne
BORD = {"effect": "invalid", "reason": "bord_du_chemin", "source": "director"}


def _tour_avancer(*reponses, geste=("avancer", {"metres": 3}), move_task=None):
    """Un tour « avance » où le corps donne `reponses` dans l'ordre. -> (résultat de l'outil, durée s)."""
    brain = _Brain([outils.Geste(*geste)], _dire("Bon."))
    moteur, _ = _moteur(brain, move_task=move_task)

    def on_move(demande):
        for r in reponses:
            payload = dict(r, demande=demande)
            moteur.note_reponse_corps(payload)
            if move_task is not None:
                move_task.on_reply(payload, time.monotonic())
    moteur._on_move = on_move
    t0 = time.monotonic()
    moteur._speak_reply("Avance.")
    return brain.tours[0][2].resultats, time.monotonic() - t0


def test_t164_accepte_par_le_jeu_puis_refuse_par_le_regisseur():
    """Séance du 25/12, 10:16:24. Mutation : l'« accepted » du jeu final -> rouge (PARTI)."""
    resultats, duree = _tour_avancer(_accepte(None), BORD)
    assert resultats == ["Refusé : tu es au bord du chemin : tu ne vas pas plus loin par là."]
    assert duree < 0.4                                        # réveillé par le verdict, pas par le délai


def test_t164_le_refus_du_regisseur_n_est_pas_redit_en_continuation():
    tache = MoveTask()
    _tour_avancer(_accepte(None), BORD, move_task=tache)
    assert not tache.is_open() and tache._continuation is None


def test_t164_accepte_par_les_deux():
    resultats, duree = _tour_avancer(_accepte(None), {"effect": "accepted", "reason": None, "source": "director"})
    assert (resultats, duree < 0.4) == ([PARTI], True)


def test_t164_regisseur_muet_la_reponse_du_jeu_sert(monkeypatch):
    monkeypatch.setattr(conv, "ATTENTE_CORPS_S", 0.05)
    assert _tour_avancer(_accepte(None))[0] == [PARTI]


def test_t164_repartir_et_approche_par_etapes_n_attendent_pas(monkeypatch):
    monkeypatch.setattr(conv, "ATTENTE_CORPS_S", 5.0)
    assert _tour_avancer(_accepte(None), geste=("repartir", {}))[1] < 1.0
    assert _tour_avancer(dict(_accepte(None), par_etapes=True))[1] < 1.0


# ----------------------------------------------------------------- T202 : se taire

def test_t202_il_se_tait_ni_voix_ni_geste_ni_animation_et_reecoute(tmp_path):
    """Le VRAI cerveau (fournisseur faux) dans le moteur : seuls le visage de réflexion puis le
    visage au repos partent ; ni voix, ni geste, ni animation ; l'état revient à l'écoute."""
    from didier_vision.ai.llm_stream import StreamingBrain
    from didier_vision.db.chat_db import ChatDB

    class _Fournisseur:
        name = model = "anthropic"

        def stream_outils(self, system, tours, declares, choix, max_tokens):
            nom, entree = ("verdict", '{"pour_didier": false}') if declares[0]["name"] == "verdict" else ("se_taire", "{}")
            yield from [("debut", nom, "toolu_s1"), ("json", entree), ("fin",)]

    ChatDB.configure(str(tmp_path / "t202.db"))
    brain = StreamingBrain(model="anthropic/claude-haiku-5.5", base_url="https://or", gestes=True)
    brain.backends = [_Fournisseur()]
    moteur, journal = _moteur(brain)
    etats = []
    moteur._on_state = etats.append
    assert moteur._serve_typed_text("Paul, tu viens manger ?") is True
    assert journal == [("pub", "face", '"reflechit"'), ("pub", "face", '"stop"')]
    assert etats == ["thinking", "listening"]
    assert [m["role"] for m in brain.historique()] == ["user", "assistant", "user"]
