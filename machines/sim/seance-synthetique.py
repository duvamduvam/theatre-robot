#!/usr/bin/env python3
"""Séance sim SYNTHÉTIQUE (17/12) : l'agent JOUE une séance comme David, sans David au micro.

Lance la vraie pile (`seance-chantiers.sh`), enregistre les topics (capture_topics.py, dans le
conteneur `monde`), dit les phrases d'un scénario par `chat_text` (le clavier de la page scène) et
appuie sur les mêmes boutons que la page (GO, STOP, Route ON), puis écrit `deroule.md` : une ligne
horodatée par événement, à lire par un humain. AUCUN verdict : l'agent lit le déroulé et ouvre les
tickets. Ce n'est pas une épreuve de fumée.

  seance-synthetique.py <scenario.json> [--sortie DIR] [--son]

MUETTE PAR DÉFAUT (17/12, bureau partagé) : micro et haut-parleur factices (`seance-chantiers.sh
--muet`, tete/arecord + tete/aplay) ; `--son` rend l'audio réel. Le déroulé le dit en tête.

Scénario (format minimal, rien d'un langage de script) :
  {"nom": "...", "monde": "chantiers", "pas": [
     {"dire": "go"},                                   un message sur chat_text
     {"bouton": "go"},                                 go | stop | route_on, comme la page scène
     {"attendre_s": 20},                               une pause
     {"attendre": "route_goto_result", "delai_max_s": 90},   un topic reçu au moins une fois
     {"dire": "...", "quand": {"distance_max_m": {"objet": "table_basse", "m": 9}, "en_marche": true},
      "delai_max_s": 120}]}
`quand` (dire ou bouton) : distance_max_m (pose vraie, ancre du POI de la carte) et/ou en_marche
(route on ET vitesse > 0). Délai dépassé : on le note dans le déroulé et on continue (la phrase
est alors dite quand même). SIM-ONLY, domaine 43. Le verrou ~/tmp/didier/sim-occupee est pris au
début et rendu à la fin ; pris par un autre, l'outil refuse. Tests : packages/didier_core/test/unit/
test_seance_synthetique.py.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
POIS_YAML = RACINE / "packages/didier_rehearsal/config/chantiers.yaml"
VERROU = Path.home() / "tmp/didier/sim-occupee"
SORTIES = Path.home() / "tmp/didier/seances-synth"
NS = "/didier"
MONDE = "didier-sim-monde"
BOUTONS = ("go", "stop", "route_on")
PERIODE_POSE_S = 5.0
PERIODE_CHALEUR_S = 30.0
CHALEUR_MAX_C = 85.0
DELAI_ECOUTE_S = 60.0       # attente de chat_state=listening avant une phrase (comme validate-conversation)
DELAI_QUAND_DEFAUT_S = 120.0
# Topics enregistrés (relatifs) : tout ce que le déroulé raconte ; `attendre` n'en vise pas d'autres.
JOURNAL = ("chat_transcript", "jeu/chat_move", "rehearsal/chat_move", "rehearsal/chat_move_reply",
           "corps/etat", "corps_sur/etat", "route_state", "route_speed", "route_goto",
           "route_goto_result", "jeu/journal", "chat_state")
LATCHES = ("corps/etat", "corps_sur/etat", "route_state", "chat_state")
ODOM = "ground_truth/odom"
CLES_PAS = {"dire", "bouton", "attendre_s", "attendre", "quand", "delai_max_s"}


# --- Scénario (pur) -------------------------------------------------------------------------

def lire_scenario(texte: str, pois: dict | None = None) -> dict:
    """JSON -> scénario validé ; ValueError (message précis, « pas n »)."""
    try:
        s = json.loads(texte)
    except ValueError as e:
        raise ValueError(f"JSON illisible : {e}")
    if not isinstance(s, dict) or not isinstance(s.get("nom"), str) or not s["nom"]:
        raise ValueError("scénario : « nom » (texte) obligatoire")
    if s.get("monde") != "chantiers":
        raise ValueError("scénario : seul le monde « chantiers » est joué")
    if not isinstance(s.get("pas"), list) or not s["pas"]:
        raise ValueError("scénario : « pas » doit être une liste non vide")
    for i, p in enumerate(s["pas"], 1):
        _pas(i, p, pois)
    return s


def _pas(i: int, p, pois) -> None:
    quoi = f"pas {i}"
    if not isinstance(p, dict):
        raise ValueError(f"{quoi} : un objet attendu")
    inconnues = set(p) - CLES_PAS
    if inconnues:
        raise ValueError(f"{quoi} : clé(s) inconnue(s) {sorted(inconnues)}")
    actions = [c for c in ("dire", "bouton", "attendre_s", "attendre") if c in p]
    if len(actions) != 1:
        raise ValueError(f"{quoi} : exactement une action parmi dire, bouton, attendre_s, attendre")
    a = actions[0]
    if a == "dire" and not (isinstance(p["dire"], str) and p["dire"].strip()):
        raise ValueError(f"{quoi} : « dire » veut un texte non vide")
    if a == "bouton" and p["bouton"] not in BOUTONS:
        raise ValueError(f"{quoi} : « bouton » vaut {' | '.join(BOUTONS)}")
    if a == "attendre_s" and not (_nombre(p["attendre_s"]) and p["attendre_s"] >= 0):
        raise ValueError(f"{quoi} : « attendre_s » veut un nombre >= 0")
    if a == "attendre" and p["attendre"] not in JOURNAL:
        raise ValueError(f"{quoi} : « attendre » vise un de {', '.join(JOURNAL)}")
    if "delai_max_s" in p and not (_nombre(p["delai_max_s"]) and p["delai_max_s"] > 0):
        raise ValueError(f"{quoi} : « delai_max_s » veut un nombre > 0")
    if "delai_max_s" in p and a != "attendre" and "quand" not in p:
        raise ValueError(f"{quoi} : « delai_max_s » sert à « attendre » ou à « quand »")
    if a == "attendre" and "delai_max_s" not in p:
        raise ValueError(f"{quoi} : « attendre » veut un « delai_max_s »")
    if "quand" in p:
        if a not in ("dire", "bouton"):
            raise ValueError(f"{quoi} : « quand » ne va qu'avec dire ou bouton")
        _quand(quoi, p["quand"], pois)


def _quand(quoi: str, q, pois) -> None:
    if not isinstance(q, dict) or not q or set(q) - {"distance_max_m", "en_marche"}:
        raise ValueError(f"{quoi} : « quand » = distance_max_m et/ou en_marche, rien d'autre")
    if "en_marche" in q and q["en_marche"] is not True:
        raise ValueError(f"{quoi} : « en_marche » vaut true")
    if "distance_max_m" in q:
        d = q["distance_max_m"]
        if not (isinstance(d, dict) and set(d) == {"objet", "m"} and isinstance(d["objet"], str)
                and _nombre(d["m"]) and d["m"] > 0):
            raise ValueError(f"{quoi} : distance_max_m = {{\"objet\": nom, \"m\": nombre > 0}}")
        if pois is not None and d["objet"] not in pois:
            raise ValueError(f"{quoi} : objet inconnu « {d['objet']} » (carte chantiers)")


def _nombre(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def charger_pois(chemin: Path = POIS_YAML) -> dict:
    """{nom: (x, y)} : l'ancre de chaque POI de la carte « chantiers »."""
    import yaml
    donnees = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    return {p["name"]: (float(p["x"]), float(p["y"])) for p in donnees["pois"]}


