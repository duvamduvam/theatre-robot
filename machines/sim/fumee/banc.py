"""Le banc (F1, 25/11) : la SEULE porte vers le système (classe Systeme, remplacée par un faux en
test), et les règles de l'ancien fumee.sh reprises sans changement : flock, verrou « sim occupée », sim de
quelqu'un d'autre jamais touchée, profil d'énergie (fixe, `balanced`, depuis le 06/12), courbe forte des
ventilateurs pendant la fumée (06/12), autorité X,
arbre de travail à nous.
"""
import fcntl
import json
import os
import re
import signal
import socket
import subprocess
import time
from datetime import datetime
from pathlib import Path

PEREMPTION_SIM_OCCUPEE_S = 6 * 3600   # au-delà, un sim-occupee oublié ne bloque plus (jamais effacé)
COMPOSE = Path(__file__).resolve().parents[1] / "docker-compose.yml"


def _scalaire(texte):
    texte = texte.strip()
    if len(texte) >= 2 and texte[0] == texte[-1] and texte[0] in "\"'":
        return texte[1:-1]
    return texte


def lire_compose(chemin=COMPOSE):
    """Le compose en dictionnaires, listes et chaînes (bilan L3d, 28/11 : le compose est LA liste
    des services, des images et des journaux de la sim — spec L3 décision 21).

    Lecture en stdlib, sans PyYAML (le programme tourne sur l'hôte, hors venv) : blocs de clés
    indentés et listes « - valeur » ; une valeur en ligne (même `[a, b]`) reste une chaîne, les
    commentaires (ligne ou « # » de fin) sont retirés. Le compose est écrit à la main et gravé par
    test_compose_sim.py ; ce lecteur n'a pas à comprendre plus (comparé à PyYAML par test)."""
    lignes = []
    for brute in Path(chemin).read_text(encoding="utf-8").splitlines():
        ligne = brute.split(" #")[0].rstrip()
        if ligne.strip() and not ligne.lstrip().startswith("#"):
            lignes.append((len(ligne) - len(ligne.lstrip()), ligne.strip()))

    def bloc(i, retrait):
        if lignes[i][1].startswith("- "):
            liste = []
            while i < len(lignes) and lignes[i][0] == retrait and lignes[i][1].startswith("- "):
                liste.append(_scalaire(lignes[i][1][2:]))
                i += 1
            return liste, i
        table = {}
        while i < len(lignes) and lignes[i][0] == retrait:
            cle, _, valeur = lignes[i][1].partition(":")
            i += 1
            if valeur.strip():
                table[_scalaire(cle)] = _scalaire(valeur)
            elif i < len(lignes) and lignes[i][0] > retrait:
                table[_scalaire(cle)], i = bloc(i, lignes[i][0])
            else:
                table[_scalaire(cle)] = None
        return table, i
    return bloc(0, 0)[0] if lignes else {}


def services_du_compose(chemin=COMPOSE):
    """Les services du compose de la sim, dans l'ordre du fichier (lot L3a, spec L3 décision 21)."""
    return tuple(lire_compose(chemin).get("services") or ())


# Racine des journaux, MÊME expression dans tous les services du compose (test_compose_sim.py).
JOURNAUX = "${DIDIER_SIM_JOURNAUX:-${HOME}/tmp/didier/sim}/"


def journaux_par_service(chemin=COMPOSE):
    """{service: dossier de journaux sous $DIDIER_SIM_JOURNAUX} lu sur le montage de
    /home/ros2_ws/log (bilan L3d : la liste log, log-vision… était écrite dans trois scripts)."""
    journaux = {}
    for nom, service in (lire_compose(chemin).get("services") or {}).items():
        for v in (service or {}).get("volumes") or []:
            source, _, cible = v.partition(":/home/ros2_ws/log")
            if source.startswith(JOURNAUX) and cible in ("", ":rw"):
                journaux[nom] = source[len(JOURNAUX):]
    return journaux


def journaux_du_compose(chemin=COMPOSE):
    """Les dossiers à créer AVANT `up` (sinon Docker les crée root), dans l'ordre du compose."""
    return tuple(dict.fromkeys(journaux_par_service(chemin).values()))


# Un conteneur par service, `didier-sim-<service>` : ajouter un service au compose suffit (L3b, sono).
CONTENEURS = tuple("didier-sim-" + s for s in services_du_compose())


class Refus(Exception):
    """Précondition non remplie : rien n'est lancé, code 2 (ou 0 « reporté » en minuterie)."""


