"""Tickets « Noter un problème » (page scène, télécommande) — logique pure, stdlib seule.

QUOI : ce que le pont web écrit quand David clique « Ticket » : son texte, l'heure, le
domaine (sim/robot) et l'instantané des topics VISIBLES à cet instant (route_state,
chat_state, jeu/intention… — jamais les topics masqués : `snapshot_visible` est appliqué
par l'appelant, un ticket ne doit pas trahir le tirage de la répétition).
POURQUOI un fichier par ticket, en JSON, dans le dossier de log du conteneur : le pont
n'a pas à connaître le reste de la chaîne. Le RAMASSEUR du PC
(legacy/dadou_robot_ros/conf/scripts/ramasser_traces.py) lit ces fichiers, y joint les
journaux de l'instant et les range dans traces/tickets/ — là où vivent aussi les tickets
qu'il ouvre lui-même sur les erreurs détectées. Une seule boîte, deux origines.

Deux origines de David (L4c, décision 15 de la spec L4) : la page (`page`, message WebSocket) et la
télécommande (`telecommande`, topic `ticket`) ; même fichier, même pare-rafale.

Horloge injectée (`now_s`, `t_wall`) : testable sans attendre ni patcher time. Seule `ecrire` touche
le disque.
"""
from __future__ import annotations

import json
import pathlib
import re
import threading

# Anti-rafale : un double-clic ou une page boguée ne remplit pas le disque. 2 s suffisent
# à écarter le doublon sans gêner deux tickets voulus d'affilée.
INTERVALLE_MIN_S = 2.0

_NON_CHIFFRE = re.compile(r"[^0-9]+")


def nom_fichier(t_wall: str, numero: int) -> str:
    """`2026-11-08T16:50:03.123+00:00`, 7 → `20261108-165003-007.json`.
    Le numéro (compteur du pont) départage deux tickets de la même seconde ; trié par
    nom = trié par heure, c'est ce que lit le ramasseur."""
    chiffres = _NON_CHIFFRE.sub("", t_wall)[:14]  # AAAAMMJJhhmmss
    return "{}-{}-{:03d}.json".format(chiffres[:8], chiffres[8:14], numero % 1000)


def construire_ticket(texte: str, t_wall: str, domain_id: int, mode: str,
                      topics_visibles: dict, origine: str = "page") -> dict:
    """Le contenu du fichier. `origine` (`page` ou `telecommande`) : le ramasseur distingue ainsi
    le ticket de David (toujours ouvert, jamais dédoublonné) du ticket qu'il détecte lui-même."""
    return {
        "origine": origine,
        "t_wall": t_wall,
        "domain_id": domain_id,
        "mode": mode,
        "texte": texte,
        "topics": topics_visibles,
    }


def ecrire(dossier: pathlib.Path, ticket: dict, numero: int) -> pathlib.Path:
    """Écrit le ticket et rend son chemin. Écriture atomique (fichier .tmp puis rename) : le
    ramasseur, qui passe toutes les 15 min, ne lit jamais un ticket à moitié écrit."""
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / nom_fichier(ticket["t_wall"], numero)
    provisoire = chemin.with_suffix(".tmp")
    provisoire.write_text(json.dumps(ticket, ensure_ascii=False, indent=2), encoding="utf-8")
    provisoire.replace(chemin)
    return chemin


class PareRafale:
    """Refuse un ticket arrivé moins de INTERVALLE_MIN_S après le précédent accepté, d'où qu'il
    vienne. Sous verrou : la page (boucle asyncio) et la télécommande (thread rclpy) l'appellent."""

    def __init__(self, intervalle_s: float = INTERVALLE_MIN_S):
        self.intervalle_s = intervalle_s
        self._dernier_s = None
        self._verrou = threading.Lock()
        self.compteur = 0

    def admettre(self, now_s: float) -> bool:
        with self._verrou:
            if self._dernier_s is not None and now_s - self._dernier_s < self.intervalle_s:
                return False
            self._dernier_s = now_s
            self.compteur += 1
            return True