def en_marche(route_state, route_speed) -> bool:
    """Didier ROULE : route on ET vitesse > 0 (même règle que validate-conversation.sh)."""
    if route_state != "on":
        return False
    try:
        return float(route_speed) > 0.0
    except (TypeError, ValueError):
        return False


def condition_ok(quand: dict, pose, pois: dict, route_state, route_speed) -> bool:
    """Toutes les conditions de `quand` tenues ; pose inconnue = distance non tenue."""
    if "distance_max_m" in quand:
        d = quand["distance_max_m"]
        if pose is None or math.dist(pose[:2], pois[d["objet"]]) > d["m"]:
            return False
    if quand.get("en_marche") and not en_marche(route_state, route_speed):
        return False
    return True


# --- Déroulé (pur) --------------------------------------------------------------------------

def pose_de(odom: dict):
    """(x, y, cap en degrés) depuis un message Odometry (dict), ou None."""
    try:
        p = odom["pose"]["pose"]
        q = p["orientation"]
        cap = math.atan2(2 * (q["w"] * q["z"] + q["x"] * q["y"]), 1 - 2 * (q["y"] ** 2 + q["z"] ** 2))
        return p["position"]["x"], p["position"]["y"], math.degrees(cap)
    except (KeyError, TypeError):
        return None


