"""Texte RACCORD avec l'action (lot du 18/11) — le contrôle DÉTERMINISTE des directions du metteur en scène.

Séance du 18/11, 21:35 : le metteur en scène enchaînait « cherche la lettre », « lit l'enveloppe »
alors qu'aucun maillon ne sait chercher ni lire. `geste_impossible(direction)` : la direction
demande-t-elle à Didier un geste qu'AUCUN maillon ne déclenche (chercher, aller quelque part, lire,
prendre, ouvrir…) ? -> le mot fautif, ou None. La réflexion (reflection.parse_reflection) jette
alors la direction : un tour spontané ne bouge jamais Didier (B1), et le sélecteur de jeu ne lit
dans le tableau de situation que ses mots-clés (approche, regarde, salue, bonjour, danse, bouge —
reglages.yaml), qui restent permis. Il part au lot S4-d (sortie fermée du régisseur, étude
etude-s4-regisseur-bouche.md §7-§8).

Lot S4-a (08/12) : le contrôle de la RÉPLIQUE après un geste refusé (`pretention`, sa
régénération `CORRECTION` et son repli `REPLI_REFUS`) est SUPPRIMÉ. La bouche lit la réponse du
corps comme résultat de son outil avant d'écrire (didier_vision.ai.outils), et le banc de
cohérence du lot mesure ce qu'elle dit sans ce filtre (règle du dépôt : aucun rattrapage de
l'écart du LLM par du code).

Les motifs sont lus sur un texte APLATI (minuscules, sans accents, apostrophes droites, espaces
simples). Textes et motifs GRAVÉS dans test/unit/test_raccord.py. Python PUR, stdlib.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Optional

def aplatir(texte) -> str:
    """Minuscules, sans accents, apostrophes typographiques ramenées à « ' », espaces simples.
    Non-chaîne -> "" (le texte vient d'un LLM)."""
    if not isinstance(texte, str):
        return ""
    t = texte.lower().replace("’", "'").replace("ʼ", "'").replace("`", "'")
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    return " ".join(t.split())


# --------------------------------------------------------------- geste du metteur en scène
# Gestes qu'une DIRECTION ne peut pas déclencher : formes verbales (impératif, 3e personne,
# infinitif) des gestes de corps ou de mains que ni le tour spontané (B1 : jamais de mouvement) ni
# le sélecteur de jeu (mots-clés de reglages.yaml) ne savent faire. « ça va » et « comment va » ne
# sont pas « aller » ; « le lit » n'est pas « lire ». Liste FERMÉE, gravée en test.
GESTES_IMPOSSIBLES = (
    r"\bcherch(?:e|es|ent|er|ant)\b",
    r"\bfouill(?:e|es|ent|er)\b",
    r"\bramass(?:e|es|ent|er)\b",
    r"\battrap(?:e|es|ent|er)\b",
    r"\bsaisi(?:s|t|ssent|r)\b",
    r"\bdecachet(?:te|tes|tent|er)\b",
    r"\bdepli(?:e|es|ent|er)\b",
    r"\bouvr(?:e|es|ent|ir)\b",
    r"(?<!le )(?<!un )(?<!son )(?<!du )\bli(?:s|t|re|sent)\b",
    r"\bprend(?:s|re)? (?:la |le |les |l'|une |un |cette |ce )(?:lettre|enveloppe|objet|papier|colis)\b",
    r"(?<!ca )(?<!comment )\bva(?:s)? (?:voir|vers|jusqu|chercher|au |a la |aux |la-bas)",
    r"\b(?:aller|allez|allons|aille|aillent) (?:voir|vers|jusqu|chercher|au |a la |aux |la-bas)",
    r"\brejoin(?:s|t|dre)\b",
    r"\bdeplac(?:e|es|ent|er)\b",
    r"\b(?:avanc|recul|march)(?:e|es|ent|er) (?:vers|jusqu)",
    r"\bf(?:ai(?:s|t|re)|ass(?:e|ent)) le tour\b",
)
_GESTES_RE = tuple(re.compile(m) for m in GESTES_IMPOSSIBLES)


def geste_impossible(direction) -> Optional[str]:
    """Direction du metteur en scène -> le geste impossible qu'elle demande (extrait aplati), ou
    None. Le premier trouvé dans le texte gagne."""
    plat = aplatir(direction)
    trouves = [m for m in (r.search(plat) for r in _GESTES_RE) if m is not None]
    if not trouves:
        return None
    return min(trouves, key=lambda m: m.start()).group(0).strip()
