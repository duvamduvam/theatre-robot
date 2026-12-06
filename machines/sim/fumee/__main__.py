"""python3 -m fumee (depuis machines/sim/) — le programme de fumée, lot F1 (25/11).

    python3 -m fumee [--rev <branche|sha|#PR>] [--epreuves a1,objets | --famille logique | --tout | --reprendre]
                     [--hors-ligne] [--minuterie] [--forcer-verrou] [--essai]
                     [--profil balanced|performance|aucun]

Codes : 0 vert (ou reporté, ou pas due) ; 1 rouge ; 2 refus ; 3 invalide. Spec :
docs/spec-F1-programme-fumee.md ; mode d'emploi : docs/operations.md, « Fumée automatique ».
--minuterie (F2, 28/11) : la fumée de nuit de didier-fumee.service, sur origin/main seulement.
F2 (28/11) : une branche sans --tout ni sélection ne joue que les épreuves de ses chemins touchés ;
seule une fumée COMPLÈTE de origin/main fait référence (tout le reste est un essai) ; statut
`fumee-locale` posé sur le sha d'une branche (fumee/statut.py) ; une fumée demandée pendant qu'une
autre tourne attend son tour ; page hors de docs/fumee si le checkout n'est pas sur main.
Ce programme n'éteint JAMAIS le PC (l'extinction après fumée est l'affaire de David seul : docs/operations.md).
"""
import argparse
import os
import shutil
import signal
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from . import banc, minuterie, plan as plans, rapport, statut
from .banc import Refus, Systeme
from .epreuve import Contexte, derouler
from .gardiens import RTF_MIN, bilan

ICI = Path(__file__).resolve().parents[1]   # machines/sim du programme
DEPOT_DEFAUT = "/home/dadou/Nextcloud/dev/didier/python/theatre-robot"
CODES = {"vert": 0, "rouge": 1, "invalide": 3}


def options(argv):
    p = argparse.ArgumentParser(prog="python3 -m fumee", description=__doc__.splitlines()[0])
    p.add_argument("--rev", default="origin/main", help="branche, sha ou #PR (défaut origin/main à jour)")
    choix = p.add_mutually_exclusive_group()
    choix.add_argument("--epreuves", help="ids séparés par des virgules (le socle image, demarrage, rtf est ajouté)")
    choix.add_argument("--famille", choices=plans.FAMILLES,
                       help="les épreuves de cette famille du plan, SANS la sonde rtf (ni exigée ni bloquante) "
                            "+ image, demarrage ; runner GitHub (F2)")
    choix.add_argument("--tout", action="store_true",
                       help="tout le plan (défaut sur origin/main ; une branche, sans cette option, ne joue "
                            "que les épreuves de ses chemins touchés, F2)")
    choix.add_argument("--reprendre", action="store_true",
                       help="reprend la dernière fumée de CETTE révision : vertes gardées, le reste rejoué")
    p.add_argument("--hors-ligne", action="store_true", help="aussi détecté seul (DNS de github.com)")
    p.add_argument("--minuterie", action="store_true", help="seulement si due ; banc pas sain = reporté sans page")
    p.add_argument("--forcer-verrou", action="store_true", help="passe outre ~/tmp/didier/sim-occupee")
    p.add_argument("--essai", action="store_true", help="jamais référence, jamais commitée")
    p.add_argument("--profil", choices=banc.MODES_PROFIL,
                   help="profil d'énergie fixe de toute la fumée (défaut balanced, courbe forte des "
                        "ventilateurs posée), ou aucun (ni profil ni ventilateurs touchés ; FUMEE_PROFIL=0 "
                        "sans l'option)")
    o = p.parse_args(argv)
    if o.minuterie and o.forcer_verrou:
        p.error("--forcer-verrou ne vaut que pour une fumée lancée à la main")
    # « due ? » compare à origin/main (F2) : une minuterie sur une autre révision n'aurait pas de sens.
    if o.minuterie and (o.rev not in ("origin/main", "main") or o.epreuves or o.famille or o.reprendre):
        p.error("--minuterie fume tout le plan sur origin/main, sans --rev, --epreuves, --famille ni --reprendre")
    return o


