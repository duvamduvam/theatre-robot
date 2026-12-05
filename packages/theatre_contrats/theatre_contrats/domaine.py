"""Domaine ROS (ROS_DOMAIN_ID) — UNE lecture pour tout le parc (D12), logique PURE (stdlib).

Simulation = 43, vrai robot = 42. La valeur est « convertie en nombre » : absente (None) ou
booléenne -> refusée ; un entier Python -> tel quel s'il est >= 0 ; sinon texte, blancs retirés,
qui doit être fait de chiffres ASCII seulement (ni « 4_3 », ni « +43 », ni « 43.0 », ni chiffres
d'une autre écriture) et sans zéro en tête, puis entier : « 43 » et «  43\\n » valent 43. Tout
le reste est ILLISIBLE (None) : jamais traité comme 43.

POURQUOI pas de zéro en tête : rcl lit ROS_DOMAIN_ID en base automatique (strtoul base 0), donc
« 043 » est de l'octal = domaine 35 pour ROS (relecture adverse du 05/12) ; le lire 43 ouvrirait
les gardes sim dans un processus qui vit ailleurs. « 0 » seul reste lisible.

POURQUOI un seul endroit : jusqu'à L5-2b, chaque garde lisait le domaine à sa façon (texte exact,
texte sans blancs, int()) ; la même variable pouvait ouvrir une garde et en fermer une autre.
"""
import re

DOMAINE_SIM = 43
DOMAINE_ROBOT = 42
_CHIFFRES_ASCII = re.compile(r"0|[1-9][0-9]*")   # ASCII, sans zéro en tête (octal pour rcl)


def lire_domaine(valeur):
    """ROS_DOMAIN_ID (texte de l'environnement ou entier) -> entier >= 0, ou None si illisible."""
    if valeur is None or isinstance(valeur, bool):
        return None
    if isinstance(valeur, int):
        return valeur if valeur >= 0 else None
    texte = str(valeur).strip()
    return int(texte) if _CHIFFRES_ASCII.fullmatch(texte) else None


def est_sim(valeur) -> bool:
    """Vrai seulement si le domaine lu est celui de la simulation (43)."""
    return lire_domaine(valeur) == DOMAINE_SIM