def plus_proche(pose, pois: dict):
    """(nom, distance au centre) du POI le plus proche."""
    return min(((n, math.dist(pose[:2], xy)) for n, xy in pois.items()), key=lambda c: c[1])


def ligne_pose(pose, pois: dict) -> str:
    nom, d = plus_proche(pose, pois)
    return f"POSE   x={pose[0]:.1f} y={pose[1]:.1f} cap={pose[2]:.0f}° ; le plus proche : {nom} à {d:.1f} m (centre)"


def _json(msg):
    try:
        return json.loads(msg)
    except (TypeError, ValueError):
        return None


def _compact(v) -> str:
    return json.dumps(v, ensure_ascii=False, sort_keys=True)


class Formateur:
    """Une ligne de journal.jsonl -> le texte du déroulé (ou None). Garde de quoi ne dire un état
    latché (corps/etat, corps_sur/etat, route_state) que lorsqu'il CHANGE."""

    def __init__(self, ns: str = NS):
        self.ns = ns
        self.vu: dict[str, object] = {}

    def texte(self, ligne: dict):
        topic = ligne["topic"][len(self.ns) + 1:]
        msg = ligne["payload"].get("msg")
        j = _json(msg)
        if topic == "chat_transcript" and isinstance(j, dict):
            qui = "DIDIER" if j.get("role") == "didier" else f"ENTENDU ({j.get('role')})"
            return f"{qui} : « {j.get('text', '')} »"
        if topic == "jeu/chat_move":
            return f"GESTE demandé par la bouche : {_compact(j) if j is not None else msg}"
        if topic == "rehearsal/chat_move":
            return None   # doublon de jeu/chat_move vu du régisseur : le jeu fait foi
        if topic == "rehearsal/chat_move_reply":
            return f"RÉPONSE du corps : {_compact(j) if j is not None else msg}"
        if topic == "route_state":
            return self._change(topic, msg, f"ROUTE : {msg}")
        if topic == "route_goto":
            return f"ROUTE GOTO demandé : {msg}"
        if topic == "route_goto_result" and isinstance(j, dict):
            return (f"ROUTE GOTO fini : {j.get('name')} {j.get('result')} ({j.get('reason')}), "
                    f"parcouru {j.get('travelled')} m")
        if topic == "corps/etat" and isinstance(j, dict):
            cle = (j.get("marche"), j.get("cause"), j.get("phrase"))
            return self._change(topic, cle, f"CORPS : {j.get('marche')} / {j.get('cause')} — {j.get('phrase')}")
        if topic == "corps_sur/etat" and isinstance(j, dict):
            cle = (j.get("etat"), j.get("cause"), j.get("zone"))
            return self._change(topic, cle, f"CORPS SÛR : {j.get('etat')} zone={j.get('zone')} "
                                            f"cause={j.get('cause') or '-'} d_min={j.get('d_min_m')} m")
        if topic == "jeu/journal" and isinstance(j, dict):
            if j.get("type") == "corps_etat":
                return None   # déjà dit par corps/etat
            pourquoi = (j.get("payload") or {}).get("pourquoi", "")
            return f"JEU [{j.get('type')}] : {pourquoi}"
        return None

    def _change(self, topic, cle, texte):
        if self.vu.get(topic) == cle:
            return None
        self.vu[topic] = cle
        return texte


def temperature_max(sortie_sensors: str) -> float | None:
    """Plus haute température lue (première valeur de chaque ligne, hors seuils entre parenthèses)."""
    vals = [float(m.group(1)) for m in re.finditer(r"^[^:\n]+:\s+\+(\d+(?:\.\d+)?)°C", sortie_sensors, re.M)]
    return max(vals) if vals else None


# --- Séance (E/S) ---------------------------------------------------------------------------

class Refus(Exception):
    pass


