"""Mesure de T3 (spec L4 décision 59, essai E3 de L4d-1c c-3) : les Twist de `cmd_vel_remote` vus
DEPUIS LE PC, rafale par rafale, et ce qui la termine.

Ce que E3 attend : manche armé, faders poussés, puis une coupure (réseau coupé, service arrêté,
redéploiement, « Éteindre ») ; la rafale doit finir par CINQ Twist nuls (logique.ZEROS), puis plus
rien. Une rafale = des Twist séparés de moins de SILENCE_S ; une rafale qui finit sur un Twist non
nul, ou par moins de cinq nuls, est un ÉCHEC à rapporter.

Ce script LIT seulement (un abonnement, fiable profondeur 10 comme l'éditeur) : il ne publie rien.
Lancé sur le PC dans l'image de la télécommande de la sim (ROS Jazzy), domaine 42, réseau de l'hôte :
`docs/operations.md` § « Essai E3 ». Ctrl-C : le bilan. rclpy est importé À L'APPEL : `rafales` et
`verdict` se testent sans ROS (packages/telecommande_core/test/test_compter_nuls.py).
"""
import os
import sys
import time

SILENCE_S = 1.0      # plus d'une seconde sans Twist : la rafale est finie (le tic est à 20 Hz)
NULS_ATTENDUS = 5    # telecommande_core.logique.ZEROS


def rafales(messages, silence_s=SILENCE_S):
    """[(t_s, linéaire, angulaire)] -> [[(t_s, linéaire, angulaire)]], coupées à chaque silence."""
    out = []
    for m in messages:
        if out and m[0] - out[-1][-1][0] <= silence_s:
            out[-1].append(m)
        else:
            out.append([m])
    return out


def verdict(rafale):
    """(bon, texte) : bon si la rafale finit par EXACTEMENT cinq nuls précédés d'un Twist non nul."""
    nuls = 0
    for _, lin, ang in reversed(rafale):
        if lin != 0.0 or ang != 0.0:
            break
        nuls += 1
    avant = rafale[-1 - nuls] if nuls < len(rafale) else None
    duree = rafale[-1][0] - rafale[0][0]
    texte = f"{len(rafale)} Twist en {duree:.2f} s, finit par {nuls} nul(s)"
    if avant is None:
        return False, texte + " ; aucun Twist non nul (manche pas poussé ?) : à lire"
    texte += f" après ({avant[1]:+.3f} m/s, {avant[2]:+.3f} rad/s)"
    return nuls == NULS_ATTENDUS, texte


def main():
    import rclpy
    from geometry_msgs.msg import Twist
    from rclpy.qos import QoSProfile, ReliabilityPolicy

    topic = f"/{os.environ.get('ROBOT_NAME', 'didier')}/cmd_vel_remote"
    rclpy.init()
    noeud = rclpy.create_node("compter_nuls")
    vus = []
    noeud.create_subscription(
        Twist, topic, lambda m: vus.append((time.monotonic(), m.linear.x, m.angular.z)),
        QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE))
    print(f"Lecture de {topic} (domaine {os.environ.get('ROS_DOMAIN_ID', '0')}) ; Ctrl-C pour le bilan.")
    dites = 0
    try:
        while True:
            rclpy.spin_once(noeud, timeout_sec=0.1)
            finies = rafales(vus)
            if finies and time.monotonic() - finies[-1][-1][0] > SILENCE_S:
                for rafale in finies[dites:]:
                    bon, texte = verdict(rafale)
                    print(f"{time.strftime('%H:%M:%S')} {'OK ' if bon else 'KO '} {texte}", flush=True)
                dites = len(finies)
    except KeyboardInterrupt:
        pass
    finies = rafales(vus)
    bons = sum(verdict(r)[0] for r in finies)
    print(f"Bilan : {len(finies)} rafale(s), {bons} finie(s) par {NULS_ATTENDUS} nuls.")
    noeud.destroy_node()
    rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
