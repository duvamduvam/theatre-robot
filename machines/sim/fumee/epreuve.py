"""Une épreuve et son verdict (F1, 25/11, spec §3-4) : vert, rouge (compteur faux, banc sain) ou
invalide (un gardien a parlé). Une invalide est rejouée SEULE, deux fois au plus ; une rouge jamais,
sauf une BLOQUANTE (T11, 30/11) : rejouée une fois seule, car elle arrête ce qui suit.
Un rouge n'arrête plus la fumée : seules les épreuves `bloque = ["*"]` arrêtent ce qui suit ; en
`--tout`, ce qui suit est lancé quand même mais reste « non probante » (jamais vert).
"""
import re
import time
from pathlib import Path

from . import images, sim
from .banc import journal
from .plan import SOCLE
from .gardiens import ATTENTE_FRAIS_S, PERIODE_S, REJEUX_MAX, Arret, chaleur, pause_voulue, refroidir, rejouable
from .sim import Sim

SECRET_ANTHROPIC = Path.home() / ".config/didier/secrets.env"
SECRET_OPENROUTER = Path.home() / ".config/didier/vision-conf-secret"
# Client web extérieur (10/12, T116) : une page scène restée ouverte dans un navigateur se reconnecte
# seule au pont web dès le démarrage de la sim et prend l'écriture ; les épreuves qui en ont besoin
# (sono, audio) le disent par cette marque et sortent sans compteur. Pas un défaut de Didier : invalide.
MARQUE_CLIENT_EXTERIEUR = "CLIENT WEB EXTÉRIEUR"
# Lubie du sélecteur (15/12) : Didier arrêté par le jeu au moment d'une panne, l'épreuve pannes ne peut
# rien mesurer et le dit par cette marque (validate-rehearsal-faults.sh). Tirage, pas défaut : invalide.
MARQUE_ARRET_DU_JEU = "DIDIER ARRÊTÉ PAR LE JEU"
AUTH_ECRIVAIN = re.compile(r"\[([0-9]+)\.[0-9]+\] \[[^\]]*web_bridge[^\]]*\]: auth web acceptée id=\S+ writer=True")


class Contexte:
    """L'état d'UNE fumée ; `sy` est le seul accès au système (faux en test)."""

    def __init__(self, sy, arbre, ici, tmp, jdir, ident, etat, hors_ligne=False, rtf_min=0.8, rtf_exige=True):
        self.sy, self.arbre, self.ici, self.tmp, self.jdir, self.id, self.etat = sy, arbre, ici, tmp, jdir, ident, etat
        self.hors_ligne, self.rtf_min, self.rtf, self.image_reconstruite = hors_ligne, rtf_min, None, False
        # Faux seulement pour `--famille logique` (F2) : aucune sonde avant les épreuves, la porte
        # rtf ne s'applique pas. Toute autre fumée garde la sonde avant la 1re épreuve de chaque sim.
        self.rtf_exige = rtf_exige
        self.notes, self.coeurs, self._sims, self._maintenu = [], sy.env.get("FUMEE_COEURS", "8-15"), [], None
        self.essais = {}          # épreuve -> nombre d'essais : un dossier de captures par essai
        self.sim = Sim(self)
        # Chaleur (06/12) : chaque décision est un événement, écrit au journal au fil de l'eau ; le
        # bilan thermique de fin (gardiens.bilan) se calcule sur cette liste.
        self.evenements, self.max_c, self.rtf_bas = [], None, None
        self.entamee, self.en_cours = False, None   # une épreuve déjà attaquée ; celle qui tourne

    def temperature(self):
        """Le paquet CPU, retenu pour le maximum du bilan ; toute lecture des gardiens passe ici."""
        t = self.sy.temperature()
        if t is not None and (self.max_c is None or t > self.max_c):
            self.max_c = t
        return t

    def evenement(self, genre, texte, **champs):
        """Une décision thermique : journal de la fumée (une ligne horodatée « chaleur HH:MM:SS »),
        sortie, et liste des événements du bilan."""
        self.evenements.append({"type": genre, **champs})
        ligne = "chaleur {} : {}".format(time.strftime("%H:%M:%S"), texte)
        journal(self.etat, ligne)
        print("[fumée] " + ligne, flush=True)

    def _coeurs(self, action, *sims):
        cmd = ["python3", str(self.ici / "coeurs_reserves.py"), action, "--etat", str(self.etat / "coeurs.json")]
        return self.sy.sortie(cmd + (["--coeurs", self.coeurs] if action != "liberer" else []) +
                              [a for c in sims for a in ("--sim", c)])

    def epingler(self, conteneurs):
        """La sim sur les cœurs réservés (FUMEE_COEURS, vide = rien), le reste du PC ailleurs."""
        if not self.coeurs:
            return
        for c in conteneurs:
            if self.sy.sortie(["docker", "update", "--cpuset-cpus", self.coeurs, c])[0] != 0:
                self.notes.append("cœurs réservés : épinglage de {} refusé par docker".format(c))
                return
        if not self._sims:   # le reliquat d'une fumée tuée est rendu au départ (main, T88)
            self._coeurs("reserver", *conteneurs)
        self._sims = list(conteneurs)

    def liberer_coeurs(self):
        if (self.etat / "coeurs.json").exists():
            self._coeurs("liberer")
        self._sims = []

    def pause(self, secondes):
        """Toute attente passe ici : 88 °C arrête la fumée ; les cœurs sont maintenus (15 s)."""
        t = self.temperature()
        if chaleur(t) == "arret":
            self.evenement("arret", "{} pendant « {} » : arrêt de toute la fumée".format(_c(t), self.en_cours),
                           id=self.en_cours, c=t)
            raise Arret("chaleur : paquet CPU ≥ 88 °C, fumée arrêtée (jamais au-delà de 90 °C)")
        self.sy.dormir(secondes)
        maintenant = self.sy.horloge()
        if self._sims and (self._maintenu is None or maintenant - self._maintenu >= 15):
            self._coeurs("maintenir", *self._sims)
            self._maintenu = maintenant