class Systeme:
    """Docker, git, sensors, horloge : tout appel système passe par ici (spec §7)."""

    def __init__(self, env=None):
        self.env = dict(os.environ if env is None else env)

    def sortie(self, cmd, entree=None, cwd=None, env=None, delai=None):
        try:
            p = subprocess.run(cmd, input=entree, cwd=cwd, env={**self.env, **(env or {})},
                               capture_output=True, text=True, timeout=delai)
        except (OSError, subprocess.TimeoutExpired) as erreur:
            return 124, str(erreur)
        return p.returncode, p.stdout + p.stderr

    def lancer(self, cmd, journal):
        # Session à part : tuer l'épreuve tue tout son groupe (timeout, docker exec).
        with open(journal, "w", encoding="utf-8") as f:
            return subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=self.env,
                                    start_new_session=True)

    def tuer(self, proc):
        for sig, attente in ((signal.SIGTERM, 15), (signal.SIGKILL, 5)):
            try:
                os.killpg(proc.pid, sig)
                proc.wait(attente)
                return
            except (ProcessLookupError, subprocess.TimeoutExpired):
                continue

    def temperature(self):
        """Paquet CPU en °C ; FUMEE_THERMOMETRE=<fichier> (un nombre) le remplace (essai §8)."""
        faux = self.env.get("FUMEE_THERMOMETRE")
        if faux:
            try:
                return float(Path(faux).read_text().strip())
            except (OSError, ValueError):
                return None
        rc, texte = self.sortie(["sensors"], delai=10)
        valeurs = [float(l.split("+", 1)[1].split("°", 1)[0]) for l in texte.splitlines()
                   if l.startswith(("Package id", "Tctl:")) and "+" in l] if rc == 0 else []
        return max(valeurs) if valeurs else None

    def joignable(self, hote):
        try:
            socket.getaddrinfo(hote, 443)
            return True
        except OSError:
            return False

    def dormir(self, secondes):
        time.sleep(secondes)

    def horloge(self):
        return time.monotonic()


def journal(etat: Path, texte: str) -> None:
    """Une ligne datée dans <etat>/journal.log (borné à 2000 lignes)."""
    f = etat / "journal.log"
    with open(f, "a", encoding="utf-8") as sortie:
        sortie.write("{} {}\n".format(datetime.now().astimezone().isoformat(timespec="seconds"), texte))
    lignes = f.read_text(encoding="utf-8").splitlines(keepends=True)
    if len(lignes) > 2000:
        f.write_text("".join(lignes[-1500:]), encoding="utf-8")


ATTENTE_FILE_S = 6 * 3600   # F2 (28/11) : une fumée à la main attend son tour jusqu'à 6 h (FUMEE_VERROU_ATTENTE)


def _tickets_vivants(file: Path) -> list:
    """Les tickets « <ns>-<pid> » de la file dont le processus vit encore, du plus ancien au plus
    récent ; ceux d'un processus mort (fumée tuée par SIGKILL) sont retirés au passage."""
    vivants = []
    for t in sorted(file.iterdir()):
        try:
            os.kill(int(t.name.rsplit("-", 1)[1]), 0)
        except (IndexError, ValueError, ProcessLookupError):
            t.unlink(missing_ok=True)
            continue
        except PermissionError:
            pass   # vivant, à un autre utilisateur
        vivants.append(t)
    return vivants