class Seance:
    def __init__(self, scenario: dict, pois: dict, sortie: Path, muet: bool = True):
        self.sc, self.pois, self.sortie = scenario, pois, sortie
        self.t0 = time.time()
        self.fmt = Formateur()
        self.etat = {"route_state": None, "route_speed": None, "chat_state": None}
        self.recu: dict[str, float] = {}      # topic relatif -> stamp du dernier message
        self.offset = 0
        self.cap: Path | None = None          # dossier des captures vu de l'hôte
        self.pose = None
        self.derniere_pose = self.derniere_chaleur = 0.0
        self.seance_lancee = False
        self.deroule = (sortie / "deroule.md").open("w", encoding="utf-8")
        self.ecrire(f"# Déroulé — {scenario['nom']}", brut=True)
        self.ecrire("**Séance muette** (micro et haut-parleur factices)." if muet else "**Séance avec son** (audio réel).", brut=True)
        self.ecrire(f"Début {datetime.now():%Y-%m-%d %H:%M:%S}. Secondes depuis le début, horloge murale.\n", brut=True)

    def ecrire(self, texte: str, stamp: float | None = None, brut: bool = False) -> None:
        if brut:
            self.deroule.write(texte + "\n")
        else:
            self.deroule.write(f"- {(stamp or time.time()) - self.t0:7.1f} s  {texte}\n")
        self.deroule.flush()

    # -- lecture des captures
    def sonder(self) -> None:
        """Lit ce que l'enregistreur a écrit depuis la dernière fois, met à jour l'état, écrit le déroulé."""
        if self.cap is None:
            return
        try:
            with open(self.cap / "journal.jsonl", "rb") as f:
                f.seek(self.offset)
                bloc = f.read()
        except OSError:
            return
        fin = bloc.rfind(b"\n") + 1            # une ligne à demi écrite attend le tour suivant
        self.offset += fin
        for brut in bloc[:fin].decode("utf-8", "replace").splitlines():
            try:
                ligne = json.loads(brut)
            except ValueError:
                continue
            self.noter(ligne)
        try:
            odom = json.loads((self.cap / "dernier" / "didier__ground_truth__odom.json").read_text("utf-8"))
            self.pose = pose_de(odom["payload"])
        except (OSError, ValueError, KeyError):
            pass
        maintenant = time.time()
        if self.pose and maintenant - self.derniere_pose >= PERIODE_POSE_S:
            self.derniere_pose = maintenant
            self.ecrire(ligne_pose(self.pose, self.pois))
        if maintenant - self.derniere_chaleur >= PERIODE_CHALEUR_S:
            self.derniere_chaleur = maintenant
            self.surveiller_chaleur()

    def noter(self, ligne: dict) -> None:
        topic = ligne["topic"][len(NS) + 1:]
        self.recu[topic] = ligne["stamp"]
        msg = ligne["payload"].get("msg")
        if topic in self.etat:
            self.etat[topic] = msg
        texte = self.fmt.texte(ligne)
        if texte:
            self.ecrire(texte, ligne["stamp"])

    def surveiller_chaleur(self) -> None:
        try:
            r = subprocess.run(["sensors"], capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            return
        t = temperature_max(r.stdout)
        if t is not None and t > CHALEUR_MAX_C:
            raise Refus(f"température {t:.0f} °C > {CHALEUR_MAX_C:.0f} °C : arrêt de la séance")

    def dormir(self, s: float) -> None:
        fin = time.monotonic() + s
        while True:
            self.sonder()
            reste = fin - time.monotonic()
            if reste <= 0:
                return
            time.sleep(min(0.5, reste))

    def attendre_jusqua(self, cond, delai: float) -> bool:
        fin = time.monotonic() + delai
        while True:
            self.sonder()
            if cond():
                return True
            if time.monotonic() >= fin:
                return False
            time.sleep(0.5)

    # -- publication : même voie que les épreuves (publier_ordre.py, UN message, accusé de réception)
    def publier(self, topic: str, valeur) -> None:
        msg = json.dumps(valeur, ensure_ascii=False)
        r = _docker_monde(f"python3 /home/ros2_ws/publier_ordre.py {NS} {shlex.quote(topic)} {shlex.quote(msg)}", 40)
        if r.returncode:
            self.ecrire(f"⚠️ publication sur {topic} en échec : {(r.stderr or r.stdout).strip()[:200]}")

    def bouton(self, nom: str) -> None:
        """Les mêmes ordres que la page scène : GO (start si la séance ne tourne pas, puis go),
        Route ON, STOP (web_protocol : route off, console stop, régie stop, animation false)."""
        self.ecrire(f"DAVID appuie sur {nom.upper().replace('_', ' ')}")
        if nom == "route_on":
            self.publier("route", "on")
        elif nom == "go":
            if not self.seance_lancee:
                self.publier("rehearsal/cmd", "start")
                self.seance_lancee = True
            self.publier("jeu/console", {"cmd": "go", "presence": True})
        else:
            self.publier("route", "off")
            self.publier("jeu/console", {"cmd": "stop"})
            self.publier("rehearsal/cmd", "stop")
            self.publier("animation", False)

    def dire(self, texte: str) -> None:
        if not self.attendre_jusqua(lambda: self.etat["chat_state"] == "listening", DELAI_ECOUTE_S):
            self.ecrire(f"⚠️ Didier n'écoute pas (chat_state={self.etat['chat_state']}) après {DELAI_ECOUTE_S:g} s : phrase dite quand même")
        self.ecrire(f"DAVID : « {texte} »")
        self.publier("chat_text", texte)

    def jouer(self) -> None:
        for i, p in enumerate(self.sc["pas"], 1):
            if "quand" in p:
                delai = p.get("delai_max_s", DELAI_QUAND_DEFAUT_S)
                if not self.attendre_jusqua(lambda: condition_ok(p["quand"], self.pose, self.pois,
                                                                 self.etat["route_state"], self.etat["route_speed"]), delai):
                    self.ecrire(f"⚠️ délai dépassé ({delai:g} s) : condition {_compact(p['quand'])} jamais tenue, pas {i} joué quand même")
            if "dire" in p:
                self.dire(p["dire"])
            elif "bouton" in p:
                self.bouton(p["bouton"])
            elif "attendre_s" in p:
                self.dormir(p["attendre_s"])
            else:
                depuis = time.time()
                if not self.attendre_jusqua(lambda: self.recu.get(p["attendre"], 0) > depuis, p["delai_max_s"]):
                    self.ecrire(f"⚠️ délai dépassé ({p['delai_max_s']:g} s) : rien reçu sur {p['attendre']}")


def _docker_monde(cmd: str, delai: float) -> subprocess.CompletedProcess:
    pre = "source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && "
    return subprocess.run(["docker", "exec", MONDE, "bash", "-c", pre + cmd],
                          capture_output=True, text=True, timeout=delai)


def prendre_verrou() -> str:
    """Pose « agent seance-synth HH:MM » (O_EXCL) ; un verrou déjà là, quel qu'il soit : refus."""
    VERROU.parent.mkdir(parents=True, exist_ok=True)
    contenu = f"agent seance-synth {datetime.now():%H:%M}\n"
    try:
        with open(VERROU, "x", encoding="utf-8") as f:
            f.write(contenu)
    except FileExistsError:
        qui = (VERROU.read_text(errors="replace").splitlines() or ["?"])[0][:80]
        raise Refus(f"la sim est réservée par « {qui} » ({VERROU})")
    return contenu


def rendre_verrou(contenu: str) -> None:
    try:
        if VERROU.read_text(encoding="utf-8") == contenu:
            VERROU.unlink()
    except OSError:
        pass


def sim_deja_la() -> bool:
    r = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True, timeout=30)
    return any(n.startswith("didier-sim-") for n in r.stdout.split())