def heure_client_exterieur(journal_robot: str):
    """« HH:MM » (heure locale) de la dernière prise d'écriture du pont web au journal du robot, ou None."""
    t = AUTH_ECRIVAIN.findall(journal_robot)
    return time.strftime("%H:%M", time.localtime(int(t[-1]))) if t else None


def verdict_script(texte, rc, ep, gardien=None, heure_exterieur=None) -> dict:
    """Verdict d'une épreuve script à partir de son journal (motif de la ligne « N OK, M KO »)."""
    r = {"id": ep.id, "attendu": ep.attendu, "ok": 0, "ko": 0, "journal": ep.id + ".log"}
    lignes = [l for l in texte.splitlines() if re.search(ep.motif, l)]
    compte = re.findall(r" ([0-9]+) OK, ([0-9]+) KO", lignes[-1]) if lignes else []
    if gardien:
        return {**r, "statut": "invalide", "detail": "invalide : " + gardien}
    if not compte and MARQUE_CLIENT_EXTERIEUR in texte:
        return {**r, "statut": "invalide", "detail": "invalide : une page scène est ouverte (client web extérieur "
                "connecté {}) — fermer l'onglet et rejouer".format("à " + heure_exterieur if heure_exterieur
                                                                    else "avant l'épreuve")}
    if not compte and MARQUE_ARRET_DU_JEU in texte:
        return {**r, "statut": "invalide", "detail": "invalide : Didier arrêté par une lubie du jeu au moment d'une "
                                                     "panne (tirage du sélecteur) — pas un défaut, à rejouer"}
    if not compte and "mesure invalide" in texte.lower():
        return {**r, "statut": "invalide", "detail": "invalide : enregistreur des captures mort (MESURE INVALIDE, "
                                                     "code {}) — défaut du banc, pas de Didier".format(rc)}
    if not compte:
        return {**r, "statut": "rouge", "detail": "aucun compteur lu en fin de script (code {}) : précondition, "
                                                  "délai dépassé ou crash — voir le journal".format(rc)}
    ok, ko = (int(x) for x in compte[-1])
    r.update(ok=ok, ko=ko, statut="vert" if ok == ep.attendu and ko == 0 else "rouge")
    if rc != 0 and r["statut"] == "vert":
        r.update(statut="rouge", detail="compteur conforme mais code de retour {}".format(rc))
    return r


