"""Historique d'un tour de geste (fumée de main du 29/11 03:51, D1 et D6 rouges).

CE QUE CES TESTS GRAVENT. Le journal du nœud chat de cette fumée le PROUVE : sur « Va voir la
table basse. » puis sur « Il y a une lettre sur le banc, tu pourrais regarder ? », l'appel 2 a
recommencé par une ligne `GESTE {…}` (« Ligne GESTE retirée de la parole ») et Didier n'a rien dit.
L'historique y poussait : la demande de David y entrait DEUX fois (appel 1, puis appel 2), et la
réponse « GESTE seul » de l'appel 2 y était rangée comme réplique de Didier — au tour de geste
suivant, le LLM se voyait répondre ainsi.

Ici, le VRAI StreamingBrain (faux client OpenRouter, aucun réseau) et le vrai ConversationEngine
rejouent la séquence : on lit les messages EXACTS envoyés au LLM à chaque appel.
"""

from didier_vision.ai.conversation import ConversationEngine
from didier_vision.ai.llm_stream import DIRECTION_PREFIX, StreamingBrain
from didier_vision.db.chat_db import ChatDB


class _Chunk:
    def __init__(self, texte):
        delta = type("D", (), {"content": texte})()
        self.choices = [type("C", (), {"delta": delta})()]


class _Completions:
    """Une réponse scriptée par appel ; note les messages reçus (copie)."""

    def __init__(self, reponses):
        self.reponses, self.messages = list(reponses), []

    def create(self, **kwargs):
        self.messages.append([dict(m) for m in kwargs["messages"]])
        return [_Chunk(d) for d in (self.reponses.pop(0) if self.reponses else ["Hmm."])]


class _Client:
    def __init__(self, reponses):
        self.completions = _Completions(reponses)
        self.chat = type("Chat", (), {"completions": self.completions})()


class _Muet:
    def drain(self):
        pass

    def play(self, *a, **k):
        pass

    def start(self):
        pass

    def stop(self):
        pass


def _scene(tmp_path, reponses):
    """-> (moteur, client, répliques dites). Le jeu accepte toute demande (source « jeu »)."""
    ChatDB.configure(str(tmp_path / "historique.db"))
    client = _Client(reponses)
    brain = StreamingBrain(model="m", base_url="https://x", system_prompt="Tu es Didier.",
                           client_factory=lambda: client)
    dits = []
    moteur = None

    def _on_move(demande):
        moteur.note_reponse_corps({"demande": demande, "effect": "accepted", "reason": None,
                                   "source": "jeu"})

    moteur = ConversationEngine(
        mic=_Muet(), vad=None, stt=None, brain=brain, tts=None, player=_Muet(),
        publish=lambda msg: None, on_move=_on_move, stage=None,
        on_transcript=lambda role, t: dits.append(t))
    return moteur, client, brain, dits


def _tours(messages):
    """Messages user/assistant d'une requête (le système est hors sujet ici)."""
    return [(m["role"], m["content"]) for m in messages if m["role"] != "system"]


TABLE = "Va voir la table basse."
LETTRE = "Il y a une lettre sur le banc, tu pourrais regarder ?"


def test_fumee_29_11_la_demande_n_est_envoyee_qu_une_fois_a_l_appel_2(tmp_path):
    moteur, client, _, dits = _scene(tmp_path, [
        ['GESTE {"aller_voir": "table_basse"}\n'],
        ["J'y vais, la table m'attend ! ", '{"emotion": "happy"}'],
    ])
    moteur._speak_reply(TABLE, mute=True)
    appel_1, appel_2 = client.completions.messages
    assert _tours(appel_1) == [("user", TABLE)]
    tours_2 = _tours(appel_2)
    assert tours_2[:-1] == [("user", TABLE)], "la demande de David, UNE fois"
    assert tours_2[-1][0] == "user" and tours_2[-1][1].startswith(DIRECTION_PREFIX + "Ton corps répond : il accepte")
    assert tours_2[-1][1].endswith("Maintenant tu PARLES : pas de ligne GESTE."), "consigne en DERNIER"
    assert all("Ton corps répond" not in m["content"] for m in appel_2 if m["role"] == "system")
    assert dits == ["J'y vais, la table m'attend !"]


def test_fumee_29_11_sequence_table_puis_lettre_historique_propre(tmp_path):
    """La séquence exacte de 03:51 : deux appels 2 qui ne rendent que leur ligne GESTE."""
    moteur, client, brain, dits = _scene(tmp_path, [
        ['GESTE {"aller_voir": "table_basse"}'],                          # appel 1, sans saut de ligne
        ['GESTE {"aller_voir": "table_basse"}', ' {"emotion": "happy"}'],  # appel 2 : GESTE seul
        ['GESTE {"aller_voir": "table_basse"}'],                          # relance : GESTE seul
        ['GESTE {"marche": "pause", "objet": "banc"}\n'],                  # appel 1
        ['Une lettre ? Je regarde le banc. {"emotion": "surprise"}'],      # appel 2 : il parle
        ["Oui ?"],                                                         # tour suivant
    ])
    moteur._speak_reply(TABLE, mute=True)
    moteur._speak_reply(LETTRE, mute=True)
    moteur._speak_reply("Alors ?", mute=True)

    assert dits == ["Une lettre ?", "Je regarde le banc.", "Oui ?"]
    note_table = "(tu as demandé : aller voir table basse)"
    m = client.completions.messages
    sans_consigne = lambda req: [t for t in _tours(req) if not t[1].startswith(DIRECTION_PREFIX)]
    assert sans_consigne(m[1]) == [("user", TABLE)] and sans_consigne(m[2]) == [("user", TABLE)]
    # Appel 1 puis appel 2 de la lettre : la table n'a laissé que sa note, aucune ligne GESTE.
    attendu_lettre = [("user", TABLE), ("assistant", note_table), ("user", LETTRE)]
    assert _tours(m[3]) == attendu_lettre
    assert sans_consigne(m[4]) == attendu_lettre, "appel 2 : la demande de David n'est pas répétée"
    assert _tours(m[5]) == attendu_lettre + [
        ("assistant", 'Une lettre ? Je regarde le banc. {"emotion": "surprise"}'),
        ("user", "Alors ?")]
    for requete in m:
        for role, contenu in _tours(requete):
            assert "GESTE" not in contenu.upper() or role == "user", contenu
    assert brain._history_entry.get_history()[-1] == {"role": "assistant", "content": "Oui ?"}


