"""Politique de la réflexion : QUAND réfléchir, QUAND faire parler Didier.

QUOI : `ReflectionScheduler` décide à quel moment lancer un appel de
      réflexion (événements, battement de fond) ; `SpontaneousPolicy` décide si
      le résultat peut déclencher un tour de parole spontané ; `AttenteJeu`
      suit le geste proposé jusqu'à la réponse du corps. Modules PURS
      (stdlib et theatre_contrats, horloge injectée par `now_s`) : testables sans ROS.
POURQUOI (cf. dadou_robot_ros/docs/etude-niveaux-reflexion.md §4 et §10) :
      un appel coûte 4-7 s et de l'argent ; la scène doit rester vivante sans
      que Didier interrompe quelqu'un ni parle dans le vide. Chaque garde-fou
      est gravé par un test (et vérifié par mutation).
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Optional

from theatre_contrats import corps_etat
from theatre_contrats.chat_move import CHAT_MOVE_NUMERO

# Ordre de priorité pour le libellé de raison d'un job.
_KINDS = ("david", "didier", "poi", "person_appeared", "instruction", "reflect")
# Événements qui déclenchent une réflexion à eux seuls ("didier" : non —
# sa propre parole ne justifie pas de réfléchir, et elle n'entretient pas
# non plus l'engagement, cf. _engaged).
_TRIGGERS = ("david", "poi", "person_appeared", "instruction")


@dataclass
class Job:
    deep: bool
    reason: str


class ReflectionScheduler:
    def __init__(self, min_interval_s: float = 4.0, heartbeat_s: float = 20.0,
                 debounce_s: float = 1.0, engaged_window_s: float = 60.0):
        self._min_interval_s = min_interval_s
        self._heartbeat_s = heartbeat_s
        self._debounce_s = debounce_s
        self._engaged_window_s = engaged_window_s
        self._pending: set = set()          # déclencheurs en attente
        self._reflect_pending = False
        self._last_start: Optional[float] = None
        self._last_david: Optional[float] = None
        self._last_person: Optional[float] = None

    def notify(self, kind: str, now_s: float) -> None:
        """Enregistre un événement. `kind` inconnu = ValueError (bug
        d'appelant : un événement perdu en silence serait pire)."""
        if kind not in _KINDS:
            raise ValueError(f"événement de réflexion inconnu : {kind!r}")
        if kind == "reflect":
            self._reflect_pending = True
            return
        if kind == "david":
            # Chaque nouvelle ligne repousse le debounce (laisser finir la
            # phrase) et entretient l'engagement (cf. _engaged).
            self._last_david = now_s
        if kind == "person_appeared":
            self._last_person = now_s
        if kind in _TRIGGERS:
            self._pending.add(kind)

    def person_seen(self, now_s: float) -> None:
        """Une personne est vue À CET INSTANT (appelé à chaque trame de
        suivi) : entretient l'engagement sans déclencher de réflexion."""
        self._last_person = now_s

    def _engaged(self, now_s: float) -> bool:
        """Engagé = David a parlé ou une personne a été vue depuis moins de
        engaged_window_s. Revue adversariale du 23/10 (I4) : une ligne
        "didier" ne compte PLUS — sinon boucle auto-entretenue : battement →
        tour spontané → ligne "didier" → engagement ré-armé → battement… (Didier
        parlait seul toutes les 20 s, 30 tours en 10 min devant une rue vide)."""
        for t in (self._last_david, self._last_person):
            if t is not None and now_s - t <= self._engaged_window_s:
                return True
        return False

    def _interval_ok(self, now_s: float) -> bool:
        return self._last_start is None or now_s - self._last_start >= self._min_interval_s

    def next_job(self, now_s: float, in_flight: bool,
                 deep_in_flight: bool = False, *, impro: bool = True) -> Optional[Job]:
        """Le prochain appel à lancer, ou None. `in_flight` : un appel (quel
        qu'il soit) est en vol ; `deep_in_flight` : c'est un appel PROFOND.
        Lancer un job consomme TOUS les événements en attente (il voit la
        transcription entière) ; ceux qui arrivent pendant un vol restent en
        attente → UNE seule relance après. `impro` : l'interrupteur STOP IMPRO ;
        éteint, plus de battement de fond (réfléchir sans que rien n'arrive ne sert
        qu'aux initiatives), les événements, eux, tiennent le tableau à jour."""
        if self._reflect_pending and not deep_in_flight:
            # Demande explicite de Didier : un acteur attend, on ignore
            # intervalle minimal, debounce ET l'appel ordinaire en vol
            # (01/11 : la demande attendait la fin d'un ordinaire Haiku de
            # 4-9 s — réponse « regarde ça » à 7-10 s au lieu de 3). Le node
            # jette le résultat de l'ordinaire devancé (cf. reflection_node).
            return self._start(now_s, deep=True, reason="reflect")

        if in_flight:
            return None

        if not self._interval_ok(now_s):
            return None

        triggers = set(self._pending)
        if "david" in triggers and (
                self._last_david is None or now_s - self._last_david < self._debounce_s):
            triggers.discard("david")
        if triggers:
            reason = "+".join(k for k in _KINDS if k in triggers)
            return self._start(now_s, deep=False, reason=reason)

        # Un « david » en cours de debounce n'est pas fini de parler : le
        # battement attendrait la fin de sa phrase lui aussi.
        if impro and "david" not in self._pending and self._engaged(now_s) and (
                self._last_start is None or now_s - self._last_start >= self._heartbeat_s):
            return self._start(now_s, deep=False, reason="heartbeat")
        return None

    def _start(self, now_s: float, deep: bool, reason: str) -> Job:
        self._last_start = now_s
        self._pending.clear()
        self._reflect_pending = False
        return Job(deep=deep, reason=reason)


class Flights:
    """Appels de réflexion en vol : au plus UN ordinaire et UN profond en même
    temps (01/11 : la demande profonde devance l'ordinaire, cf. next_job).
    Un ordinaire parti AVANT un profond est « devancé » : son résultat décrit
    une scène que le profond a déjà relue — le publier ferait un second tour
    spontané, en retard et en contradiction avec la réponse attendue.
    Non thread-safe : le verrou est celui du node."""

    def __init__(self):
        self._ordinary = False
        self._deep = False
        self._deep_epoch = 0   # incrémenté à chaque départ profond

    @property
    def any(self) -> bool:
        return self._ordinary or self._deep

    @property
    def deep(self) -> bool:
        return self._deep

    def start(self, job: Job) -> int:
        """Marque le job en vol ; rend son jeton (époque profonde au départ).
        Démarrer un job dont le créneau est pris = ValueError (bug d'appelant :
        next_job ne doit jamais le proposer)."""
        if job.deep:
            if self._deep:
                raise ValueError("appel profond déjà en vol")
            self._deep = True
            self._deep_epoch += 1
        else:
            if self.any:
                raise ValueError("appel en vol : pas d'ordinaire en parallèle")
            self._ordinary = True
        return self._deep_epoch

    def finish(self, job: Job) -> None:
        if job.deep:
            self._deep = False
        else:
            self._ordinary = False

    def superseded(self, job: Job, token: int) -> bool:
        """Vrai si `job` est un ordinaire devancé par un profond parti après lui."""
        return not job.deep and token != self._deep_epoch


class DeepRequests:
    """Emplacement de la demande de réflexion profonde de Didier (clé
    "reflechir"), avec UN nouvel essai si le job échoue. Revue adversariale du
    23/10 (I5) : un appel profond en échec (réseau, JSON illisible) perdait la
    demande — or Didier a PROMIS « je reprends la parole quand j'ai la
    réponse » (personas.REFLECT_TEMPLATE) et David attend. Un seul nouvel
    essai : au-delà, l'erreur n'est plus un accroc, on abandonne (warning
    côté node) plutôt que de boucler sur un fournisseur en panne.
    Non thread-safe : le verrou est celui du node."""

    def __init__(self):
        self._demande: Optional[str] = None
        self._retry = False

    def submit(self, demande: str) -> None:
        """Nouvelle demande : REMPLACE celle en attente (un seul emplacement,
        la plus récente prime) et repart avec un essai neuf."""
        self._demande = demande
        self._retry = False

    def take(self) -> tuple:
        """(demande, est_un_nouvel_essai) et vide l'emplacement ; (None,
        False) si rien n'attend."""
        demande, retry = self._demande, self._retry
        self._demande, self._retry = None, False
        return demande, retry

    def failed(self, demande: Optional[str], was_retry: bool) -> bool:
        """Le job de `demande` a échoué. Vrai = remise en attente (l'appelant
        notifie "reflect" à l'ordonnanceur) ; faux = abandon : c'était déjà le
        nouvel essai, pas de demande, ou une demande PLUS RÉCENTE attend déjà
        (elle prime, cf. submit)."""
        if demande is None or was_retry or self._demande is not None:
            return False
        self._demande, self._retry = demande, True
        return True


SILENCE_INSTALLE_S = 12.0   # sans un mot de personne


class SpontaneousPolicy:
    """Autorise (ou non) un tour de parole spontané après une réflexion. Le
    contrôle « personne ne parle EN CE MOMENT » est refait côté parole (P3) :
    ici on évite seulement d'envoyer pour rien.
    Tient aussi la mémoire des objets déjà commentés EN MARCHE (une seule
    remarque par objet, décision de David du 31/10) : vidée par
    `reset_remarks` (restart de route), sinon valable la vie du node.
    Non thread-safe : le verrou est celui du node."""

    def __init__(self, min_silence_s: float = 4.0, min_gap_s: float = 12.0):
        self._min_silence_s = min_silence_s
        self._min_gap_s = min_gap_s
        self._remarked: set = set()     # objets déjà commentés en marche

    def already_remarked(self, poi: str) -> bool:
        return poi in self._remarked

    def remarquer(self, poi: str) -> None:
        self._remarked.add(poi)

    def muet_en_marche(self, moving: bool, passing_poi: Optional[str], personne: bool = False) -> bool:
        """En roulant, il ne parle de lui-même que de l'objet qu'il croise, une fois par objet (31/10)."""
        return moving and not personne and (passing_poi is None or passing_poi in self._remarked)

    def reset_remarks(self) -> None:
        """Nouvelle traversée (route restart) : chaque objet redevient neuf."""
        self._remarked.clear()

    def allow(self, result_parler: bool, deep: bool, chat_state: str, now_s: float,
              last_transcript_s: Optional[float],
              last_spontaneous_s: Optional[float], *, moving: bool,
              passing_poi: Optional[str] = None, personne: bool = False, geste: bool = False) -> bool:
        """`moving` : Didier roule VRAIMENT (SituationBoard.moving : route on
        ET vitesse > 0). `passing_poi` : objet dont l'ENTRÉE a déclenché cette
        réflexion (None = autre déclencheur, battement compris). `personne` : quelqu'un est en vue ;
        il lui parle aussi en roulant (T297, 31/12 : la route l'avait fait taire trois minutes).
        EFFET DE BORD : un tour accordé en marche CONSOMME l'objet (plus
        jamais de remarque en marche dessus) — l'appelant ne doit donc
        appeler allow() que s'il a de quoi envoyer."""
        if deep:
            # Réponse à une DEMANDE de Didier (`demande_au_regisseur`) : TOUJOURS
            # envoyée, quoi qu'en dise le LLM — Didier a promis « je reprends
            # la parole quand j'ai la réponse » (personas.REFLECT_TEMPLATE) et
            # David attend. Vu au banc ROS du 23/10 : parler=False rendu sur
            # une demande, la réponse se perdait. Ni état ni écart minimal ici :
            # la demande arrive souvent PENDANT la phrase d'accusé de réception
            # de Didier ; c'est le côté parole (emplacement unique, TTL 8 s,
            # 3 s de silence, jamais en pleine parole) qui choisit le moment.
            return True
        if not result_parler:
            return False
        if self.muet_en_marche(moving, passing_poi, personne):
            # Décision de David du 31/10 (dadou_robot_ros docs/etude-
            # interaction.md §10.2 « En marche ») : en roulant, Didier ne
            # parle de lui-même QUE pour une remarque sur l'objet qu'il
            # croise, une seule par objet. Lève la règle « micro à l'arrêt »
            # du 23/10 (revue I2/M3 : un « stop » crié pendant la réplique
            # était perdu) — l'écoute garde l'entend désormais (c392f12).
            # Personne en vue : muet en marche, il parlerait à une rue vide.
            return False
        # « thinking » : le micro vient d'attraper un bruit, le plus souvent (39 fois en 7 min le 31/12). Si c'était
        # David, la bouche jette l'initiative et lui répond. Un GESTE, lui, attend l'écoute : le sélecteur le
        # refuserait, et ce refus coûte REFUS_PAUSE_S.
        if chat_state not in (("listening",) if geste else ("listening", "thinking")):
            return False
        if last_transcript_s is not None and now_s - last_transcript_s < self._min_silence_s:
            return False
        if last_spontaneous_s is not None and now_s - last_spontaneous_s < self._min_gap_s:
            return False
        if moving and passing_poi is not None:
            self.remarquer(passing_poi)
        return True

    def silence_installe(self, now_s: float, last_transcript_s: Optional[float], personne: bool) -> bool:
        """Une direction gardée pour la prochaine réplique (« rien ») n'attend plus : quelqu'un est là et
        personne ne parle depuis SILENCE_INSTALLE_S (T297 : le 31/12, elles se perdaient toutes)."""
        return personne and (last_transcript_s is None or now_s - last_transcript_s >= SILENCE_INSTALLE_S)


# ---------------------------------------------------------------- mémoire des directions (S4-d)
# Étude S4 §8, « S4-d en trois règles » : (2) la règle 3c s'appuie sur un FAIT donné au régisseur,
# la liste des objets déjà commentés ; (3) FERMETURE : chaque direction porte un numéro et se ferme,
# jouée par une réplique, ou périmée après deux ; le régisseur reçoit les directions fermées et n'a
# pas le droit de les redonner (la « pancarte violette » du 06/12, redonnée tour après tour).
# Rien n'est filtré ici : ce sont des faits pour son contexte, le banc mesure ce qu'il en fait.
DIRECTION_REPLIQUES_MAX = 2   # une direction non servie est périmée après deux répliques de Didier
RELANCES_MAX = 2              # 3c : deux relances au plus -> au-delà de 1 + 2 directions, « assez commenté »
FERMEES_MAX = 6               # directions fermées données au régisseur (les plus récentes)
MOTS_USES_MAX = 12
MOTS_NEUTRES = {"didier", "david"}
FERMEE_MAX_CHARS = 120        # chacune tronquée : le contexte du régisseur reste court
JOUEE, PERIMEE, REMPLACEE = "jouée", "périmée", "remplacée"


def _meme_texte(texte: str) -> str:
    return " ".join(texte.casefold().split()).strip(" .!?…")


class MemoireDirections:
    """Les directions du régisseur, numérotées, et les objets qu'elles ont nommés. Au plus une
    direction OUVERTE (celle du tableau de situation) ; toute nouvelle direction ferme la
    précédente (« remplacée »). Une direction au MÊME texte (casse, espaces et ponctuation finale
    près) que l'ouverte ou qu'une déjà donnée n'est pas neuve : elle ne prend pas de numéro, ne se
    rouvre pas (banc S4-d du 09/12 : Haiku recopiait mot pour mot la direction en cours de sa
    mémoire). Seule l'identité compte : aucune lecture du sens. Non thread-safe : le verrou est
    celui du node."""

    def __init__(self):
        self._numero = 0
        self._ouverte: Optional[dict] = None
        self._fermees: list = []        # [(numéro, texte, comment)], la plus ancienne d'abord
        self._commentes: dict = {}      # objet -> nombre de directions qui l'ont nommé
        self._donnees: set = set()      # textes (_meme_texte) de toutes les directions numérotées

    @property
    def ouverte(self) -> Optional[int]:
        return self._ouverte["n"] if self._ouverte else None

    def ouvrir(self, texte: str, objet: Optional[str]) -> tuple:
        """Nouvelle direction -> (son numéro, numéro de celle qu'elle remplace ou None) ;
        (None, None) si elle n'est pas neuve (même texte qu'une direction déjà donnée) : rien ne
        change, l'appelant la traite comme `null`. `objet` : un nom DU TABLEAU (validé par
        l'appelant), compté comme commenté."""
        if _meme_texte(texte) in self._donnees:
            return None, None
        self._donnees.add(_meme_texte(texte))
        remplacee = self._fermer(REMPLACEE)
        self._numero += 1
        self._ouverte = {"n": self._numero, "texte": texte.strip(), "servie": False, "repliques": 0}
        if objet:
            self._commentes[objet] = self._commentes.get(objet, 0) + 1
        return self._numero, remplacee

    def servie(self, numero: int) -> None:
        """La direction est partie en tour spontané : la prochaine réplique de Didier la joue."""
        if self._ouverte is not None and self._ouverte["n"] == numero:
            self._ouverte["servie"] = True

    def a_dire(self) -> Optional[tuple]:
        """(numéro, texte) de la direction ouverte que Didier n'a pas encore jouée, ou None."""
        o = self._ouverte
        return (o["n"], o["texte"]) if o is not None and not o["servie"] else None

    def replique_didier(self) -> Optional[tuple]:
        """Didier vient de dire une réplique -> (numéro, comment) de la direction qu'elle ferme,
        ou None."""
        o = self._ouverte
        if o is None:
            return None
        o["repliques"] += 1
        comment = JOUEE if o["servie"] else (PERIMEE if o["repliques"] >= DIRECTION_REPLIQUES_MAX else None)
        if comment is None:
            return None
        self._fermer(comment)
        return o["n"], comment

    def _fermer(self, comment: str) -> Optional[int]:
        o, self._ouverte = self._ouverte, None
        if o is None:
            return None
        self._fermees = (self._fermees + [(o["n"], o["texte"], comment)])[-FERMEES_MAX:]
        return o["n"]

    def _mots_uses(self) -> list:
        """Les mots de 5 lettres et plus de deux idées au moins parmi les dernières (T298 : contrôleur, ticket,
        excuses, dix fois de suite). Calculés, jamais une liste écrite. Son nom et le début de phrase n'y sont pas."""
        textes = [t for _, t, _ in self._fermees] + ([self._ouverte["texte"]] if self._ouverte else [])
        vus = Counter(m for t in textes for m in {m.rstrip("s") for m in re.findall(r"\b[^\W\d_]{5,30}\b", t.lower())})
        return [m for m, n in vus.most_common(MOTS_USES_MAX) if n >= 2 and m not in MOTS_NEUTRES]

    def assez_commente(self, objet: str) -> bool:
        return self._commentes.get(objet, 0) > RELANCES_MAX

    def oublier_objets(self) -> None:
        """Nouvelle traversée (route restart) : chaque objet redevient neuf."""
        self._commentes.clear()

    def reset(self) -> None:
        """Changement de personnage : sa mémoire part avec le transcript (les numéros continuent)."""
        self._ouverte = None
        self._fermees = []
        self._commentes.clear()
        self._donnees.clear()

    def texte(self) -> str:
        """Section « Ta mémoire » du message du régisseur ; "" si vide. Texte EXACT gravé."""
        lignes = []
        if self._commentes:
            lignes.append("Objets déjà commentés : " + "; ".join(
                f"{nom} ({n} fois{', assez commenté' if n > RELANCES_MAX else ''})"
                for nom, n in self._commentes.items()) + ".")
        if self._ouverte is not None:
            lignes.append(f"Direction en cours, n°{self._ouverte['n']} : « {self._ouverte['texte']} » "
                          "(rends null si elle tient toujours).")
        if self._fermees:
            lignes.append("Directions fermées, ne les redonne pas : " + " ; ".join(
                f"n°{n} « {t[:FERMEE_MAX_CHARS]} » ({c})" for n, t, c in self._fermees) + ".")
            uses = self._mots_uses()
            if uses:
                lignes.append("Univers usé, change complètement de monde, sans aucun de ces mots ni leurs cousins : "
                              + ", ".join(uses) + ".")
        return "\n".join(lignes)


# ---------------------------------------------------------------- le geste proposé (lot L3)
REPONSE_MAX_S = 5.0         # le sélecteur répond dans la seconde ; au-delà, il est mort ou n'a rien reçu
ARRET_MAX_S = 5.0           # « annonce » (L4b) : il s'arrête d'abord, 3 s au plus, puis pivote
SUITE_MAX_S = 12.0          # depuis « en cours » : un geste dure 10 s au plus
TRAJET_MAX_S = 480.0        # depuis « en cours » : le plafond d'un trajet au sélecteur (durees_s.deplacement_plafond)
REFUS_PAUSE_S = 20.0        # refusé : Didier parle au lieu d'insister
JOUES_MAX = 4
JOUES_MEMOIRE_S = 300.0


@dataclass(frozen=True)
class GestePropose:
    """Un « jouer » ou un « aller_voir » parti au sélecteur ; sa direction n'est ouverte et dite que si le corps l'a joué,
    ou s'il est arrivé."""
    n: int
    direction: Optional[str]
    objet: object               # theatre_contrats.objets.Objet ou None
    raison: str
    croise: Optional[str] = None    # objet croisé au départ : le seul dont il puisse parler s'il roule encore à la fin
    trajet: bool = False


class AttenteJeu:
    """Un seul geste à la fois, de la proposition à la réponse de `corps/etat.jeu` (spec I3 R2 quater) : le geste
    d'abord, la parole ensuite. Un trajet (L4c) y prend la même place, sa réponse est dans `corps/etat.geste`. Tient aussi ce que le corps a joué récemment. Non thread-safe : le verrou est celui
    du node."""

    def __init__(self, n: int):
        """`n` : l'heure (s) au démarrage. corps/etat est latché et porte peut-être la réponse d'une vie précédente."""
        self.prochain = n
        self.dernier_depart: Optional[float] = None
        self._geste: Optional[GestePropose] = None
        self._limite = 0.0
        self._annonce = False
        self._en_cours: Optional[str] = None        # sa description, dès que le corps l'a dit en cours
        self._parti = False                         # trajet : le corps l'a dit en cours
        self._refus: Optional[float] = None
        self._joues: list = []                      # [(heure, description)]

    def en_attente(self, now_s: float) -> bool:
        if self._geste is not None and now_s >= self._limite:
            if self._geste.trajet and not self._parti:
                self._refus = self._limite          # refusé par le sélecteur : il ne le dit qu'à son journal
            self.fermer(now_s)
        return self._geste is not None

    def offrable(self, now_s: float) -> bool:
        return not self.en_attente(now_s) and (self._refus is None or now_s - self._refus >= REFUS_PAUSE_S)

    def proposer(self, direction: Optional[str], objet, raison: str, now_s: float,
                 croise: Optional[str] = None, trajet: bool = False) -> None:
        """Le geste, ou le trajet, numéro `prochain` part."""
        self._geste = GestePropose(self.prochain, direction, objet, raison, croise, trajet)
        self._parti = False
        self.dernier_depart = now_s
        self._limite, self._annonce = now_s + REPONSE_MAX_S, False
        self.prochain += 1

    def fermer(self, now_s: float) -> None:
        """Plus rien à servir. Vu en cours, il a été joué, au moins en partie : il entre en mémoire."""
        if self._en_cours is not None:
            self._joues = (self._joues + [(now_s, self._en_cours)])[-JOUES_MAX:]
        self._geste = self._en_cours = None

    def recevoir(self, jeu: Optional[corps_etat.Jeu], now_s: float) -> Optional[GestePropose]:
        """`corps/etat.jeu`, redit toutes les 2 s -> le geste FINI dont la direction est à servir, une seule fois."""
        if not self.en_attente(now_s) or jeu is None or jeu.genre != corps_etat.JEU_GESTE or jeu.n != self._geste.n:
            return None
        if jeu.etat == corps_etat.JEU_ANNONCE:
            if not self._annonce:                   # redit, il ne repousse pas la limite
                self._annonce, self._limite = True, self._limite + ARRET_MAX_S
            return None
        if jeu.etat == corps_etat.JEU_EN_COURS:
            if self._en_cours is None:              # redit, il ne repousse pas la limite
                self._en_cours, self._limite = jeu.desc, now_s + SUITE_MAX_S
            return None
        geste = self._geste if jeu.etat == corps_etat.JEU_FINI else None
        if geste is not None:                       # « en cours » a pu se perdre (latché, profondeur 1)
            self._en_cours = jeu.desc
        elif jeu.etat == corps_etat.JEU_REFUSE:
            self._refus = now_s
        self.fermer(now_s)
        return geste

    def recevoir_trajet(self, geste: Optional[corps_etat.Geste], now_s: float) -> Optional[GestePropose]:
        """`corps/etat.geste` -> le trajet ARRIVÉ dont la direction est à servir, une seule fois. Parti, puis plus dit par
        le corps (un ordre de David l'a remplacé, le sélecteur a redémarré) : fermé. Arrivé au bord du chemin, l'objet
        encore à `reste_m` : fermé aussi, elle est écrite pour « une fois devant »."""
        if not self.en_attente(now_s) or not self._geste.trajet:
            return None
        demande = geste.demande if geste is not None else None
        if not isinstance(demande, dict) or demande.get(CHAT_MOVE_NUMERO) != self._geste.n:
            if self._parti:
                self.fermer(now_s)
            return None
        if geste.etat == corps_etat.GESTE_EN_COURS:
            if not self._parti:                     # redit, il ne repousse pas la limite
                self._parti, self._limite = True, now_s + TRAJET_MAX_S
            return None
        arrive = self._geste if geste.etat == corps_etat.GESTE_ARRIVE and not geste.reste_m else None
        if geste.etat == corps_etat.GESTE_REFUSE:
            self._refus = now_s
        self.fermer(now_s)
        return arrive

    def joues(self, now_s: float) -> list:
        """Descriptions des derniers gestes joués, le plus ancien d'abord."""
        return [desc for t, desc in self._joues if now_s - t <= JOUES_MEMOIRE_S]