def main(argv=None, sy=None) -> int:
    o, sy = options(argv), sy or Systeme()
    env = sy.env
    depot = Path(env.get("FUMEE_DEPOT", DEPOT_DEFAUT))
    # F2 (28/11) : une branche sans --tout ni sélection ne joue que ce que ses chemins touchent.
    par_chemins = not (o.epreuves or o.famille or o.tout or o.reprendre or o.minuterie) and \
        o.rev not in ("origin/main", "main")
    etat = Path(env.get("FUMEE_ETAT", Path.home() / ".local/state/didier-fumee"))
    brut = Path(env.get("FUMEE_BRUT", Path.home() / "tmp/didier/fumee-brut"))
    arbre = Path(env.get("FUMEE_ARBRE", Path.home() / "tmp/didier/fumee-arbre"))
    occupee = Path(env.get("FUMEE_SIM_OCCUPEE", Path.home() / "tmp/didier/sim-occupee"))
    rtf_min = float(env.get("FUMEE_RTF_MIN", RTF_MIN))
    etat.mkdir(parents=True, exist_ok=True)
    # SIGTERM (systemctl stop) : le ménage se fait dans `finally`, SANS récolte des journaux
    # (26/11 : la récolte, longue, était tuée par systemd avant le `down` — 4 conteneurs et le
    # verrou restaient en place). Lancer de préférence avec `-p KillMode=mixed` (operations.md).
    interrompu = []
    signal.signal(signal.SIGTERM, lambda *_: (interrompu.append(True), sys.exit(143)))
    try:
        le_plan = plans.lire()
        choisis = _choisir(le_plan, o)
        # F2 (28/11) : une fumée demandée pendant qu'une autre tourne attend son tour (file, banc.py).
        verrou = banc.prendre_flock(etat, 0 if o.minuterie else float(env.get("FUMEE_VERROU_ATTENTE", banc.ATTENTE_FILE_S)),
                                    dire=lambda texte: (print("fumée : " + texte, file=sys.stderr, flush=True),
                                                        banc.journal(etat, texte)))
    except plans.PlanInvalide as erreur:
        print("fumée : " + str(erreur), file=sys.stderr)
        return 2
    except Refus as refus:
        return 0 if o.minuterie else _refus(etat, refus)
    maintenant = datetime.now().astimezone()   # APRÈS l'attente du tour : durée et id de CETTE fumée
    hors_ligne = o.hors_ligne or not sy.joignable("github.com")
    statut_actif = env.get("FUMEE_STATUT", "1") == "1" and env.get("GITHUB_ACTIONS") != "true"
    if statut_actif and not hors_ligne:   # statuts mis en file hors ligne : envoyés au prochain passage en ligne
        statut.envoyer_file(sy, etat, banc.journal)
    raison = "lancée à la main" + (" (hors ligne)" if hors_ligne else "")
    rappel = None   # (depuis, raison) si la fumée due depuis plus de 2 jours doit être rappelée
    if o.minuterie:
        # F2 (28/11) : « due ? » sur origin/main À JOUR, la révision que la minuterie teste ; avant, elle
        # lisait la branche main locale du checkout de David, jamais mise à jour hors de main.
        if not hors_ligne:
            sy.sortie(["git", "-C", str(depot), "fetch", "-q", "origin"])
        rc, ligne = sy.sortie(["python3", str(ICI / "fumee_page.py"), "due", "--sortie",
                               str(_sortie(sy, depot, essai=False)),
                               "--depot", str(depot), "--ref", "origin/main"])
        etat_due, raison_due, depuis, rappel_du = (ligne.rstrip("\n").split("\t") + [""] * 4)[:4]
        if rc != 0:   # pas due (1), bloquée (1, rouge confirmé sur ce code : rien, sauf le rappel), erreur
            os.close(verrou)
            if rc == 1 and etat_due == "bloquee" and rappel_du == "oui":
                minuterie.rappeler(sy, etat, banc.journal, depuis, raison_due, bloquee=True)
            return 0 if rc == 1 else _refus(etat, Refus("décision « due ? » en erreur : " + ligne.strip()))
        raison = "due : " + raison_due
        rappel = (depuis, raison_due) if rappel_du == "oui" else None
    tmp, contenu_verrou, profil, ventilateurs, f = Path(tempfile.mkdtemp(prefix="didier-fumee.")), None, None, None, None
    try:
        charge = float(Path("/proc/loadavg").read_text().split()[0])
        if o.minuterie and charge > float(env.get("FUMEE_CHARGE_MAX", (os.cpu_count() or 1) * 0.5)):
            raise Refus("charge trop haute ({})".format(charge))
        if o.minuterie and minuterie.plage_en_cours(env):
            raise Refus("plage sans commit ({})".format(minuterie.plage_en_cours(env)))
        notes = []
        contenu_verrou = banc.verrou_sim(occupee, o.forcer_verrou, notes)
        banc.conteneurs_libres(sy)
        sha, branche = banc.preparer_arbre(sy, depot, arbre, o.rev, hors_ligne)
        # 26/11 : le plan (valeurs attendues comprises) est celui de la RÉVISION TESTÉE, pas celui du
        # checkout d'où le programme tourne (A1 attendait 14 sur main, 17 dans la branche S1 testée).
        plan_rev = arbre / "machines" / "sim" / "fumee" / "plan.toml"
        if plan_rev.is_file():
            try:
                le_plan = plans.lire(plan_rev)
                choisis = _choisir(le_plan, o)
            except plans.PlanInvalide as erreur:
                raise Refus("plan de la révision testée : {}".format(erreur)) from None
        if par_chemins:
            choisis = _par_chemins(sy, depot, sha, le_plan, plan_rev if plan_rev.is_file() else None, notes)
        gardees, reprise = {}, None
        if o.reprendre:
            reprise = rapport.a_reprendre(brut, sha)
            if reprise is None:
                raise Refus("rien à reprendre pour ce sha ({}) : aucune fumée de cette révision dans {}".format(sha[:7], brut))
            gardees = {e["id"]: e for e in reprise["epreuves"] if e["statut"] == "vert" and e["id"] not in plans.SOCLE}
            a_rejouer = [e.id for e in le_plan if e.id not in gardees and e.id not in plans.SOCLE]
            if not a_rejouer:
                raise Refus("rien à reprendre : la fumée {} de ce sha est toute verte".format(reprise["id"]))
            choisis = plans.choisir(le_plan, a_rejouer)
            notes.append("reprise de la fumée {} : {} épreuves gardées".format(reprise["id"], len(gardees)))
        ident = maintenant.strftime("%Y-%m-%d-%H%M") + ("" if not (brut / maintenant.strftime("%Y-%m-%d-%H%M")).exists()
                                                       else maintenant.strftime("%S"))
        jdir = brut / ident
        jdir.mkdir(parents=True)
        f = Contexte(sy, arbre, ICI, tmp, jdir, ident, etat, hors_ligne, rtf_min, rtf_exige=not o.famille)
        f.notes += notes
        if o.famille:
            f.notes.append("famille {} : temps réel ni mesuré ni exigé (épreuves sans horloge simulée ni "
                           "conduite) ; le comportement se juge sur le PC".format(o.famille))
        banc.autorite_x(sy, etat, f.notes)
        # T88 (06/12) : avant de rien prendre, rendre ce qu'une fumée tuée a laissé. Cœurs : coeurs.json
        # nomme les conteneurs qu'ELLE a bridés et leur cpuset d'origine (aucun autre n'est touché) ;
        # avant, ils n'étaient rendus qu'au premier épinglage, donc jamais entre deux fumées. Courbes
        # des ventilateurs : ventilateurs.json, rendu par Ventilateurs.demarrer.
        f.liberer_coeurs()
        # 06/12, régime sobre (décision de David) : profil fixe, `balanced` par défaut (plus de bascule
        # vers `performance` à chaud), et courbe forte des ventilateurs le temps de la fumée, rendue
        # dans `finally`. FUMEE_PROFIL=0 = aucun : ni l'un ni l'autre.
        mode = o.profil or ("balanced" if env.get("FUMEE_PROFIL", "1") == "1" else "aucun")
        profil = banc.ProfilEnergie(sy, etat, mode, f.notes)
        profil.demarrer()
        ventilateurs = banc.Ventilateurs(sy, etat)
        ventilateurs.demarrer(mode)
        avant = sy.sortie(["git", "-C", str(arbre), "status", "--porcelain"])[1]
        banc.journal(etat, "début fumée {} sur {} ({}) — {}".format(ident, sha[:7], o.rev, raison))
        debut_h = sy.horloge()   # bilan thermique : pauses et durée à la même horloge
        resultats = derouler(f, choisis, tout=o.tout)
        duree_h = int(sy.horloge() - debut_h)
        f.sim.arreter("fin")
        if o.minuterie and any(r["id"] == "rtf" and r["statut"] == "invalide" for r in resultats):
            shutil.rmtree(jdir, ignore_errors=True)
            raise Refus("temps réel trop bas (RTF {}) : PC trop occupé".format(f.rtf))
        if sy.sortie(["git", "-C", str(arbre), "status", "--porcelain"])[1] != avant:
            f.notes.append("l'arbre de travail de la fumée a changé PENDANT la fumée (résidu d'un script ?)")
        if sy.sortie(["systemctl", "is-system-running"])[1].strip() == "stopping":   # lecture SEULE
            f.notes.append("le PC s'éteignait à la fin de la fumée : la dernière épreuve en a souffert")
        if reprise:
            resultats = rapport.fusionner(le_plan, gardees, resultats)
        partielle = [r["id"] for r in resultats] != [e.id for e in le_plan]
        if partielle:   # une sélection ne dit rien du reste : jamais la « dernière verte »
            f.notes.append("fumée partielle ({}) : marquée essai, jamais référence".format(
                ", ".join(r["id"] for r in resultats if r["id"] not in plans.SOCLE)))
        # F2 (28/11) : seule une fumée COMPLÈTE de origin/main fait référence ; une branche, même
        # complète, est un essai (spec F1 §2). origin/main tel que connu du dépôt (fetch fait en ligne).
        de_main = sy.sortie(["git", "-C", str(depot), "rev-parse", "--verify", "-q", "origin/main^{commit}"])[1].strip() == sha
        if not de_main and not partielle:
            f.notes.append("révision hors origin/main : marquée essai, jamais référence")
        meta = {"sha": sha[:7], "sha_complet": sha, "sale": False, "branche": branche,
                "mode": "minuterie" if o.minuterie else "force", "raison": raison,
                "debut": maintenant.isoformat(timespec="seconds"),
                "fin": datetime.now().astimezone().isoformat(timespec="seconds"),
                "duree_s": int((datetime.now().astimezone() - maintenant).total_seconds()), "rtf": f.rtf,
                "rtf_min": rtf_min, "charge_1min": charge, "nb_coeurs": os.cpu_count(),
                "essai": o.essai or partielle or not de_main or env.get("FUMEE_ESSAI") == "1" or rtf_min != RTF_MIN,
                "image_reconstruite": f.image_reconstruite, "coeurs_reserves": f.coeurs or "aucun",
                "programme": "fumee F1", "famille": o.famille, "hors_ligne": hors_ligne, "reprise_de": reprise and reprise["id"]}
        # 06/12 : bilan thermique (page, resultat.json, historique), hors verdict vert/rouge.
        meta["thermique"] = bilan(f.evenements, f.max_c, duree_h, f.rtf_bas,
                                  {"profil": mode, "courbe": ventilateurs.posee, "coeurs": f.coeurs or "aucun"})
        sortie = _sortie(sy, depot, meta["essai"])
        dans_depot = sortie == depot / "docs" / "fumee"
        # T12 (30/11) : le message disait « essai … ou checkout hors main » pour toutes les causes. La vraie
        # cause, la nuit du 30/11 : FUMEE_DEPOT vaut par défaut le checkout de David, qui est sur sa branche
        # de travail (pas main) — le checkout où la fumée TOURNE n'y est pour rien. On dit la branche lue.
        pourquoi = ("essai" if meta["essai"] else "FUMEE_SORTIE" if env.get("FUMEE_SORTIE") else
                    "le checkout {} n'est pas sur la branche main ({})".format(depot, _branche_du_depot(sy, depot)))
        if not dans_depot and not meta["essai"] and not env.get("FUMEE_SORTIE"):
            f.notes.append("page écrite hors de docs/fumee : " + pourquoi)
        res = rapport.finaliser(f, sortie, brut, meta, resultats)
        quoi = (rapport.commiter(sy, depot, res) if env.get("FUMEE_COMMIT", "1") == "1" and dans_depot
                else "page non commitée ({})".format(pourquoi if not dans_depot else "FUMEE_COMMIT=0"))
        depot_gh = statut.depot_github(sy, depot) if statut_actif and not de_main and not o.minuterie else None
        if depot_gh:
            quoi += " ; " + statut.poser(sy, etat, depot_gh, res, len(le_plan), hors_ligne)
        banc.journal(etat, "fin fumée {} : {}, page {}, {}".format(ident, res["verdict"], res["page"], quoi))
        print("[fumée] {} — page {}/{}, brut {} ; {}".format(res["verdict"], sortie, res["page"], jdir, quoi))
        if o.minuterie:
            minuterie.notifier(sy, "Didier : fumée {}".format(res["verdict"]),
                               "Page docs/fumee/{} (sha {})".format(res["page"], res["sha"]))
        return CODES[res["verdict"]]
    except Refus as refus:
        if o.minuterie:
            banc.journal(etat, "reporté : {}".format(refus))
            if rappel:
                minuterie.rappeler(sy, etat, banc.journal, rappel[0], str(refus), bloquee=False)
            return 0
        return _refus(etat, refus)
    finally:
        try:
            if f is not None:
                if interrompu:
                    f.sim.arreter_sans_recolte()
                else:
                    f.sim.arreter("fin")   # idempotent : journaux récoltés avant l'arrêt
                f.liberer_coeurs()
        finally:
            # 06/12 : rendus même si l'arrêt de la sim lève — le PC de David reste comme avant la fumée.
            if profil is not None:
                profil.restaurer()
            if ventilateurs is not None:
                ventilateurs.restaurer()
        banc.liberer_verrou_sim(occupee, contenu_verrou)
        shutil.rmtree(tmp, ignore_errors=True)
        os.close(verrou)


