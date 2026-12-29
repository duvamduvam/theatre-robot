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

La page scène est tenue ouverte (battement de présence, publier_ordre.py --flux) et l'IMPRO allumée
avant le premier pas : éteinte au démarrage, elle laisserait Didier muet et sans initiative (28/12).
Le déroulé écrit une ligne IMPRO à chaque changement, avec sa cause.

Scénario (format minimal, rien d'un langage de script) :
  {"nom": "...", "monde": "chantiers", "pas": [
     {"dire": "go"},                                   un message sur chat_text
     {"bouton": "go"},                                 go | stop | route_on, comme la page scène
     {"attendre_s": 20},                               une pause
     {"attendre": "route_goto_result", "delai_max_s": 90},   un topic reçu au moins une fois
     {"dire": "...", "quand": {"distance_max_m": {"objet": "table_basse", "m": 9}, "en_marche": true},
      "delai_max_s": 120}]}
`quand` (dire ou bouton) : distance_max_m (pose vraie, ancre du POI de la carte) et/ou en_marche
(route on ET vitesse > 0 ou inconnue, comme le corps) et/ou sans_panne_conversation (aucune panne
de type chat de la régie en cours : deaf, garble, mute, delay, phantom... ; une panne pause ne compte
pas ; T136 : les questions de mémoire tombaient dans une panne). `attendre: route_goto_result` sort
aussi sur un refus du corps (réponse « dropped » à un aller_voir : pas de goto, journalisé). Délai
dépassé : on le note dans le déroulé et on continue (la phrase
est alors dite quand même). SIM-ONLY, domaine 43. Le verrou ~/tmp/didier/sim-occupee est pris au
début et rendu à la fin ; pris par un autre, l'outil refuse. Tests : packages/didier_core/test/unit/
test_seance_synthetique.py.

Le déroulé date « DAVID » à l'ARRIVÉE de l'ordre (accusé reçu), l'heure d'envoi entre parenthèses
(T129 : les ordres passent par UN processus gardé ouvert, `publier_ordre.py --flux`) et finit par le
délai envoi->accusé (médian, max). Il écrit une ligne PANNE début/fin pour chaque panne de la régie
(`rehearsal/journal`) et marque « (injecté : garble|phantom) » l'ENTENDU qu'elle a fabriqué (T138).
Il déclare « ⚠️ COINCÉ à t s (raison) » et arrête la séance comme à 85 °C quand le corps sûr reste
`corps_sur_coince` COINCE_S, ou que roulis/tangage dépassent PENCHE_DEG pendant PENCHE_S (T133).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import select
import shutil
import statistics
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
COINCE_S = 60.0             # T133 : cause `corps_sur_coince` tenue au moins aussi longtemps = séance perdue
PENCHE_DEG = 20.0           # T133 : |roulis| ou |tangage| au-delà de cet angle (strictement)...
PENCHE_S = 5.0              # ... tenu au moins aussi longtemps = basculé
DELAI_ECOUTE_S = 60.0       # attente de chat_state=listening avant une phrase (comme validate-conversation)
DELAI_QUAND_DEFAUT_S = 120.0
# Topics enregistrés (relatifs) : tout ce que le déroulé raconte ; `attendre` n'en vise pas d'autres.
JOURNAL = ("chat_transcript", "jeu/chat_move", "rehearsal/chat_move", "rehearsal/chat_move_reply",
           "corps/etat", "corps_sur/etat", "route_state", "route_speed", "route_goto",
           "route_goto_result", "jeu/journal", "chat_state", "rehearsal/journal", "jeu/impro_state")
LATCHES = ("corps/etat", "corps_sur/etat", "route_state", "chat_state", "jeu/impro_state")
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
    if not isinstance(s.get("scenario_regie", "chantiers"), str) or not s.get("scenario_regie", "chantiers"):
        raise ValueError("scénario : « scenario_regie » (texte) facultatif, défaut « chantiers »")
    return s


def scenario_regie(scenario: dict) -> str:
    """Scénario de la régie à lancer (T139) : clé facultative « scenario_regie », défaut « chantiers »."""
    return scenario.get("scenario_regie", "chantiers")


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
    if not isinstance(q, dict) or not q or set(q) - {"distance_max_m", "en_marche", "sans_panne_conversation"}:
        raise ValueError(f"{quoi} : « quand » = distance_max_m, en_marche et/ou sans_panne_conversation, rien d'autre")
    for cle in ("en_marche", "sans_panne_conversation"):
        if cle in q and q[cle] is not True:
            raise ValueError(f"{quoi} : « {cle} » vaut true")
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
    """Didier ROULE : route on ET vitesse > 0, vitesse INCONNUE comprise (même règle que le corps,
    `Situation.moving` de didier_vision/ai/situation.py : route_speed n'est pas latché, il peut ne
    jamais avoir été reçu alors que la route roule ; T154)."""
    if route_state != "on":
        return False
    if route_speed is None:
        return True
    try:
        return float(route_speed) > 0.0
    except (TypeError, ValueError):
        return False


def refus_goto(reponse) -> bool:
    """Réponse du corps (JSON déjà lu) qui refuse un « aller voir » : aucun goto ne suivra (T154)."""
    return (isinstance(reponse, dict) and reponse.get("effect") == "dropped"
            and (reponse.get("demande") or {}).get("cmd") == "aller_voir")


def condition_ok(quand: dict, pose, pois: dict, route_state, route_speed, panne_chat: bool = False) -> bool:
    """Toutes les conditions de `quand` tenues ; pose inconnue = distance non tenue.
    `panne_chat` : une panne de type chat est en cours (Formateur.panne_chat_en_cours)."""
    if "distance_max_m" in quand:
        d = quand["distance_max_m"]
        if pose is None or math.dist(pose[:2], pois[d["objet"]]) > d["m"]:
            return False
    if quand.get("en_marche") and not en_marche(route_state, route_speed):
        return False
    if quand.get("sans_panne_conversation") and panne_chat:
        return False
    return True


# --- Déroulé (pur) --------------------------------------------------------------------------

def pose_de(odom: dict):
    """(x, y, cap, roulis, tangage, z) depuis un message Odometry (dict), ou None ; angles en degrés."""
    try:
        p = odom["pose"]["pose"]
        q = p["orientation"]
        cap = math.atan2(2 * (q["w"] * q["z"] + q["x"] * q["y"]), 1 - 2 * (q["y"] ** 2 + q["z"] ** 2))
        roulis = math.atan2(2 * (q["w"] * q["x"] + q["y"] * q["z"]), 1 - 2 * (q["x"] ** 2 + q["y"] ** 2))
        tangage = math.asin(max(-1.0, min(1.0, 2 * (q["w"] * q["y"] - q["z"] * q["x"]))))
        return (p["position"]["x"], p["position"]["y"], math.degrees(cap),
                math.degrees(roulis), math.degrees(tangage), p["position"]["z"])
    except (KeyError, TypeError):
        return None


def plus_proche(pose, pois: dict):
    """(nom, distance au centre) du POI le plus proche."""
    return min(((n, math.dist(pose[:2], xy)) for n, xy in pois.items()), key=lambda c: c[1])


def ligne_pose(pose, pois: dict) -> str:
    nom, d = plus_proche(pose, pois)
    return (f"POSE   x={pose[0]:.1f} y={pose[1]:.1f} z={pose[5]:.2f} cap={pose[2]:.0f}° "
            f"roulis={pose[3]:.1f}° tangage={pose[4]:.1f}° ; le plus proche : {nom} à {d:.1f} m (centre)")


class Detecteur:
    """T133 : Didier coincé ou basculé, la séance est perdue (rien ne le dégage en sim). Pur : le
    temps et les mesures sont passés. `verifier` rend la raison (texte) ou None."""

    def __init__(self):
        self.coince_depuis = self.penche_depuis = None

    def verifier(self, maintenant: float, pose, cause) -> str | None:
        if cause == "corps_sur_coince":
            self.coince_depuis = maintenant if self.coince_depuis is None else self.coince_depuis
            if maintenant - self.coince_depuis >= COINCE_S:
                return f"corps sûr corps_sur_coince depuis {maintenant - self.coince_depuis:.0f} s"
        else:
            self.coince_depuis = None
        if pose and (abs(pose[3]) > PENCHE_DEG or abs(pose[4]) > PENCHE_DEG):
            self.penche_depuis = maintenant if self.penche_depuis is None else self.penche_depuis
            if maintenant - self.penche_depuis >= PENCHE_S:
                return (f"basculé : roulis {pose[3]:.0f}° tangage {pose[4]:.0f}° "
                        f"depuis {maintenant - self.penche_depuis:.0f} s")
        else:
            self.penche_depuis = None
        return None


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
        self.pannes: dict[str, tuple] = {}   # id -> (libellé, stamp du début), pannes en cours
        self.fantomes: list[str] = []         # textes phantom injectés, pas encore « entendus »

    def texte(self, ligne: dict):
        topic = ligne["topic"][len(self.ns) + 1:]
        msg = ligne["payload"].get("msg")
        j = _json(msg)
        if topic == "chat_transcript" and isinstance(j, dict):
            if j.get("role") == "didier":
                return f"DIDIER : « {j.get('text', '')} »"
            return f"ENTENDU ({j.get('role')}) : « {j.get('text', '')} »{self._injecte(j.get('text', ''))}"
        if topic == "rehearsal/journal" and isinstance(j, dict):
            return self._panne(j, ligne["stamp"])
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
        if topic == "jeu/impro_state" and isinstance(j, dict):
            cle = (j.get("impro"), j.get("cause"))
            return self._change(topic, cle, f"IMPRO : {cle[0]} ({cle[1]})")
        if topic == "jeu/journal" and isinstance(j, dict):
            if j.get("type") == "corps_etat":
                return None   # déjà dit par corps/etat
            pourquoi = (j.get("payload") or {}).get("pourquoi", "")
            return f"JEU [{j.get('type')}] : {pourquoi}"
        return None

    def _injecte(self, texte: str) -> str:
        """« (injecté : garble|phantom) » si l'énoncé vient d'une panne chat de la régie."""
        if texte.strip() in self.fantomes:
            self.fantomes.remove(texte.strip())
            return " (injecté : phantom)"
        if any(libelle == "chat/garble" for libelle, _ in self.pannes.values()):
            return " (injecté : garble)"
        return ""

    def panne_chat_en_cours(self) -> bool:
        """Une panne de type chat (libellé « chat » ou « chat/<op> ») a commencé et pas fini."""
        return any(libelle == "chat" or libelle.startswith("chat/") for libelle, _ in self.pannes.values())

    def _panne(self, j: dict, stamp: float):
        """Lignes PANNE début/fin depuis le journal du régisseur (fault_start, fault_stop)."""
        if j.get("type") not in ("fault_start", "fault_stop"):
            return None
        p = j.get("payload") or {}
        fid, ftype = p.get("id"), p.get("type")
        libelle = f"chat/{p['params']['op']}" if ftype == "chat" and "op" in (p.get("params") or {}) else ftype
        if j["type"] == "fault_start":
            self.pannes[fid] = (libelle, stamp)
            if libelle == "chat/phantom":
                self.fantomes.append(str(p["params"].get("params", {}).get("text", "")).strip())
            return f"PANNE début : {fid} ({libelle})"
        _, debut = self.pannes.pop(fid, (libelle, stamp))
        return f"PANNE fin : {fid} ({libelle}), durée {stamp - debut:.1f} s"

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


class Coince(Refus):
    """T133 : Didier coincé ou basculé ; le déroulé le dit sans le préfixe « ARRÊT »."""


class Emetteur:
    """UN processus `publier_ordre.py --flux` gardé ouvert dans le conteneur monde (T129) : un ordre
    par ligne JSON, une réponse par ligne. Relancé s'il est mort."""

    def __init__(self, ns: str = NS):
        self.ns, self.proc = ns, None

    def _lancer(self) -> None:
        pre = "source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && "
        self.proc = subprocess.Popen(
            ["docker", "exec", "-i", MONDE, "bash", "-c", pre + f"exec python3 -u /home/ros2_ws/publier_ordre.py --flux {self.ns}"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        if "pret" not in (self._lire(120) or {}):
            raise Refus("l'émetteur d'ordres (publier_ordre.py --flux) ne démarre pas")

    def _lire(self, delai: float):
        if not select.select([self.proc.stdout], [], [], delai)[0]:
            return None
        try:
            return json.loads(self.proc.stdout.readline())
        except ValueError:
            return None

    def envoyer(self, topic: str, msg: str) -> dict:
        """Rend la réponse du processus ({"ok", "qui"} ou {"erreur"}) ; jamais d'exception."""
        try:
            if self.proc is None or self.proc.poll() is not None:
                self._lancer()
            self.proc.stdin.write(json.dumps({"topic": topic, "msg": msg}, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
            return self._lire(40) or {"erreur": "pas de réponse de l'émetteur en 40 s"}
        except (OSError, Refus) as e:
            return {"erreur": str(e) or repr(e)}

    def fermer(self) -> None:
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.close()
                self.proc.wait(10)
            except (OSError, subprocess.TimeoutExpired):
                self.proc.kill()


class Seance:
    def __init__(self, scenario: dict, pois: dict, sortie: Path, muet: bool = True):
        self.sc, self.pois, self.sortie = scenario, pois, sortie
        self.t0 = time.time()
        self.fmt = Formateur()
        self.etat = {"route_state": None, "route_speed": None, "chat_state": None, "jeu/impro_state": None}
        self.recu: dict[str, float] = {}      # topic relatif -> stamp du dernier message
        self.refus_goto_stamp = 0.0           # stamp du dernier aller_voir refusé par le corps
        self.offset = 0
        self.cap: Path | None = None          # dossier des captures vu de l'hôte
        self.pose = None
        self.derniere_pose = self.derniere_chaleur = 0.0
        self.seance_lancee = False
        self.emetteur = Emetteur()
        self.detecteur = Detecteur()
        self.cause_corps = None
        self.delais: list[float] = []         # envoi -> accusé, par ordre acquitté (T129)
        self.deroule = (sortie / "deroule.md").open("w", encoding="utf-8")
        self.ecrire(f"# Déroulé — {scenario['nom']}", brut=True)
        self.ecrire("**Séance muette** (micro et haut-parleur factices)." if muet else "**Séance avec son** (audio réel).", brut=True)
        self.ecrire(f"Scénario de la régie : {scenario_regie(scenario)}.", brut=True)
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
        raison = self.detecteur.verifier(maintenant, self.pose, self.cause_corps)
        if raison:
            raise Coince(f"COINCÉ à {maintenant - self.t0:.0f} s ({raison})")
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
        if topic == "rehearsal/chat_move_reply" and refus_goto(_json(msg)):
            self.refus_goto_stamp = ligne["stamp"]
        if topic == "corps/etat":
            j = _json(msg)
            self.cause_corps = j.get("cause") if isinstance(j, dict) else None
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

    # -- publication : même garde que les épreuves (publier_ordre.py, UN message, accusé de réception),
    # mais par le processus gardé ouvert de l'Emetteur
    def publier(self, topic: str, valeur) -> tuple[float, float, bool]:
        """(heure d'envoi, heure d'arrivée = accusé, acquitté ?) ; l'échec est écrit au déroulé."""
        envoi = time.time()
        r = self.emetteur.envoyer(topic, json.dumps(valeur, ensure_ascii=False))
        arrivee = time.time()
        if "ok" in r:
            self.delais.append(arrivee - envoi)
            return envoi, arrivee, True
        self.ecrire(f"⚠️ publication sur {topic} en échec : {str(r.get('erreur'))[:200]}")
        return envoi, arrivee, False

    def allumer_impro(self) -> None:
        """Le bouton IMPRO de la page, jusqu'à la confirmation du sélecteur (l'accusé peut venir d'un autre
        abonné) ; refusée (corps sûr verrouillé, par exemple), le déroulé le dit."""
        self.ecrire("DAVID allume l'IMPRO")
        for _ in range(3):
            self.publier("jeu/impro", "on")
            if self.attendre_jusqua(lambda: (_json(self.etat["jeu/impro_state"]) or {}).get("impro") == "on", 5):
                return
        self.ecrire(f"⚠️ impro pas allumée après 3 « on » (jeu/impro_state={self.etat['jeu/impro_state']}) : "
                    "Didier ne prendra aucune initiative")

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
        envoi, arrivee, ok = self.publier("chat_text", texte)
        self.sonder()   # ce que le journal a vu avant l'arrivée passe avant la ligne DAVID
        self.ecrire(f"DAVID : « {texte} » (envoyé à {envoi - self.t0:.1f} s{'' if ok else ', NON acquitté'})", arrivee)

    def resume_delais(self) -> str:
        """Une ligne : délai envoi->accusé, médian et max (critère T129 : médian < 1 s)."""
        if not self.delais:
            return "Délai envoi->accusé : aucun ordre acquitté."
        d = sorted(self.delais)
        return (f"Délai envoi->accusé : médian {statistics.median(d):.2f} s, max {d[-1]:.2f} s "
                f"({len(d)} ordres acquittés).")

    def jouer(self) -> None:
        for i, p in enumerate(self.sc["pas"], 1):
            if "quand" in p:
                delai = p.get("delai_max_s", DELAI_QUAND_DEFAUT_S)
                if not self.attendre_jusqua(lambda: condition_ok(p["quand"], self.pose, self.pois,
                                                                 self.etat["route_state"], self.etat["route_speed"],
                                                                 self.fmt.panne_chat_en_cours()), delai):
                    self.ecrire(f"⚠️ délai dépassé ({delai:g} s) : condition {_compact(p['quand'])} jamais tenue, pas {i} joué quand même")
            if "dire" in p:
                self.dire(p["dire"])
            elif "bouton" in p:
                self.bouton(p["bouton"])
            elif "attendre_s" in p:
                self.dormir(p["attendre_s"])
            else:
                depuis = time.time()
                refus = p["attendre"] == "route_goto_result"
                if not self.attendre_jusqua(lambda: self.recu.get(p["attendre"], 0) > depuis
                                            or (refus and self.refus_goto_stamp > depuis), p["delai_max_s"]):
                    self.ecrire(f"⚠️ délai dépassé ({p['delai_max_s']:g} s) : rien reçu sur {p['attendre']}")
                elif refus and self.recu.get(p["attendre"], 0) <= depuis:
                    self.ecrire("attente de route_goto_result close : le corps a refusé l'aller_voir (aucun goto émis)")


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
            r = subprocess.run([str(ICI / "seance-chantiers.sh"), *(() if a.son else ("--muet",)), "--scenario", scenario_regie(scenario), "--monde", "chantiers"], stdout=log, stderr=subprocess.STDOUT)
        if r.returncode:
            raise Refus(f"seance-chantiers.sh a échoué (code {r.returncode}, voir seance-chantiers.log)")
        seance = Seance(scenario, pois, sortie, muet=not a.son)
        attendre_processus()
        attendre_tete()
        seance.t0 = time.time()   # avant l'enregistreur : ses rejeux d'états latchés tombent après zéro
        demarrer_enregistreur(seance, identifiant, journaux)
        seance.allumer_impro()
        seance.jouer()
        seance.dormir(5)
    except Refus as e:
        print(f"arrêt : {e}", file=sys.stderr)
        if seance:
            seance.ecrire(f"⚠️ {e}" if isinstance(e, Coince) else f"⚠️ ARRÊT : {e}")
        code = 1
    finally:
        if seance:
            arreter_enregistreur(identifiant)
            try:
                seance.sonder()
            except Refus:
                pass
            seance.emetteur.fermer()
            seance.ecrire(seance.resume_delais(), brut=True)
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
