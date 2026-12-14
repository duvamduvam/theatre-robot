"""Contrat du DÉMENTI (lot S4-g g-1, 15/12) — « ce que Didier vient de dire est faux ».

Spec : docs/spec-S4-g-rattrapage.md §2. Un topic StringTime. Son nom vit ICI et non dans topics.py :
comme ses voisins `chat_situation`, `chat_prompt`, `chat_transcript` (didier_vision), c'est un topic
de la paire bouche/réflexion, pas un nom d'organe ni d'appareil.

| topic          | QoS      | écrivain                              | lecteur       |
|----------------|----------|---------------------------------------|---------------|
| `chat_dementi` | volatile | la réflexion (vérificateur de répliques) | la bouche (chat_node) |

Payload : {"dit", "fait", "t_ms"}.
- `dit` : citation courte de la réplique fausse ; `fait` : ce qui est vrai du corps, en une phrase
  (tous deux écrits par un LLM : tronqués, jamais refusés) ;
- `t_ms` : l'heure (epoch, ms) de la LIGNE `chat_transcript` démentie, telle que la bouche l'a
  publiée — c'est à la fois la clé qui rattache le démenti à sa réplique (la réflexion y accroche
  « (FAUX : …) ») et la date de la réplique (la bouche la compare à SA propre horloge, jamais à
  celle d'un autre nœud : péremption de 6 s, « David a parlé depuis »).

Rien n'est publié quand la réplique n'est pas fausse : un message sur ce topic EST un démenti.

Règle du décodeur : le payload vient d'un autre processus. Il ne lève JAMAIS ; un payload illisible
rend None (la bouche ne se rattrape pas : jamais de rattrapage par défaut). L'encodeur, lui, lève
ValueError : c'est le code du dépôt qui se trompe, pas le fil.

Python PUR, stdlib seulement.
"""
import json
from dataclasses import dataclass
from typing import Any, Optional

# Nom RELATIF (namespace par robot), jamais de « / » initial. StringTime, qos.volatile(10) des deux
# côtés : un vieux démenti rejoué à une bouche relancée n'aurait aucun sens.
TOPIC = "chat_dementi"

# Bornes des textes écrits par le LLM : tronqués, jamais refusés (le démenti reste lisible).
DIT_MAX_CHARS = 200
FAIT_MAX_CHARS = 300


@dataclass(frozen=True)
class Dementi:
    dit: str
    fait: str
    t_ms: int


def _texte(valeur: object, maximum: int) -> Optional[str]:
    """Chaîne non vide après strip, tronquée à `maximum` ; None sinon."""
    if not isinstance(valeur, str):
        return None
    propre = valeur.strip()
    return propre[:maximum] if propre else None


def _heure_valide(t_ms: object) -> bool:
    return isinstance(t_ms, int) and not isinstance(t_ms, bool) and t_ms >= 0


def encoder(dit: str, fait: str, t_ms: int) -> str:
    """Payload de `chat_dementi`. `dit` et `fait` vides, ou `t_ms` pas un entier >= 0 : ValueError."""
    dit_propre, fait_propre = _texte(dit, DIT_MAX_CHARS), _texte(fait, FAIT_MAX_CHARS)
    if dit_propre is None or fait_propre is None:
        raise ValueError("démenti : `dit` et `fait` doivent être des textes non vides")
    if not _heure_valide(t_ms):
        raise ValueError("t_ms {!r} : entier >= 0 attendu".format(t_ms))
    return json.dumps({"dit": dit_propre, "fait": fait_propre, "t_ms": t_ms}, ensure_ascii=False)


def decoder(raw: object) -> Optional[Dementi]:
    """Le démenti publié, ou None si illisible (JSON invalide, champ manquant, texte vide, heure
    absurde)."""
    if not isinstance(raw, (str, bytes, bytearray)):
        return None
    try:
        data: Any = json.loads(raw)
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(data, dict):
        return None
    dit, fait = _texte(data.get("dit"), DIT_MAX_CHARS), _texte(data.get("fait"), FAIT_MAX_CHARS)
    t_ms = data.get("t_ms")
    if dit is None or fait is None or not _heure_valide(t_ms):
        return None
    return Dementi(dit, fait, t_ms)