def _branche_du_depot(sy, depot: Path) -> str:
    """La branche du checkout FUMEE_DEPOT, « HEAD détaché » s'il l'est."""
    branche = sy.sortie(["git", "-C", str(depot), "rev-parse", "--abbrev-ref", "HEAD"])[1].strip()
    return "HEAD détaché" if branche == "HEAD" else branche


def _sortie(sy, depot: Path, essai: bool) -> Path:
    """Où vont page et historique. 26/11 : un essai avait écrit dans docs/fumee du checkout de David ;
    28/11 : une fumée de nuit aussi, ce checkout étant sur une autre branche que main. docs/fumee
    seulement pour une référence ET un checkout sur la branche main ; sinon ~/tmp/didier/fumee-essais.
    FUMEE_SORTIE l'emporte (runner GitHub, tests)."""
    if sy.env.get("FUMEE_SORTIE"):
        return Path(sy.env["FUMEE_SORTIE"])
    if not essai and sy.sortie(["git", "-C", str(depot), "rev-parse", "--abbrev-ref", "HEAD"])[1].strip() == "main":
        return depot / "docs" / "fumee"
    return Path.home() / "tmp/didier/fumee-essais"


def _par_chemins(sy, depot: Path, sha: str, le_plan: list, plan_rev, notes: list) -> list:
    """F2 (28/11) : les épreuves que demandent les fichiers touchés depuis origin/main (plan.par_chemins) ;
    un diff illisible, un fichier inconnu ou le banc touché : tout le plan. Rien à jouer : refus."""
    rc, texte = sy.sortie(["git", "-C", str(depot), "diff", "--name-only", "--no-renames", "origin/main..." + sha])
    if rc != 0:
        notes.append("chemins touchés illisibles (git diff en échec) : tout le plan")
        return list(le_plan)
    try:
        neutres, tout = plans.selection(plan_rev)
    except plans.PlanInvalide as erreur:
        raise Refus("plan de la révision testée : {}".format(erreur)) from None
    ids, note = plans.par_chemins(le_plan, texte.splitlines(), neutres, tout)
    notes.append(note)
    if ids is None:
        return list(le_plan)
    if not ids:
        raise Refus("aucune épreuve concernée : la branche ne touche que des chemins neutres ; --tout pour tout jouer")
    return plans.choisir(le_plan, ids)


def _choisir(le_plan, o) -> list:
    if o.famille:
        return plans.choisir_famille(le_plan, o.famille)
    return plans.choisir(le_plan, o.epreuves.split(",") if o.epreuves else None)


def _refus(etat, refus) -> int:
    banc.journal(etat, "refus : {}".format(refus))
    print("fumée : REFUS — {}".format(refus), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
