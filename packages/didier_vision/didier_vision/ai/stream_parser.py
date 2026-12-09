"""Découpage d'un flux de texte (la réplique de `dire`, au fil de l'eau) en événements de jeu :
phrases à dire, didascalies (*...*) à jouer.

QUOI : logique PURE, stdlib uniquement.
POURQUOI en streaming : le TTS doit pouvoir commencer à parler dès la première phrase complète
       reçue, sans attendre la fin de la réponse — mais les didascalies (*rit*) ne doivent JAMAIS
       être lues à voix haute, et peuvent être coupées n'importe où par les frontières de morceaux.

Machine à deux régimes, mutuellement exclusifs :
  - NORMAL      : les caractères s'accumulent dans le buffer de phrase, une frontière de phrase
                  (SENTENCE_BOUNDARY) émet une Sentence dès qu'elle est vue.
  - DIDASCALIE  : entre deux '*', les caractères s'accumulent à part (jamais mêlés au texte à
                  dire) ; le '*' fermant émet la Didascalie.

Lot S4-a (08/12) : le troisième régime (HOLDBACK, le JSON d'émotion en fin de réplique) est parti
avec ce JSON — l'émotion est un champ de l'outil `dire` (didier_vision.ai.outils). Une accolade
est désormais du texte comme un autre.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

# Frontière de phrase : un ou plusieurs espaces PRÉCÉDÉS d'un terminateur de
# phrase (., !, ?, …). Lookbehind (pas consommé par le split) : le
# terminateur reste attaché à la phrase qui se termine, pas à celle qui suit.
SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?…])\s+")


@dataclass(frozen=True)
class Sentence:
    text: str


@dataclass(frozen=True)
class Didascalie:
    action: str  # sans les astérisques


class StreamPerformanceParser:
    """Consomme un flux LLM delta par delta. Pas de recharge possible après
    flush() : instancier un nouveau parser pour un nouveau message (le flux
    de conversation en crée un par tour, cf. chat_node V2)."""

    def __init__(self):
        self._buffer = ""
        self._in_didascalie = False
        self._didascalie_buffer = ""

    def feed(self, delta: str) -> List[object]:
        """Traite un nouveau fragment de texte reçu du LLM. Retourne la liste
        des événements (Sentence/Didascalie) que ce fragment a permis de
        conclure."""
        events: List[object] = []

        for ch in delta:
            if self._in_didascalie:
                self._consume_didascalie_char(ch, events)
                continue

            if ch == "*":
                # On quitte le régime NORMAL : vider tout de suite les phrases
                # déjà complètes du buffer (sinon elles seraient émises APRÈS
                # la Didascalie qui les suit dans le texte, en fin de feed() —
                # un décalage d'ordre chronologique, cf. test
                # test_didascalie_across_sentence_boundary).
                events.extend(self._extract_sentences())
                self._in_didascalie = True
                self._didascalie_buffer = ""
                continue

            self._buffer += ch

        events.extend(self._extract_sentences())

        return events

    def _consume_didascalie_char(self, ch: str, events: List[object]) -> None:
        """Un seul caractère traité en régime DIDASCALIE : accumule, ou émet
        la Didascalie complète si `ch` est le '*' fermant."""
        if ch == "*":
            events.append(Didascalie(action=self._didascalie_buffer.strip()))
            self._didascalie_buffer = ""
            self._in_didascalie = False
        else:
            self._didascalie_buffer += ch

    def flush(self) -> List[object]:
        """Fin de flux : vide tout ce qui reste en attente (une didascalie jamais refermée reste
        une didascalie, le reliquat de texte une phrase)."""
        events: List[object] = []

        if self._in_didascalie:
            # Cas limite (non attendu du LLM en pratique, mais ne doit pas
            # faire disparaître le texte) : didascalie jamais refermée.
            if self._didascalie_buffer.strip():
                events.append(Didascalie(action=self._didascalie_buffer.strip()))
            self._didascalie_buffer = ""
            self._in_didascalie = False

        if self._buffer.strip():
            events.append(Sentence(text=self._buffer.strip()))
        self._buffer = ""

        return events

    def _extract_sentences(self) -> List[object]:
        """Émet une Sentence pour chaque segment CONFIRMÉ terminé (frontière
        de phrase déjà vue) dans self._buffer ; garde le reliquat (dernier
        segment, potentiellement incomplet) pour le prochain feed()/flush()."""
        parts = SENTENCE_BOUNDARY.split(self._buffer)
        if len(parts) <= 1:
            return []  # aucune frontière de phrase encore vue

        events: List[object] = []
        for part in parts[:-1]:
            text = part.strip()
            if text:
                events.append(Sentence(text=text))
        self._buffer = parts[-1]
        return events
