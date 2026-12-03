"""Mesure de T3 (spec L4 décisions 59 et 74, essai E3 de L4d-1c c-3) : les Twist de `cmd_vel_remote`
vus DEPUIS LE PC, rafale par rafale, et ce qui la termine.

Ce que E3 attend (décision 74) : manche armé, faders poussés, on TUE le conteneur de la télécommande
(SIGKILL, puis SIGTERM) ; après la mort, PLUS AUCUN Twist non nul. La rafale finit donc par cinq nuls
(logique.ZEROS, le chemin propre a eu le temps de partir), par moins (il a été coupé en route), ou
net sur un Twist non nul (rien n'est parti : le deadman de 400 ms du robot coupe) — les trois sont
bons. L'ÉCHEC est une rafale qui ne finit pas : des Twist arrivent encore (un nœud orphelin), dit au
Ctrl-C ; elle n'est JAMAIS comptée bonne au bilan, et le code de sortie vaut 1 dès qu'un KO est dit.
Une rafale = des Twist séparés de moins de SILENCE_S. Plus de cinq nuls, ou aucun Twist non nul
(faders au centre) : à lire, le test ne prouve rien.

LIMITE : « coupée net » est vu DU PC. Un silence du réseau (Wi-Fi perdu, PC débranché) donne la même
rafale qu'une télécommande morte : ce script ne prouve pas que la télécommande est morte. La preuve
d'E3 est le `ps` VIDE sur le Pi après coup (`docs/operations.md`) ; ce script dit seulement qu'aucun
Twist non nul n'est plus arrivé.

Ce script LIT seulement (un abonnement, fiable profondeur 10 comme l'éditeur) : il ne publie rien.
Lancé sur le PC dans l'image de la télécommande de la sim (ROS Jazzy), domaine 42, réseau de l'hôte :
`docs/operations.md` § « Essai E3 ». Ctrl-C : le bilan. rclpy est importé À L'APPEL : `rafales`,
`verdict`, `en_cours` et `bilan` se testent sans ROS (packages/telecommande_core/test/test_compter_nuls.py).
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
    """(bon, texte) d'une rafale FINIE : bon si elle finit par zéro à cinq nuls précédés d'un Twist
    non nul — plus aucun Twist non nul après la fin (décision 74)."""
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
    if nuls > NULS_ATTENDUS:
        return False, texte + f" ; plus de {NULS_ATTENDUS} nuls (faders ramenés au centre ?) : à lire"
    fin = ("chemin propre" if nuls == NULS_ATTENDUS
           else "coupée net vu du PC (preuve : le ps vide), le deadman du robot arrête" if nuls == 0
           else "chemin propre interrompu")
    return True, texte + " : " + fin


def en_cours(messages, maintenant, silence_s=SILENCE_S):
    """Vrai si le dernier Twist date de SILENCE_S au plus : la rafale n'est pas finie."""
    return bool(messages) and maintenant - messages[-1][0] <= silence_s


def bilan(messages, maintenant, silence_s=SILENCE_S):
    """(lignes, code de sortie) du Ctrl-C : une rafale encore EN COURS est un KO et n'est jamais
    comptée bonne ; code 1 dès qu'il y a un KO (rafale à lire comprise), 0 sinon."""
    finies = rafales(messages, silence_s)
    lignes = []
    vivante = en_cours(messages, maintenant, silence_s)
    if vivante:
        finies.pop()
        lignes.append("KO  des Twist arrivent encore : un nœud publie toujours (orphelin ?)")
    bons = sum(verdict(r)[0] for r in finies)
    ko = len(finies) - bons + vivante
    lignes.append(f"Bilan : {len(finies) + vivante} rafale(s), {bons} finie(s) sans Twist non nul après "
                  f"la fin, {ko} KO. Preuve de la mort : le ps vide sur le Pi.")
    return lignes, 1 if ko else 0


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
    lignes, code = bilan(vus, time.monotonic())
    print("\n".join(lignes), flush=True)
    noeud.destroy_node()
    rclpy.try_shutdown()
    return code


if __name__ == "__main__":
    sys.exit(main())
