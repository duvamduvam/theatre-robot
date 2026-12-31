"""Deadman logiciel sur le flux cmd_vel, indépendant de ROS.

Même philosophie que MOVE_TIMEOUT=400 dans didier_core/actions/wheels.py : si aucune
commande n'arrive pendant timeout_ms, on considère la source silencieuse et on
doit couper. L'horloge (now_ms) est passée en paramètre par l'appelant pour
rester testable sans monkeypatch ; laquelle, c'est `choisir_horloge` (T18).
"""
import math

from theatre_contrats.domaine import DOMAINE_SIM, est_sim


def refuser_sim_hors_43(use_sim_time, ros_domain_id):
    """Lève ValueError si use_sim_time est vrai hors du domaine de la sim (T33, lot L5-1b).

    Sur le vrai robot (domaine 42) il n'y a pas de /clock : le temps du nœud resterait à zéro, le
    tic ne viendrait jamais et le deadman ne couperait plus rien. Domaine lu par le contrat
    (theatre_contrats.domaine, D12), comme la borne 8 du corps sûr ; absent ou illisible = refusé.
    """
    if use_sim_time and not est_sim(ros_domain_id):
        raise ValueError(f"use_sim_time refusé hors ROS_DOMAIN_ID={DOMAINE_SIM} (reçu {ros_domain_id!r}) : "
                         "sans /clock, le deadman ne couperait plus les roues (T33)")


def choisir_horloge(use_sim_time, horloge_du_noeud, horloge_monotone):
    """L'horloge qui mesure les délais du chemin d'arrêt (T18, lot L5-1).

    En sim (use_sim_time vrai) : celle du nœud, le temps simulé, comme avant L5-1. Hors sim : la
    MONOTONE, jamais l'heure système, qu'un recul (NTP) figerait pendant toute sa durée.
    """
    return horloge_du_noeud if use_sim_time else horloge_monotone


def twist_fini(twist) -> bool:
    """Vrai si les six composantes du Twist sont finies (T78, 06/12).

    Un Twist NaN ou infini ne nourrit pas le deadman : la source qui l'envoie est cassée, elle
    compte comme muette. Les six composantes, pas seulement linear.x et angular.z (les seules que
    lisent les roues) : un message partiellement illisible ne vaut pas mieux.
    """
    return all(math.isfinite(v) for v in (twist.linear.x, twist.linear.y, twist.linear.z,
                                          twist.angular.x, twist.angular.y, twist.angular.z))


class TwistDeadman:

    def __init__(self, timeout_ms=400):
        self.timeout_ms = timeout_ms
        self.last_feed_ms = None

    def feed(self, now_ms):
        """Une commande vient d'arriver : on réarme le deadman."""
        self.last_feed_ms = now_ms

    def is_expired(self, now_ms) -> bool:
        """Vrai si aucune commande depuis plus de timeout_ms, si jamais nourri, ou si l'horloge a reculé
        (sim relancée, T310) : l'âge de la dernière commande est alors inconnu, on coupe."""
        if self.last_feed_ms is None:
            return True
        return not 0 <= now_ms - self.last_feed_ms <= self.timeout_ms