def demarrer_enregistreur(seance: Seance, identifiant: str, journaux: Path) -> None:
    """capture_topics.py dans le conteneur monde (détaché), PID noté pour l'arrêter sans pkill ;
    on attend PRET (abonnements appariés) depuis l'hôte, le dossier est partagé."""
    dossier = f"/home/ros2_ws/log/captures/{identifiant}"
    specs = [f"--journal {NS}/{t}=theatre_interfaces/msg/StringTime{',latche' if t in LATCHES else ''}" for t in JOURNAL]
    specs.append(f"--dernier {NS}/{ODOM}=nav_msgs/msg/Odometry")
    cmd = (f"mkdir -p {dossier} && echo $$ > {dossier}/enregistreur.pid && exec python3 -u "
           f"/home/ros2_ws/capture_topics.py enregistrer --dossier {dossier} {' '.join(specs)} "
           f">{dossier}/enregistreur.log 2>&1")
    subprocess.run(["docker", "exec", "-d", MONDE, "bash", "-c",
                    "source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && " + cmd], check=True)
    seance.cap = journaux / "log/captures" / identifiant
    fin = time.monotonic() + 120
    while not (seance.cap / "PRET").exists():
        if (seance.cap / "ECHEC").exists() or time.monotonic() > fin:
            raise Refus(f"l'enregistreur n'est pas prêt ({seance.cap})")
        time.sleep(1)


def arreter_enregistreur(identifiant: str) -> None:
    dossier = f"/home/ros2_ws/log/captures/{identifiant}"
    subprocess.run(["docker", "exec", MONDE, "bash", "-c", f"kill -TERM $(cat {dossier}/enregistreur.pid) 2>/dev/null; sleep 2"],
                   capture_output=True, timeout=30)


