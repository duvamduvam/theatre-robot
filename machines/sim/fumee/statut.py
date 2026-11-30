"""Le statut sur la PR (F2, 28/11) : à la fin d'une fumée locale de BRANCHE, un statut de commit
GitHub (contexte `fumee-locale`) posé par `gh api` sur le sha testé. Hors ligne, ou si l'envoi
échoue : mis en file dans <etat>/statuts/, envoyé au prochain passage en ligne du programme (la
minuterie passe toutes les 30 min).

Le statut est PUBLIC (dépôt public) : il ne porte que le verdict, les comptes et la durée. Jamais
un chemin du poste, un nom de machine, une note de la page ni un lien vers elle (elle est locale).
"""
import json
import re
from pathlib import Path

CONTEXTE = "fumee-locale"
ETATS = {"vert": "success", "rouge": "failure", "invalide": "error"}
ESSAIS_MAX = 10   # envois en échec EN LIGNE (sha jamais poussé…) : au-delà, le statut est abandonné


def duree(secondes) -> str:
    minutes = max(0, int(secondes or 0)) // 60
    return "{} min".format(minutes) if minutes < 60 else "{} h {:02d}".format(minutes // 60, minutes % 60)


def resume(res: dict, nb_plan: int) -> str:
    """« vert : 8 vertes, 0 rouges, 0 invalides, 0 non lancées (8 sur 16 du plan), 23 min »."""
    n = {s: sum(1 for e in res["epreuves"] if e["statut"] == s) for s in ("vert", "rouge", "invalide", "non_lance")}
    non_probantes = sum(1 for e in res["epreuves"] if e["statut"] == "non_probante")
    return "{} : {} vertes, {} rouges, {} invalides, {} non lancées{} ({} sur {} du plan), {}".format(
        res["verdict"], n["vert"], n["rouge"], n["invalide"], n["non_lance"],
        ", {} non probantes".format(non_probantes) if non_probantes else "", len(res["epreuves"]), nb_plan,
        duree(res.get("duree_s")))


def depot_github(sy, depot: Path):
    """« propriétaire/dépôt » lu dans l'URL de `origin` (https ou ssh) ; None hors GitHub."""
    rc, url = sy.sortie(["git", "-C", str(depot), "remote", "get-url", "origin"])
    m = re.search(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", url.strip()) if rc == 0 else None
    return "{}/{}".format(m.group(1), m.group(2)) if m else None


def _envoyer(sy, s: dict) -> bool:
    rc, _ = sy.sortie(["gh", "api", "--silent", "-X", "POST", "repos/{}/statuses/{}".format(s["depot"], s["sha"]),
                       "-f", "state=" + s["state"], "-f", "context=" + s["context"],
                       "-f", "description=" + s["description"]], delai=30)
    return rc == 0


def poser(sy, etat: Path, depot_gh: str, res: dict, nb_plan: int, hors_ligne: bool) -> str:
    """Pose le statut de cette fumée, ou le met en file ; rend la phrase du journal."""
    s = {"depot": depot_gh, "sha": res["sha_complet"], "state": ETATS[res["verdict"]], "context": CONTEXTE,
         "description": resume(res, nb_plan)[:140], "essais": 0 if hors_ligne else 1}
    if not hors_ligne and _envoyer(sy, s):
        return "statut {} posé sur {} ({})".format(CONTEXTE, res["sha"], s["state"])
    file = etat / "statuts"
    file.mkdir(exist_ok=True)
    # Un fichier par sha : la fumée la plus récente d'une révision remplace un statut en attente.
    (file / (s["sha"] + ".json")).write_text(json.dumps(s, ensure_ascii=False) + "\n", encoding="utf-8")
    return "statut {} mis en file ({})".format(CONTEXTE, "hors ligne" if hors_ligne else "envoi en échec")


def envoyer_file(sy, etat: Path, journal) -> int:
    """Envoie les statuts en file (à appeler en ligne seulement) ; rend le nombre envoyé."""
    file, envoyes = etat / "statuts", 0
    for f in sorted(file.glob("*.json")) if file.is_dir() else []:
        try:
            s = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            f.unlink(missing_ok=True)
            continue
        if _envoyer(sy, s):
            f.unlink(missing_ok=True)
            envoyes += 1
            journal(etat, "statut {} en file envoyé sur {} ({})".format(s["context"], s["sha"][:7], s["state"]))
            continue
        s["essais"] = s.get("essais", 0) + 1
        if s["essais"] >= ESSAIS_MAX:
            f.unlink(missing_ok=True)
            journal(etat, "statut {} sur {} abandonné après {} envois en échec".format(s["context"], s["sha"][:7], s["essais"]))
        else:
            f.write_text(json.dumps(s, ensure_ascii=False) + "\n", encoding="utf-8")
    return envoyes