def test_fumee_29_11_pause_muette_le_repli_est_range_pas_la_ligne_geste(tmp_path):
    moteur, client, brain, dits = _scene(tmp_path, [
        ['GESTE {"marche": "pause", "objet": "banc"}\n'],
        ['GESTE {"marche": "pause", "objet": "banc"}\n'],
        ['GESTE {"marche": "pause", "objet": "banc"}\n'],               # relance : GESTE encore
    ])
    moteur._speak_reply(LETTRE, mute=True)
    assert dits == ["Je regarde…"]
    assert brain._history_entry.get_history() == [
        {"role": "user", "content": LETTRE},
        {"role": "assistant", "content": "Je regarde…"}]


def test_appel_1_geste_seul_sans_saut_de_ligne_n_entre_pas_dans_l_historique(tmp_path):
    """Flux de l'appel 1 lu jusqu'au bout (pas de saut de ligne) : avant, StreamingBrain rangeait
    « GESTE {…} » comme réplique de Didier dès la fin de l'appel 1."""
    moteur, client, brain, _ = _scene(tmp_path, [
        ['GESTE {"aller_voir": "table_basse"}'],
        ["J'y vais !"],
    ])
    moteur._speak_reply(TABLE, mute=True)
    assert brain._history_entry.get_history() == [
        {"role": "user", "content": TABLE},
        {"role": "assistant", "content": "J'y vais !"}]


def test_tour_ordinaire_inchange(tmp_path):
    moteur, client, brain, dits = _scene(tmp_path, [['Bonjour David ! {"emotion": "happy"}']])
    moteur._speak_reply("Bonjour.", mute=True)
    assert len(client.completions.messages) == 1
    assert brain._history_entry.get_history() == [
        {"role": "user", "content": "Bonjour."},
        {"role": "assistant", "content": 'Bonjour David ! {"emotion": "happy"}'}]


# --- L'état du corps à CHAQUE réplique (spec S2 §4, séance du 29/11) -------------------
# Les consignes de cohérence renvoient à « Ton corps », qui n'était donné qu'à l'appel 2 d'un
# tour de geste : les tours ordinaires et spontanés inventaient (« je contourne le gros gris »).

def _scene_avec_corps(tmp_path, reponses, phrase):
    from didier_vision.ai.stage import StageState
    import time as _t
    moteur, client, brain, dits = _scene(tmp_path, reponses)
    moteur._stage = StageState()
    moteur._stage.set_corps_phrase(phrase, _t.monotonic())
    return moteur, client, dits


def test_seance_29_11_le_tour_ordinaire_recoit_letat_du_corps(tmp_path):
    from didier_vision.ai.llm_stream import CORPS_PREFIX
    moteur, client, _ = _scene_avec_corps(
        tmp_path, [["Bonjour David !"]], "Tu es arrêté. Devant toi à 3 m : « elephant ».")
    moteur._speak_reply("Ça va ?", mute=True)
    systemes = [m["content"] for m in client.completions.messages[0] if m["role"] == "system"]
    assert CORPS_PREFIX + "Tu es arrêté. Devant toi à 3 m : « elephant »." in systemes


def test_seance_29_11_le_tour_spontane_recoit_letat_du_corps(tmp_path):
    from didier_vision.ai.llm_stream import CORPS_PREFIX
    moteur, client, _ = _scene_avec_corps(tmp_path, [["Tiens, un éléphant."]], "Tu roules sur ta route.")
    moteur._speak_reply("", direction="Salue l'éléphant.", spontaneous=True, mute=True)
    systemes = [m["content"] for m in client.completions.messages[0] if m["role"] == "system"]
    assert CORPS_PREFIX + "Tu roules sur ta route." in systemes


def test_seance_29_11_lappel_2_ne_recoit_pas_letat_en_double(tmp_path):
    from didier_vision.ai.llm_stream import CORPS_PREFIX
    moteur, client, _ = _scene_avec_corps(
        tmp_path, [['GESTE {"marche": "go"}\n'], ["En route !"]], "Tu es arrêté.")
    moteur._speak_reply("Allez, go.", mute=True)
    appel_2 = client.completions.messages[1]
    assert not any(m["content"].startswith(CORPS_PREFIX) for m in appel_2 if m["role"] == "system")
    assert "Tu es arrêté." in appel_2[-1]["content"], "la consigne de l'appel 2 porte l'état"