def attendre_processus(delai: float = 180.0) -> None:
    """Le jeu, la régie et le route_driver sont lancés par docker exec -d : on les attend avant
    d'enregistrer, sinon l'enregistreur serait « prêt » sans eux."""
    fin = time.monotonic() + delai
    for proc in ("jeu_node", "route_driver", "director"):
        while subprocess.run(["docker", "exec", MONDE, "pgrep", "-f", f"/{proc}$|/{proc} "],
                             capture_output=True).returncode:
            if time.monotonic() > fin:
                raise Refus(f"processus « {proc} » absent après {delai:g} s")
            time.sleep(3)


def attendre_tete(delai: float = 900.0) -> None:
    """La tête charge ses modèles longtemps après les autres : sans elle l'enregistreur n'apparie
    pas chat_state ni chat_move. Vu à l'essai du 17/12 : le cache whisper n'est pas monté, 480 Mo
    retéléchargés à chaque lancement, de 15 s à plus de 5 min. On attend ses éditeurs (une sonde CLI)."""
    fin = time.monotonic() + delai
    for topic in ("chat_state", "rehearsal/chat_move"):
        while not re.search(r"Publisher count: [1-9]", _docker_monde(f"ros2 topic info {NS}/{topic}", 30).stdout):
            if time.monotonic() > fin:
                raise Refus(f"la tête n'édite pas {topic} après {delai:g} s")
            time.sleep(5)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Séance sim synthétique (voir l'en-tête du fichier)")
    ap.add_argument("scenario", type=Path)
    ap.add_argument("--sortie", type=Path, default=None)
    ap.add_argument("--son", action="store_true", help="audio réel (par défaut : séance muette)")
    a = ap.parse_args(argv)
    pois = charger_pois()
    try:
        scenario = lire_scenario(a.scenario.read_text(encoding="utf-8"), pois)
    except (OSError, ValueError) as e:
        print(f"scénario refusé : {e}", file=sys.stderr)
        return 2
    sortie = a.sortie or SORTIES / f"{datetime.now():%Y%m%d-%H%M}-{scenario['nom']}"
    sortie.mkdir(parents=True, exist_ok=True)
    try:
        verrou = prendre_verrou()
    except Refus as e:
        print(f"refus : {e}", file=sys.stderr)
        return 3
    seance, identifiant, lancee, code = None, f"seance-{datetime.now():%Y%m%d-%H%M%S}", False, 0
    journaux = Path(os.environ.get("DIDIER_SIM_JOURNAUX", Path.home() / "tmp/didier/sim"))
    try:
        if sim_deja_la():
            raise Refus("des conteneurs didier-sim-* tournent déjà : jamais touchés")
        lancee = True
        with (sortie / "seance-chantiers.log").open("w") as log:
            r = subprocess.run([str(ICI / "seance-chantiers.sh"), *(() if a.son else ("--muet",))], stdout=log, stderr=subprocess.STDOUT)
        if r.returncode:
            raise Refus(f"seance-chantiers.sh a échoué (code {r.returncode}, voir seance-chantiers.log)")
        seance = Seance(scenario, pois, sortie, muet=not a.son)
        attendre_processus()
        attendre_tete()
        seance.t0 = time.time()   # avant l'enregistreur : ses rejeux d'états latchés tombent après zéro
        demarrer_enregistreur(seance, identifiant, journaux)
        seance.jouer()
        seance.dormir(5)
    except Refus as e:
        print(f"arrêt : {e}", file=sys.stderr)
        if seance:
            seance.ecrire(f"⚠️ ARRÊT : {e}")
        code = 1
    finally:
        if seance:
            arreter_enregistreur(identifiant)
            try:
                seance.sonder()
            except Refus:
                pass
            seance.ecrire(f"Fin {datetime.now():%H:%M:%S}.", brut=True)
            seance.deroule.close()
            if seance.cap and seance.cap.exists():
                shutil.copytree(seance.cap, sortie / "captures", dirs_exist_ok=True)
        if lancee:
            with (sortie / "arret.log").open("w") as log:
                subprocess.run([str(ICI / "seance-chantiers.sh"), "--stop"], stdout=log, stderr=subprocess.STDOUT)
            m = re.search(r"gardés dans (\S+)", (sortie / "arret.log").read_text(errors="replace"))
            if m and Path(m.group(1)).is_dir():
                shutil.copytree(m.group(1), sortie / "journaux-seance", dirs_exist_ok=True)
        rendre_verrou(verrou)
    print(f"séance jouée : {sortie}")
    return code


if __name__ == "__main__":
    sys.exit(main())