def executer_script(f, ep) -> dict:
    """Le script dans monde, gardiens interrogés toutes les secondes (PERIODE_S) ; chaud = l'épreuve est tuée."""
    # 30/11 : un rejeu écrivait ses mesures dans le dossier de captures du passage avorté, et les
    # comptait toutes (chantiers : 21 consignes pour 11 lubies). Un dossier par ESSAI, jamais par épreuve.
    f.essais[ep.id] = n = f.essais.get(ep.id, 0) + 1
    ident = ep.id if n == 1 else "{}-essai{}".format(ep.id, n)
    journal = f.tmp / (ep.id + ".log")
    cap = "/home/ros2_ws/log/captures/fumee-{}-{}".format(f.id, ident)
    proc = f.sy.lancer(["timeout", "-k", "15", str(ep.delai_s + 60), "docker", "exec", "-e", "CAPTURE_DIR=" + cap,
                        "didier-sim-monde", "timeout", "-k", "10", str(ep.delai_s), "bash",
                        "/home/ros2_ws/" + ep.script], journal)
    gardien = None
    try:
        while proc.poll() is None:
            t = f.temperature()
            if chaleur(t) == "chaud":
                gardien = "chaleur : paquet CPU à {:.0f} °C pendant l'épreuve".format(t)
                f.evenement("interruption", "« {} » interrompue à {}".format(ep.id, _c(t)), id=ep.id, c=t)
                break
            f.pause(PERIODE_S)
    finally:
        if proc.poll() is None:
            f.sy.tuer(proc)
    f.sim.copier_captures(ident, cap)
    texte = journal.read_text(encoding="utf-8", errors="replace")
    heure = (heure_client_exterieur(f.sy.sortie(["docker", "logs", sim.dans("robot")])[1])
             if MARQUE_CLIENT_EXTERIEUR in texte else None)
    return verdict_script(texte, proc.poll(), ep, gardien, heure)


def tete_possible(f):
    """Prérequis de la tête (CONV) : sa raison de « non lancée », ou None. Présence seule des clés."""
    if f.hors_ligne or not f.sy.joignable("api.anthropic.com"):
        return "non lancée (hors ligne)"
    try:
        cle = any(l.startswith("ANTHROPIC_API_KEY=") and len(l) > 18 for l in SECRET_ANTHROPIC.read_text().splitlines())
    except OSError:
        cle = False
    return None if cle and SECRET_OPENROUTER.is_file() else "non lancée (pas de clé Anthropic ou OpenRouter)"


def une_fois(f, ep) -> dict:
    if ep.id == "image":
        return images.phase(f)
    if ep.id == "demarrage":
        panne = f.sim.preparer(ep, sonder=False)
        if not panne and (heure := heure_client_exterieur(f.sy.sortie(["docker", "logs", sim.dans("robot")])[1])):
            # Avant toute épreuve, personne d'autre ne devrait tenir l'écriture du pont web.
            avis = ("client web extérieur connecté au pont web à {} avant toute épreuve (page scène ouverte ?) : "
                    "sono et audio seront invalides — fermer l'onglet".format(heure))
            f.notes.append(avis)
            dit("⚠️ " + avis)
        return panne or {"id": ep.id, "statut": "vert", "journal": "demarrage.log",
                                                    "detail": "{n} conteneurs, domaine 43 dans chacun, colcon ×{n}, "
                                                              "nœuds attendus, monde {m}, headless".format(
                                                                  n=len(sim.SERVICES), m=ep.cle_sim[0])}
    if ep.id == "rtf":
        return f.sim.preparer(ep, sonder=False) or f.sim.sonder(ep.id)
    if (ep.sim or {}).get("tete") and (raison := tete_possible(f)):
        return {"id": ep.id, "statut": "non_lance", "facultative": ep.facultative, "detail": raison}
    panne = f.sim.preparer(ep)
    if panne:
        return {**panne, "id": ep.id}
    f.sim.servie = True
    if ep.id == "parle":
        rc, texte = f.sim.sonde("parle")
        (f.tmp / "parle.log").write_text(texte, encoding="utf-8")
        ok = int((re.findall(r"^PARLE ([0-9]+) OK", texte, re.M) or ["0"])[-1])
        return {"id": ep.id, "ok": ok, "attendu": ep.attendu, "ko": ep.attendu - ok, "journal": "parle.log",
                "statut": "vert" if ok == ep.attendu else "rouge",
                "detail": (re.findall(r"^ETATS=.*$", texte, re.M) or [""])[-1]}
    if ep.corps_sur_arme:
        refus = f.sim.corps_sur_arme(ep.id)
        if refus:
            return refus
        avant = f.sim.verrous()[0]
    r = executer_script(f, ep)
    if ep.corps_sur_arme and (v := f.sim.verrous())[0] > avant:
        f.notes.append("{} : le corps sûr du bringup s'est verrouillé PENDANT l'épreuve ({})".format(ep.id, v[1]))
    if (ep.sim or {}).get("tete"):
        n = f.sy.sortie(["docker", "logs", "didier-sim-vision"])[1].count("bascule de secours")
        if n:
            f.notes.append("{} : {} bascule(s) de secours Anthropic → OpenRouter".format(ep.id, n))
    return r


