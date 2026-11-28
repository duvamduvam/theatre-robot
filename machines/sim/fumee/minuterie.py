"""La fumée de nuit (F2, 28/11) : ce que `fumee.sh --si-due` faisait autour de « due ? », repris pour
`python3 -m fumee --minuterie` (didier-fumee.service) : plages sans commit, rappel « due depuis plus
de 2 jours », notification du verdict. Les règles sont celles de fumee.sh, inchangées.
"""
import time
from pathlib import Path

RAPPEL_INTERVALLE_S = 12 * 3600   # un rappel au plus toutes les 12 h (décision 2)


def dans_plage(texte: str, jour: int, heure: int) -> bool:
    """Plages sans commit (11/11) : une ligne « JOURS DEBUT FIN » par plage, jours ISO (1 = lundi) en
    « a-b » ou « a », heures pleines, FIN exclue. La fumée commite sa page : elle ne démarre ni dans
    une plage ni dans l'heure qui la précède. Ligne commentée ou illisible : ignorée."""
    for ligne in texte.splitlines():
        champs = ligne.split()
        if len(champs) < 3 or ligne.lstrip().startswith("#"):
            continue
        try:
            jours = [int(j) for j in champs[0].split("-", 1)]
            debut, fin = int(champs[1]), int(champs[2])
        except ValueError:
            continue
        if jours[0] <= jour <= jours[-1] and debut - 1 <= heure < fin:
            return True
    return False


def plage_en_cours(env: dict):
    """Le fichier des plages s'il en contient une en cours (ou dans l'heure), sinon None.
    FUMEE_PLAGES (défaut ~/.config/didier/plages-sans-commit, absent = aucune plage) ;
    FUMEE_MAINTENANT="<jour ISO> <heure>" remplace l'horloge (tests), comme dans fumee.sh."""
    chemin = Path(env.get("FUMEE_PLAGES", Path(env.get("HOME", str(Path.home()))) / ".config/didier/plages-sans-commit"))
    try:
        texte = chemin.read_text(encoding="utf-8")
    except OSError:
        return None
    jour, heure = (env.get("FUMEE_MAINTENANT") or time.strftime("%u %H")).split()
    return chemin if dans_plage(texte, int(jour), int(heure)) else None


def notifier(sy, titre: str, texte: str) -> None:
    """notify-send dans la session de David ; absent ou en échec : rien (jamais un échec de fumée)."""
    sy.sortie(["notify-send", titre, texte], delai=10)


def rappeler(sy, etat: Path, journal, depuis: str, raison: str, bloquee: bool, maintenant=None) -> bool:
    """Due depuis plus de 2 jours et toujours reportée, ou bloquée (rouge confirmé sur ce code) :
    une ligne RAPPEL au journal et une notification, au plus toutes les 12 h (<etat>/dernier-rappel,
    même fichier que fumee.sh). Rend vrai si le rappel est parti."""
    maintenant = int(maintenant if maintenant is not None else time.time())
    marque = etat / "dernier-rappel"
    try:
        if maintenant - int(marque.read_text().strip()) < RAPPEL_INTERVALLE_S:
            return False
    except (OSError, ValueError):
        pass
    marque.write_text("{}\n".format(maintenant))
    depuis = depuis or "plus de 2 jours"
    if bloquee:
        journal(etat, "RAPPEL : une fumée est due depuis {} et reste {}".format(depuis, raison))
        notifier(sy, "Didier : fumée rouge confirmée", "Plus de relance automatique sur ce code tant "
                 "qu'aucun commit de code n'arrive. Voir docs/fumee/.")
    else:
        journal(etat, "RAPPEL : une fumée est due depuis {} et reste reportée ({})".format(depuis, raison))
        notifier(sy, "Didier : fumée en retard", "Due depuis plus de 2 jours, toujours reportée. "
                 "Lance fumee.sh --et-dodo en allant te coucher.")
    return True
