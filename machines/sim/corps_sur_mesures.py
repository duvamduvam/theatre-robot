"""Mesures de l'épreuve corps_sur (validate-corps-sur.sh, corps_sur_pivot.py) : Python PUR, sans ROS, testé
par packages/didier_core/test/unit/test_corps_sur_mesures.py (T305, revue Astra 8.8).

Règle : ce qui n'est pas mesuré rend `nan`, jamais 0 ni l'infini. Toute comparaison avec `nan` est fausse,
donc aucun seuil (`<= 0.15`, `>= 0.30`) ne passe sans mesure. Mesuré = des échantillons finis sur TOUTE la
fenêtre, bords compris, sans trou plus long que la borne. Secondes de sim, mètres.
"""
import math

TROU_POSE_S = 0.25       # vérité terrain à 20 Hz de sim : cinq positions manquées de suite
TROU_CONSIGNE_S = 1.0    # cmd_vel : une consigne tient 0,4 s avant les zéros du deadman (20 Hz)


def couvre(instants, de, a, trou_max_s):
    """Vrai si les instants de [de, a] n'y laissent aucun trou de plus de `trou_max_s`, bords compris."""
    bornes = [de] + sorted(t for t in instants if de <= t <= a) + [a]
    return len(bornes) > 2 and all(y - x <= trou_max_s for x, y in zip(bornes, bornes[1:]))


def _finis(serie):
    return all(math.isfinite(x) for e in serie for x in e)


def deplacement(odom, depart, t0, a):
    """Plus grand éloignement (m) de `depart` (t, x, y, lacet) entre t0 et a ; nan si pas mesuré."""
    fenetre = [e for e in odom if t0 <= e[0] <= a]
    if depart is None or not _finis([depart] + fenetre) or not couvre([e[0] for e in fenetre], t0, a, TROU_POSE_S):
        return math.nan
    return max(math.hypot(x - depart[1], y - depart[2]) for _, x, y, _ in fenetre)


def dmin(distances, de, a):
    """Plus petite distance de [(t, d)] entre de et a ; nan si pas mesuré."""
    if not _finis(distances) or not couvre([t for t, _ in distances], de, a, TROU_POSE_S):
        return math.nan
    return min(d for _, d in distances)


def cmd_mesure(cmd, de, a):
    """Vrai si cmd_vel [(t, v, w)] a été reçu, fini, sur toute la fenêtre : « aucune consigne non nulle » ne
    se dit que d'un topic qui parle."""
    fenetre = [c for c in cmd if de <= c[0] <= a]
    return _finis(fenetre) and couvre([c[0] for c in fenetre], de, a, TROU_CONSIGNE_S)