def prendre_flock(etat: Path, attente_s: float, dormir=time.sleep, dire=None):
    """Jamais deux fumées à la fois ; rend le descripteur à garder.
    F2 (28/11) : FILE D'ATTENTE. Une demande qui attend (attente_s > 0) pose un ticket
    <etat>/file/<ns>-<pid> ; seul le plus ancien ticket vivant tente le flock, les autres attendent
    leur tour (au plus attente_s, puis refus), sans jamais toucher à la fumée en cours. Sans attente
    (minuterie) : pas de ticket, et refus si le flock est pris OU si une fumée attend déjà son tour."""
    fd = os.open(etat / "verrou", os.O_WRONLY | os.O_CREAT, 0o644)
    file = etat / "file"
    file.mkdir(exist_ok=True)
    ticket = file / "{:020d}-{}".format(time.time_ns(), os.getpid()) if attente_s > 0 else None
    if ticket:
        ticket.touch()
    fin, annonce = time.monotonic() + attente_s, False
    try:
        while True:
            devant = [t for t in _tickets_vivants(file) if ticket is None or t.name < ticket.name]
            if not devant:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return fd
                except BlockingIOError:
                    pass
            if time.monotonic() >= fin:
                os.close(fd)
                raise Refus("une autre fumée tient le verrou ({}/verrou){}".format(
                    etat, ", {} attendent leur tour".format(len(devant)) if devant else ""))
            if dire and not annonce:
                annonce = True
                dire("en attente de son tour : une autre fumée tourne{} ; jusqu'à {} min".format(
                    ", {} demande(s) devant".format(len(devant)) if devant else "", int(attente_s // 60)))
            dormir(1)
    finally:
        if ticket:
            ticket.unlink(missing_ok=True)


def verrou_sim(chemin: Path, forcer: bool, notes: list, maintenant=None):
    """Règle du 18/11 : « fumee … » = reste (le flock est à nous), retiré ; périmé (6 h) : ignoré ;
    sinon refus, sauf --forcer-verrou (noté). Pose ensuite « fumee HH:MM » si absent (O_EXCL)."""
    maintenant = maintenant or time.time()
    if chemin.exists():
        qui = "".join(c for c in (chemin.read_text(errors="replace").splitlines() or [""])[0] if c.isprintable())[:80]
        age = maintenant - chemin.stat().st_mtime
        if qui.startswith("fumee "):
            chemin.unlink(missing_ok=True)
        elif age >= PEREMPTION_SIM_OCCUPEE_S:
            notes.append("verrou « sim occupée » de « {} » périmé ({} h) : ignoré, pas effacé".format(qui, int(age // 3600)))
        elif forcer:
            notes.append("verrou « sim occupée » de « {} » outrepassé (--forcer-verrou)".format(qui))
        else:
            raise Refus("la sim est réservée par « {} » ({}, posé il y a {} min) ; --forcer-verrou si "
                        "tu sais qu'elle est finie".format(qui, chemin, int(age // 60)))
    if chemin.exists():
        return None
    chemin.parent.mkdir(parents=True, exist_ok=True)
    contenu = "fumee {}\n".format(datetime.now().strftime("%H:%M"))
    try:
        with open(chemin, "x", encoding="utf-8") as f:
            f.write(contenu)
    except FileExistsError:
        # Le sien gagne : continuer, c'était recréer puis supprimer SES conteneurs (mêmes noms).
        raise Refus("la sim vient d'être réservée par quelqu'un d'autre ({})".format(chemin)) from None
    return contenu


def liberer_verrou_sim(chemin: Path, contenu) -> None:
    """Ne retire que NOTRE ligne, intacte."""
    try:
        if contenu and chemin.read_text(encoding="utf-8") == contenu:
            chemin.unlink()
    except OSError:
        pass


def conteneurs_libres(sy: Systeme) -> None:
    """Un conteneur de la sim vivant = la sim de quelqu'un : refus, JAMAIS tué. Arrêté = reste
    (PC éteint pendant une fumée) : retiré par `docker rm` SANS -f (refuse s'il tourne)."""
    _, noms = sy.sortie(["docker", "ps", "-a", "--format", "{{.Names}}"])
    for nom in CONTENEURS:
        if nom not in noms.split():
            continue
        _, etat = sy.sortie(["docker", "inspect", "-f", "{{.State.Status}}", nom])
        if etat.strip() in ("exited", "dead", "created") and sy.sortie(["docker", "rm", nom])[0] == 0:
            continue
        raise Refus("le conteneur {} existe déjà ({}) : c'est une sim à toi, je ne la touche pas".format(nom, etat.strip()))


def autorite_x(sy: Systeme, etat: Path, notes: list) -> None:
    """Gazebo exige une autorité X valide même headless (segfault sinon, vécu le 07/11)."""
    sy.env.setdefault("DISPLAY", ":0")
    if sy.env.get("XAUTHORITY") and Path(sy.env["XAUTHORITY"]).is_file():
        return
    sessions = sorted(Path("/run/user/{}".format(os.getuid())).glob(".mutter-Xwaylandauth.*"),
                      key=lambda p: p.stat().st_mtime, reverse=True)
    if sessions:
        sy.env["XAUTHORITY"] = str(sessions[0])
        return
    vide = etat / "xauthority-vide"
    vide.touch()
    sy.env["XAUTHORITY"] = str(vide)
    notes.append("aucune autorité X de session trouvée : Gazebo risque de ne pas démarrer")


MODES_PROFIL = ("balanced", "performance", "aucun")


class ProfilEnergie:
    """Profil d'énergie pendant la fumée (22/11) : la courbe des ventilateurs du portable suit le
    profil de power-profiles-daemon. Profil FIXE toute la fumée, `balanced` par défaut (06/12,
    décision de David : le réglage « auto » du 28/11 passait en `performance` à chaud, donc plus de
    ventilation MAIS aussi plus de puissance CPU — il se contredisait ; la ventilation forte vient
    désormais de Ventilateurs). `performance` sur demande (--profil) ; `aucun` : rien touché. SUR
    SECTEUR seulement (sur batterie on ne vide pas le pack pour un test). Jamais bloquant :
    `powerprofilesctl` absent ou en échec = réglage désactivé, une ligne au journal, la fumée
    continue. Le profil d'origine est rendu à la fin."""

    def __init__(self, sy: Systeme, etat: Path, mode: str, notes=None):
        self.sy, self.etat, self.mode = sy, etat, mode
        self.ppc = sy.env.get("FUMEE_POWERPROFILESCTL", "powerprofilesctl")
        self.notes = notes if notes is not None else []   # celles de la page (Contexte.notes)
        self.origine = self.actuel = None   # origine non None = CETTE fumée a changé le profil

    def demarrer(self) -> None:
        if self.mode == "aucun":
            journal(self.etat, "profil d'énergie : réglage coupé (--profil aucun ou FUMEE_PROFIL=0)")
            return
        try:
            secteur = Path(self.sy.env.get("FUMEE_SECTEUR", "/sys/class/power_supply/ADP0/online")).read_text().strip()
        except OSError:
            secteur = ""
        if secteur != "1":
            journal(self.etat, "profil d'énergie : pas sur secteur ({!r}), profil inchangé".format(secteur))
            return
        rc, actuel = self.sy.sortie([self.ppc, "get"], delai=10)
        actuel = actuel.strip()
        if rc != 0 or not actuel:
            journal(self.etat, "profil d'énergie : « {} get » a échoué ({}) : réglage désactivé, profil "
                               "inchangé".format(self.ppc, actuel[:120] or "rien lu"))
            return
        self.actuel = actuel
        if self.mode == actuel:
            journal(self.etat, "profil d'énergie : déjà {}".format(actuel))
            return
        # Mémorisée AVANT le set : un SIGTERM entre les deux rend quand même le profil d'origine.
        self.origine = actuel
        rc, texte = self.sy.sortie([self.ppc, "set", self.mode], delai=10)
        if rc != 0:
            journal(self.etat, "profil d'énergie : « {} set {} » a échoué ({}) : réglage désactivé, "
                               "profil laissé à {}".format(self.ppc, self.mode, texte.strip()[:120], actuel))
            return
        self.actuel = self.mode
        texte = "profil d'énergie {} : {} -> {} (départ, profil fixe)".format(
            datetime.now().strftime("%H:%M:%S"), actuel, self.mode)
        journal(self.etat, texte)
        self.notes.append(texte)
        print("[fumée] " + texte, flush=True)

    def restaurer(self) -> None:
        """Idempotent : ne rend que ce que CETTE fumée a changé (verte, rouge, invalide, SIGTERM)."""
        if self.origine is None:
            return
        origine, self.origine = self.origine, None
        if origine == self.actuel:
            journal(self.etat, "profil d'énergie : {} (celui d'origine), rien à rendre".format(origine))
        elif self.sy.sortie([self.ppc, "set", origine], delai=10)[0] == 0:
            journal(self.etat, "profil d'énergie rendu : {} -> {}".format(self.actuel, origine))
            self.actuel = origine
        else:
            journal(self.etat, "ÉCHEC : profil d'énergie NON rendu ({}) — à remettre à la main".format(origine))


# Courbe des ventilateurs pendant la fumée (06/12, accord de David pour la durée de la fumée
# SEULEMENT). Progressive depuis le soir du 06/12 (« beaucoup mieux, garde ») : l'ancienne, à 100 %
# dès 60 °C, était bruyante pour rien (CPU à 57-63 °C sur corps_sur) ; pleine à partir de 80 °C,
# là où les gardes de chaleur commencent (pause 80, interruption 85). 8 points, format d'asusctl.
COURBE_FORTE = "30c:20%,50c:30%,60c:45%,70c:70%,75c:90%,80c:100%,85c:100%,90c:100%"
COURBE_PROFIL = "balanced"     # le profil de la plateforme dont on règle la courbe (celui de la fumée)
COURBE_VENTILOS = ("cpu", "gpu")   # le troisième (mid) n'est jamais touché


def lire_courbes(texte):
    """La sortie de « asusctl fan-curve --mod-profile <profil> » → {ventilo: (data, activee)}, data au
    format de --data en valeurs BRUTES 0-255 (« 50c:2,62c:22,… »), seule forme qui se réécrit à
    l'identique (« --get-enabled » arrondit en %). {} si rien n'est lisible."""
    courbes = {}
    for nom, pwm, temp, active in re.findall(
            r"fan:\s*(\w+),\s*pwm:\s*\(([^)]*)\),\s*temp:\s*\(([^)]*)\),\s*enabled:\s*(true|false)", texte):
        pwm, temp = [int(v) for v in pwm.split(",") if v.strip()], [int(v) for v in temp.split(",") if v.strip()]
        if len(pwm) == len(temp) and pwm:
            courbes[nom.lower()] = (",".join("{}c:{}".format(t, v) for t, v in zip(temp, pwm)), active == "true")
    return courbes


class Ventilateurs:
    """Courbe forte des ventilateurs pendant la fumée (06/12, régime sobre : prévenir plutôt que
    réagir). Au départ : relevé des courbes cpu et gpu du profil `balanced` (valeurs et activation)
    AVANT toute écriture, puis courbe forte posée et activée sur ces deux ventilateurs. À la fin,
    quelle que soit la sortie (verte, rouge, exception, Ctrl-C, SIGTERM, arrêt 88 °C : `finally` de
    main) : valeurs puis activation d'origine réécrites, relues et comparées ; un écart est écrit au
    journal avec la commande pour le corriger à la main. Jamais bloquant : asusctl absent ou en
    échec = courbe non posée, une ligne au journal, la fumée continue. `--profil aucun` : rien touché.

    T88 (06/12) : une fumée tuée net (SIGKILL, PC arrêté, pas de `finally`) laissait la courbe forte,
    l'origine perdue avec le processus. L'origine est donc aussi écrite dans <etat>/ventilateurs.json
    (à côté de coeurs.json) AVANT toute écriture, effacé une fois les courbes rendues et relues. Au
    départ suivant, s'il existe : ces courbes-là sont rendues d'abord (même en `--profil aucun`) ; non
    rendues (asusctl absent…) : fichier gardé, courbe forte non posée, la fumée continue."""

    def __init__(self, sy: Systeme, etat: Path):
        self.sy, self.etat = sy, etat
        self.asusctl = sy.env.get("FUMEE_ASUSCTL", "asusctl")
        self.origine = None   # {ventilo: (data, activee)} ; non None = CETTE fumée a pu toucher
        self.posee = False    # courbe forte posée ET activée sur les deux ventilateurs (bilan)
        self.fichier = etat / "ventilateurs.json"   # l'origine, qui survit à une fumée tuée (T88)

    def _cmd(self, *args):
        return self.sy.sortie([self.asusctl, "fan-curve", "--mod-profile", COURBE_PROFIL, *args], delai=10)

    def _lire(self):
        rc, texte = self._cmd()
        courbes = lire_courbes(texte) if rc == 0 else {}
        return courbes if all(v in courbes for v in COURBE_VENTILOS) else None, texte

    def demarrer(self, mode) -> None:
        if self.fichier.exists():   # T88 : reliquat d'une fumée tuée, rendu avant de rien prendre
            self.origine = {v: tuple(c) for v, c in json.loads(self.fichier.read_text()).items()}
            journal(self.etat, "ventilateurs : courbes laissées par une fumée tuée, origine relue dans " + str(self.fichier))
            self.restaurer()
            if self.fichier.exists():
                journal(self.etat, "ventilateurs : courbes de la fumée tuée NON rendues : courbe forte non posée, "
                                   "la fumée continue")
                return
        if mode == "aucun":
            journal(self.etat, "ventilateurs : rien touché (--profil aucun ou FUMEE_PROFIL=0)")
            return
        origine, texte = self._lire()
        if origine is None:
            journal(self.etat, "ventilateurs : courbes illisibles ({}) : courbe forte non posée, la fumée "
                               "continue".format(texte.strip()[:120] or "rien lu"))
            return
        # Mémorisée AVANT toute écriture : une sortie entre deux appels rend quand même l'origine.
        # Au journal aussi : après un SIGKILL (pas de finally), c'est la seule trace pour la remettre.
        self.origine = {v: origine[v] for v in COURBE_VENTILOS}
        provisoire = self.fichier.with_suffix(".tmp")   # écriture atomique : jamais un fichier à moitié
        provisoire.write_text(json.dumps(self.origine))
        provisoire.replace(self.fichier)
        journal(self.etat, "ventilateurs : origine relevée ({}) : {}".format(COURBE_PROFIL, ", ".join(
            "{} {} {}".format(v, d, "activée" if a else "désactivée") for v, (d, a) in self.origine.items())))
        for v in COURBE_VENTILOS:
            for args in (("--fan", v, "--data", COURBE_FORTE), ("--fan", v, "--enable-fan-curve", "true")):
                rc, texte = self._cmd(*args)
                if rc != 0:
                    journal(self.etat, "ventilateurs : « {} » a échoué ({}) : courbe d'origine rendue, la fumée "
                                       "continue".format(" ".join(args), texte.strip()[:120]))
                    self.restaurer()
                    return
        self.posee = True
        texte = "ventilateurs : courbe forte posée ({}, {} : {})".format(
            COURBE_PROFIL, "+".join(COURBE_VENTILOS), COURBE_FORTE)
        journal(self.etat, texte)
        print("[fumée] " + texte, flush=True)

    def restaurer(self) -> None:
        """Idempotent ; ne lève jamais (appelé dans `finally`)."""
        if self.origine is None:
            return
        origine, self.origine, self.posee = self.origine, None, False
        for v, (data, activee) in origine.items():
            self._cmd("--fan", v, "--data", data)   # les valeurs d'abord : écrire une courbe peut l'activer
            self._cmd("--fan", v, "--enable-fan-curve", "true" if activee else "false")
        relue, _ = self._lire()
        if relue is not None and all(relue[v] == origine[v] for v in origine):
            self.fichier.unlink(missing_ok=True)   # rendues et relues : plus rien à reprendre
            journal(self.etat, "ventilateurs : courbes d'origine rendues ({})".format(
                ", ".join("{} {}".format(v, "activée" if a else "désactivée") for v, (_, a) in origine.items())))
            return
        journal(self.etat, "ÉCHEC : courbes des ventilateurs NON rendues — à remettre à la main : " + " ; ".join(
            "{0} fan-curve --mod-profile {1} --fan {2} --data {3} && {0} fan-curve --mod-profile {1} --fan {2} "
            "--enable-fan-curve {4}".format(self.asusctl, COURBE_PROFIL, v, d, "true" if a else "false")
            for v, (d, a) in origine.items()))


def preparer_arbre(sy: Systeme, depot: Path, arbre: Path, rev: str, hors_ligne: bool):
    """La révision testée dans NOTRE arbre de travail (worktree git, recréé si absent), jamais le
    checkout de David. Rend (sha complet, branche affichée)."""
    if arbre.resolve() == depot.resolve() or depot.resolve() in arbre.resolve().parents:
        raise Refus("l'arbre de la fumée ne peut pas être le checkout de David ({})".format(arbre))
    git = ["git", "-C", str(depot)]
    cible = rev
    if not hors_ligne:
        if rev.startswith("#"):
            if sy.sortie(git + ["fetch", "-q", "origin", "pull/{}/head".format(rev[1:])])[0] != 0:
                raise Refus("PR {} introuvable sur origin".format(rev))
            cible = "FETCH_HEAD"
        else:
            sy.sortie(git + ["fetch", "-q", "origin"])
    rc, sha = sy.sortie(git + ["rev-parse", "--verify", "-q", cible + "^{commit}"])
    if rc != 0:
        raise Refus("révision {} inconnue du dépôt{}".format(rev, " (hors ligne : elle doit être locale)" if hors_ligne else ""))
    sha = sha.strip()
    if not (arbre / ".git").exists():
        if arbre.exists() and any(arbre.iterdir()):
            raise Refus("{} existe et n'est pas un arbre de la fumée : je n'y touche pas".format(arbre))
        sy.sortie(git + ["worktree", "prune"])
        if sy.sortie(git + ["worktree", "add", "--detach", str(arbre), sha])[0] != 0:
            raise Refus("impossible de créer l'arbre de travail {}".format(arbre))
    # Arbre à nous : il est remis exactement sur la révision (résidus d'une fumée tuée compris).
    for cmd in (["checkout", "-q", "--detach", "--force", sha], ["clean", "-fdq"]):
        if sy.sortie(["git", "-C", str(arbre)] + cmd)[0] != 0:
            raise Refus("arbre {} : git {} a échoué".format(arbre, cmd[0]))
    branche = {"origin/main": "main", "main": "main"}.get(rev, rev)
    return sha, branche