def dit(texte: str) -> None:
    """Une ligne de progression datée sur la sortie (F1, 26/11 : la 1re fumée n'affichait rien
    avant la fin ). flush : le journal se lit en direct."""
    print("[fumée {}] {}".format(time.strftime("%H:%M:%S"), texte), flush=True)


def resume(r: dict) -> str:
    compte = " {}/{}".format(r["ok"], r["attendu"]) if "attendu" in r and "ok" in r else ""
    return "{}{}{}".format(r["statut"], compte, " — " + r["detail"] if r.get("detail") else "")


LIBELLES_PAUSE = {"depart": "au départ", "entre": "entre deux épreuves", "rejeu": "avant rejeu"}


def _c(t) -> str:
    """Une température au dixième, comme les lignes « profil d'énergie » (59,75 n'est pas « 60 »)."""
    return "?" if t is None else "{:g} °C".format(round(t, 1))


def _minutes(secondes) -> str:
    return "{} min {:02d} s".format(int(secondes) // 60, int(secondes) % 60)


def _pause(f, ep, quand, sous) -> bool:
    """Une pause de chaleur (06/12) avant `ep` : la sim arrêtée (entre deux épreuves elle tournerait
    encore, Gazebo et ses caméras compris), puis le PC attendu sous `sous` ; début, fin et plafond
    au journal. Faux si l'attente a atteint son plafond (20 min)."""
    t, debut = f.temperature(), f.sy.horloge()
    attend = t is not None and t >= sous
    if attend:
        f.sim.arreter(ep.id)
        f.evenement("debut_pause", "refroidissement {} avant « {} » : {} → {:g} °C".format(
            LIBELLES_PAUSE[quand], ep.id, _c(t), sous), quand=quand, avant=ep.id, c=t, sous_c=sous)
    ok = refroidir(f)
    if attend:
        duree, fin_c = int(f.sy.horloge() - debut), f.temperature()
        f.evenement("fin_pause", "fin du refroidissement avant « {} » : {} en {}".format(
            ep.id, _c(fin_c), _minutes(duree)),
            quand=quand, avant=ep.id, c=fin_c, duree_s=duree, ok=ok)
        if not ok:
            f.evenement("plafond", "plafond d'attente atteint avant « {} » : pas sous {:g} °C en {} (ventilateur ?)".format(
                ep.id, sous, _minutes(ATTENTE_FRAIS_S)), avant=ep.id, sous_c=sous, c=fin_c)
    return ok


def _jouer(f, ep, rejeu_rouge=False) -> dict:
    """L'épreuve, rejouée seule si un gardien l'a invalidée : sim arrêtée, PC refroidi, sim neuve.
    `rejeu_rouge` : c'est le rejeu d'une bloquante rouge, mêmes gardes de température qu'un rejeu.
    Avant chaque essai, la pause que demande gardiens.pause_voulue (départ, entre deux épreuves, rejeu)."""
    debut, thermiques = f.sy.horloge(), 0
    f.en_cours = ep.id
    for essai in range(REJEUX_MAX + 1):
        t = f.temperature()
        if not f.entamee and t is not None:
            f.evenement("depart", "départ de la fumée à {}".format(_c(t)), c=t)
        voulue = pause_voulue(t, f.entamee, bool(essai or rejeu_rouge))
        f.entamee = True
        if voulue and not _pause(f, ep, *voulue):
            r = {"id": ep.id, "statut": "invalide", "detail": "invalide : chaleur, PC pas redescendu sous {:g} °C en "
                                                              "20 min (ventilateur en panne ?)".format(voulue[1])}
            break
        dit("épreuve {}{}".format(ep.id, " (rejeu {})".format(essai) if essai else " (rejeu après rouge)" if rejeu_rouge else ""))
        r = une_fois(f, ep)
        dit("  {} : {}".format(ep.id, resume(r)))
        if not rejouable(r) or essai == REJEUX_MAX:
            break
        f.notes.append("{} invalide ({}) : rejouée seule ({}/{})".format(ep.id, r.get("detail"), essai + 1, REJEUX_MAX))
        if "chaleur" in r.get("detail", ""):
            thermiques += 1
            f.evenement("rejeu", "« {} » rejouée ({}/{}) : sim arrêtée, refroidissement puis sim neuve".format(
                ep.id, essai + 1, REJEUX_MAX), id=ep.id)
        f.sim.arreter(ep.id)
    if thermiques:
        f.evenement("fin_rejeu", "« {} » après {} rejeu(x) thermique(s) : {}".format(ep.id, thermiques, r["statut"]),
                    id=ep.id, rejeux=thermiques, issue=r["statut"])
    if essai:
        r["detail"] = "{} — après {} rejeu(x)".format(r.get("detail") or r["statut"], essai)
    r.setdefault("duree_s", int(f.sy.horloge() - debut))
    return r


def jouer(f, ep) -> dict:
    """`_jouer`, plus (T11, 30/11) : une épreuve BLOQUANTE rouge est rejouée une fois seule (sim arrêtée,
    PC refroidi, sim neuve). Verte au rejeu : la fumée continue, avec la mention « rouge puis verte »
    (page et notes : instable, jamais caché). Encore rouge : le rouge reste, le rejeu est dit."""
    r = _jouer(f, ep)
    if r["statut"] != "rouge" or not ep.bloque:
        return r
    f.notes.append("{} rouge ({}) : bloquante, rejouée une fois seule".format(ep.id, r.get("detail") or "compteur faux"))
    f.sim.arreter(ep.id)
    r2 = _jouer(f, ep, rejeu_rouge=True)
    suite = " — " + r2["detail"] if r2.get("detail") else ""
    if r2["statut"] == "vert":
        f.notes.append("{} : rouge puis verte au rejeu — à voir comme instable".format(ep.id))
        r2["detail"] = "rouge puis verte au rejeu (instable)" + suite
    elif r2["statut"] == "rouge":
        r2["detail"] = "rouge aussi au rejeu" + suite
    return r2


def derouler(f, plan, tout=False) -> list:
    """Les résultats, dans l'ordre du plan. Un 88 °C ou un domaine ≠ 43 arrête tout (Arret).
    `tout` (T11, 30/11, option --tout) : les épreuves bloquées par une bloquante ROUGE (hors socle :
    sans image, démarrage ni rtf la sim n'existe pas) sont lancées quand même, mais « non probantes »."""
    resultats, bloquees, rouges = [], {}, set()
    for ep in plan:
        cause = bloquees.get(ep.id)
        # Après un Arret, `bloquees` cite l'épreuve arrêtée, jamais dans `rouges` : plus rien ne passe en --tout.
        pour_info = bool(cause) and tout and cause in rouges
        if cause and not pour_info:
            dit("épreuve {} non lancée (« {} » n'est pas verte)".format(ep.id, cause))
            resultats.append({"id": ep.id, "statut": "non_lance",
                              "detail": "non lancée : « {} » n'est pas verte".format(cause)})
            continue
        try:
            r = jouer(f, ep)
        except Arret as a:
            f.notes.append(str(a))
            resultats.append({"id": ep.id, "statut": "invalide", "detail": "invalide : " + str(a)})
            bloquees = {e.id: ep.id for e in plan}
            continue
        if pour_info:
            if r["statut"] != "non_lance":   # non lancée (hors ligne…) : rien n'a tourné, rien à déclasser
                r = {**r, "statut": "non_probante", "constat": r["statut"], "bloquee_par": cause,
                     "detail": "non probante (bloquée par {}) — constat : {}".format(cause, resume(r))}
            resultats.append(r)
            continue
        resultats.append(r)
        if r["statut"] != "vert" and not (r["statut"] == "non_lance" and r.get("facultative")):
            if r["statut"] == "rouge" and ep.id not in SOCLE:
                rouges.add(ep.id)
            vise = [e.id for e in plan if "*" in ep.bloque or e.id in ep.bloque]
            bloquees.update({i: ep.id for i in vise if i not in bloquees and i not in {x["id"] for x in resultats}})
    return resultats
