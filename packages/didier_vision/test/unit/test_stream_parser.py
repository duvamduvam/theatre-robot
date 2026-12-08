"""Tests de didier_vision/ai/stream_parser.py — logique PURE (re/dataclasses stdlib
+ didier_vision.ai.emotion_parser, lui-même stdlib-only), aucun appel réseau ni
dépendance lourde.

Convention : chaque test envoie une séquence de deltas via feed(), termine
TOUJOURS par flush() (fin de flux réelle), et compare la liste CONCATÉNÉE de
tous les événements obtenus — la césure exacte entre ce qu'un feed() donné
retourne et ce que flush() retourne en dernier n'est pas un contrat testé ici
(seul l'ordre et le contenu final des événements comptent), sauf mention
contraire explicite dans un test.
"""
from didier_vision.ai.stream_parser import (
    Didascalie,
    Sentence,
    StreamPerformanceParser,
)


def _run(*deltas):
    """Envoie chaque delta à un parser frais, termine par flush(), retourne
    la liste concaténée de tous les événements produits."""
    parser = StreamPerformanceParser()
    events = []
    for delta in deltas:
        events.extend(parser.feed(delta))
    events.extend(parser.flush())
    return events


# --------------------------------------------------------------------------
# Phrases simples.
# --------------------------------------------------------------------------

def test_simple_sentence():
    events = _run("Bonjour, comment ça va ?")
    assert events == [Sentence(text="Bonjour, comment ça va ?")]


def test_multiple_sentences_in_one_delta():
    events = _run("Phrase un. Phrase deux.")
    assert events == [Sentence(text="Phrase un."), Sentence(text="Phrase deux.")]


def test_sentence_split_across_three_deltas():
    events = _run("Bonjour ", "tout le ", "monde.")
    assert events == [Sentence(text="Bonjour tout le monde.")]


def test_sentence_terminator_ellipsis():
    events = _run("Attends voir…")
    assert events == [Sentence(text="Attends voir…")]


def test_flush_without_punctuation_emits_leftover_as_sentence():
    # Fin de flux sans ponctuation terminale : le reliquat est quand même
    # restitué comme une phrase (pas perdu).
    events = _run("Bonjour")
    assert events == [Sentence(text="Bonjour")]


# --------------------------------------------------------------------------
# Didascalies.
# --------------------------------------------------------------------------

def test_didascalie_split_across_two_deltas():
    events = _run("*rit aux ", "éclats* Bonjour.")
    assert events == [Didascalie(action="rit aux éclats"), Sentence(text="Bonjour.")]


def test_didascalie_alone():
    events = _run("*rigole*")
    assert events == [Didascalie(action="rigole")]


def test_didascalie_across_sentence_boundary():
    # La didascalie est extraite AVANT toute détection de frontière de
    # phrase : le texte entre astérisques ne doit jamais apparaître dans une
    # Sentence, même s'il contient de la ponctuation de phrase.
    events = _run("Salut. *soupire longuement.* À plus.")
    assert events == [
        Sentence(text="Salut."),
        Didascalie(action="soupire longuement."),
        Sentence(text="À plus."),
    ]


# Lot S4-a (08/12) : plus de JSON d'émotion en fin de réplique (l'émotion est un champ de
# l'outil `dire`) : une accolade est du texte comme un autre.


def test_accolade_est_du_texte():
    events = _run('Regarde { là-bas. ', '{"emotion": "happy"}')
    assert events == [Sentence(text="Regarde { là-bas."), Sentence(text='{"emotion": "happy"}')]


def test_accolade_dans_une_didascalie():
    events = _run('*bug { grésille}* Tout va bien.')
    assert events == [Didascalie(action="bug { grésille}"), Sentence(text="Tout va bien.")]
