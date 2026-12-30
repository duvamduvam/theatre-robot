"""Le chemin d'ARRÊT VOCAL, réduit à l'essentiel — logique pure.

Ordres et propositions (lot S1, 25/11, docs/spec-S1-ordres-propositions.md) : chaque demande
de marche porte son ORIGINE (theatre_contrats.chat_move.lire_chat_move). Le verrou n'a plus
qu'une source, David : posé par un « stop » d'origine « david » (mot d'arrêt, console), levé
par un « go » d'origine « david » — à deux genres (R3 : la console n'est levée que par la
console, la voix aussi par la bouche). Un « stop » d'origine « didier » arrête toujours (un arrêt
n'est jamais refusé) mais ne verrouille jamais ; un « go » d'origine « didier » est ignoré
(seul le sélecteur relance ce que Didier a arrêté). Supprimé : la classe Verrou à deux sources
(console / bouche) de la revue A1 du 02/11.

RelaisSeul : le mode DÉGRADÉ de jeu_node (revue A1, bloquant 2). De la bouche,
le régisseur n'écoute que le « stop » de David (L5-3, T190) : si le sélecteur ne peut
pas se construire (répertoire ou réglages illisibles), il démarre QUAND MÊME
et relaie stop/go (bouche et console), sans aucune initiative. Le chemin
d'arrêt vocal ne dépend JAMAIS d'un JSON de séquence ni d'un réglage. Mêmes
règles d'origine ; un « stop » de Didier y est relayé SANS verrou NI reprise
(sens sûr : il reste arrêté jusqu'à un « go » de David). Un « stop » y coupe aussi la séquence en
cours (`animation` false) : un bug joué tourne sur ses roues, et le sélecteur n'est plus là pour
le couper ; une Route OFF de David aussi. Après un STOP de David et jusqu'à son go, ou curseur de
vitesse à 0, un bug VU en scène est coupé (T194) ; de même tant que le dernier `rehearsal/state` dit un arrêt
de David (`arret_david`, T207), et tant que la route conduit (T243 : ici personne ne demande la halte, le
bug jouerait sans ses roues, en avançant) : les faits viennent de `rehearsal/state` (latché), les
noms des bugs du dossier bugs-joues/ (posés par le node, aucun JSON lu), plus `geste-libre`, le geste composé
(L2b), toujours surveillé, qu'un « off » de STOP IMPRO coupe aussi (T256 ; jamais un bug : David l'a lancé). Une demande de GESTE
de la bouche y est refusée ET le chat le sait (réponse « dropped », code
« degrade » : Didier ne doit jamais affirmer un geste qui n'a pas eu lieu).
"""
from theatre_contrats import geste_libre, impro
from theatre_contrats.chat_move import (Dates, CHAT_MOVE_DIT_A, CHAT_MOVE_GO, CHAT_MOVE_ORIGINE_DAVID, CHAT_MOVE_ORIGINE_DIDIER,
                                        CHAT_MOVE_PAUSE, CHAT_MOVE_PAUSE_COTE, CHAT_MOVE_PAUSE_OBJET,
                                        CHAT_MOVE_REPLY_ACCEPTED, CHAT_MOVE_REPLY_DEJA_LA, CHAT_MOVE_REPLY_DROPPED,
                                        CHAT_MOVE_REPLY_GESTE,
                                        CHAT_MOVE_REPLY_JEU_REASONS, CHAT_MOVE_REPLY_NO_REPLY,
                                        CHAT_MOVE_REPLY_PAR_ETAPES, CHAT_MOVE_REPLY_VERROUS, CHAT_MOVE_STOP, lire_chat_move)

STOP, GO = CHAT_MOVE_STOP, CHAT_MOVE_GO
# « Regarde ça » de la bouche (lot « texte raccord », 18/11) : arrêt bref puis reprise par le
# sélecteur ; en mode dégradé, un simple stop (sens sûr : aucune reprise automatique).
PAUSE = CHAT_MOVE_PAUSE
# Champ optionnel de la pause (28/11) : l'objet à regarder, résolu par le sélecteur ; ignoré ici.
PAUSE_OBJET = CHAT_MOVE_PAUSE_OBJET
# Côté du regard (lot S4-b) : le sélecteur est le seul auteur du regard demandé ; ignoré ici.
PAUSE_COTE = CHAT_MOVE_PAUSE_COTE
DAVID, DIDIER = CHAT_MOVE_ORIGINE_DAVID, CHAT_MOVE_ORIGINE_DIDIER
# Genres du verrou de David (règle R3, 25/11) : la CONSOLE (STOP console, Route OFF), levée
# par un GO console seulement ; la VOIX (mot d'arrêt), levée aussi par un go de David en tour
# humain (la bouche).
VERROU_CONSOLE, VERROU_VOIX = "console", "voix"
# Troisième genre (seconde relecture, 26/11) : la Route OFF de David, levée quand la route revient
# à « on » (route_state) — jamais par un go vocal. Sans lui, OFF puis ON laissait un verrou
# « console » fantôme : Didier roulait mais refusait tout.
VERROU_ROUTE = "route"


def marche(cmd: str, origine: str, dit_a=None) -> dict:
    """Payload de jeu/chat_move pour un ordre de marche (contrat lot S1). `dit_a` (T207,
    chat_move.CHAT_MOVE_DIT_A), None = inconnue."""
    return {"cmd": cmd, "origine": origine} | ({} if dit_a is None else {CHAT_MOVE_DIT_A: dit_a})


def dater(payload: dict, dit_a) -> dict:
    """Un message de jeu/chat_move tel qu'il part : ce qui BOUGE au nom de David (go, geste, étape d'une approche,
    « reviens ») porte l'heure de l'ordre dont il vient (T207), None = inconnue. Une copie : le sélecteur apparie
    les réponses à la demande sans heure, que le régisseur retire. Un stop, jamais refusé, n'est pas daté ici."""
    if dit_a is None or payload.get("cmd") == STOP or payload.get("origine", DAVID) != DAVID:
        return payload
    return {**payload, CHAT_MOVE_DIT_A: dit_a}


def lire(valeur):
    """(demande, origine) d'un message de la bouche (chat_move.lire_chat_move), origine
    inconnue tranchée ICI, une fois pour le sélecteur et le relais : un « stop » est lu
    « david » (il verrouille : un arrêt n'est jamais refusé), toute autre demande garde None
    (refusée par l'appelant)."""
    demande, origine = lire_chat_move(valeur)
    if origine is None and demande == STOP:
        origine = DAVID
    return demande, origine


def reponse_bouche(demande, effet: str, code, distance_m=None, cote=None, verrou=None, geste=None,
                   par_etapes=False, pivot=None) -> dict:
    """Payload de rehearsal/chat_move_reply émis par le JEU (topics.
    REHEARSAL_CHAT_MOVE_REPLY) : la demande de la bouche telle quelle (le chat
    apparie par égalité), « dropped » + code connu, « no_reply », ou — lot S2a (27/11) :
    le sélecteur répond à TOUTE demande de David — « accepted » (sans code).
    `distance_m`, `cote` (codes « pas_ici » / « hors_atteinte », lu dans le tableau des
    objets) : ajoutés au payload s'ils sont connus ; `verrou` (code « arrete ») : le genre
    du verrou de David (VERROU_*), pour que Didier dise QUI le relance. `geste` (lot S4-b, T95 :
    pause acceptée devenue un pivot) : le geste parti à sa place, que la bouche suivra.
    `par_etapes` (S4-d suite) : « aller voir » accepté vers un objet au-delà de la portée, que le
    sélecteur approche par étapes (chat_move.CHAT_MOVE_REPLY_PAR_ETAPES). `pivot` (S4-f, C2) : réponse
    « deja_la » (objet déjà à portée, arrivée à 0 m), True s'il se tourne seulement vers lui."""
    if effet == CHAT_MOVE_REPLY_DROPPED and code not in CHAT_MOVE_REPLY_JEU_REASONS:
        raise ValueError(f"code de refus inconnu : {code!r}")
    if effet not in (CHAT_MOVE_REPLY_ACCEPTED, CHAT_MOVE_REPLY_DROPPED, CHAT_MOVE_REPLY_NO_REPLY, CHAT_MOVE_REPLY_DEJA_LA) \
            or (effet != CHAT_MOVE_REPLY_DROPPED and code is not None):
        raise ValueError(f"réponse hors contrat : {effet!r} / {code!r}")
    if verrou is not None and (code != "arrete" or verrou not in CHAT_MOVE_REPLY_VERROUS):
        raise ValueError(f"genre de verrou hors contrat : {verrou!r} (code {code!r})")
    out = {"demande": demande, "effect": effet, "reason": code, "source": "jeu"}
    if distance_m is not None:
        out["distance_m"] = distance_m
    if cote is not None:
        out["cote"] = cote
    if verrou is not None:
        out["verrou"] = verrou
    if geste is not None:
        if effet != CHAT_MOVE_REPLY_ACCEPTED or not isinstance(geste, dict):
            raise ValueError(f"geste hors contrat : {geste!r} (effet {effet!r})")
        out[CHAT_MOVE_REPLY_GESTE] = geste
    if par_etapes:
        if effet != CHAT_MOVE_REPLY_ACCEPTED:
            raise ValueError(f"par_etapes hors contrat (effet {effet!r})")
        out[CHAT_MOVE_REPLY_PAR_ETAPES] = True
    if (pivot is not None) != (effet == CHAT_MOVE_REPLY_DEJA_LA):
        raise ValueError(f"pivot hors contrat : {pivot!r} (effet {effet!r})")
    if pivot is not None:
        out["pivot"] = pivot is True
    return out


def suites_du_stop(origine, source, sequence_en_scene: bool) -> list:
    """Derrière le « stop » DIT par David : la séquence en scène que rien d'autre ne coupe (danse,
    spectacle), roues comprises, et un son qui déborde d'une séquence déjà finie (T175). La console n'en a pas besoin : ses
    boutons STOP envoient leurs propres coupures, et le manche qui se désarme ne doit pas couper la musique."""
    if origine != DAVID or source != "bouche":
        return []
    return ([("animation", False)] if sequence_en_scene else []) + [("audio", STOP)]


class RelaisSeul:
    """Même interface d'entrées que Selecteur ; ne fait QUE relayer stop/go."""

    def __init__(self, raison: str):
        self.raison = raison
        self.verrou = None          # None | VERROU_CONSOLE | VERROU_VOIX (mêmes règles que le sélecteur)
        self.bugs_connus = frozenset()   # noms des fichiers de bugs-joues/, posés par le node
        self._curseur_a_zero = False
        self._cause_lue = False     # première route_state_cause lue ?
        self._stop_lu = Dates()     # dernier « stop » de David lu ailleurs qu'à la console (mêmes règles que le sélecteur)
        self._etat_vu = False       # premier rehearsal/state lu
        self._arret_david = False   # arrêt de David d'après le dernier rehearsal/state (T207)
        self._en_scene = ""         # animation_state
        self._route = None          # route_state ; None = jamais reçu, aucun pilote de route ne conduit
        # Impro éteinte, et dite : `jeu/impro_state` est latché, un « on » d'avant la panne y resterait lu.
        self.sorties = [("impro_state", impro.encoder_etat(impro.OFF, "demarrage", 0))]
        self._journal("degrade", f"le sélecteur n'a pas pu démarrer ({raison}) : il ne fait que "
                      "relayer stop et go, sans aucune initiative")

    def _journal(self, type_, pourquoi, **payload):
        payload["pourquoi"] = pourquoi
        self.sorties.append(("journal", type_, payload))

    def _relayer(self, valeur, source, dates=Dates()):
        demande, origine = lire(valeur)
        if demande == PAUSE:
            demande = STOP     # mode dégradé : la pause est un stop, sans reprise
        if demande == STOP:
            if origine == DAVID:
                self._stop_lu = dates if source != "console" and dates.arrive is not None else self._stop_lu
                self.verrou = VERROU_CONSOLE if source == "console" else (self.verrou or VERROU_VOIX)
            self.sorties.append(("chat_move", marche(STOP, origine, dates.emis if origine == DAVID else None)))
            self.sorties.append(("animation", False))
            self.sorties += suites_du_stop(origine, source, False)
            self._journal("relais_stop", f"stop ({origine}) de {source} relayé (mode dégradé, aucune reprise)",
                          source=source, origine=origine)
        elif demande == GO:
            if origine != DAVID:
                self._journal("refus", f"« go » d'origine {origine!r} ignoré : seul un go de David le relance "
                              "(mode dégradé)", source=source, origine=origine)
                return
            if source != "console" and self.verrou == VERROU_CONSOLE:
                self._journal("refus", "« go » dit à Didier, mais David a arrêté à la console : seul un GO "
                              "console le relance (mode dégradé)", source=source, origine=origine)
                return
            if dates.avant(self._stop_lu):
                self._journal("refus", "« go » de David dit avant l'arrêt, lu après : ignoré (mode dégradé)", source=source)
                return
            self.verrou = None
            self.sorties.append(("chat_move", marche(GO, DAVID, dates.dit)))
            self._journal("relais_go", f"go de David ({source}) relayé (mode dégradé)", source=source,
                          origine=origine)
        else:
            if source == "bouche" and isinstance(demande, dict):
                self.sorties.append(("chat_move_reply", reponse_bouche(demande, "dropped", "degrade")))
            self._journal("refus", f"mode dégradé : demande de {source} ignorée ({valeur!r})", source=source)

    def sur_chat_move_bouche(self, valeur, now, dates=Dates()):
        self._relayer(valeur, "bouche", dates)

    def sur_console(self, payload, now, dates=Dates()):
        # La console est David : ses ordres n'ont pas d'autre origine possible.
        cmd = payload.get("cmd") if isinstance(payload, dict) else None
        if cmd is not None:
            self._relayer(marche(cmd, DAVID), "console", dates)

    def sur_route_cause(self, cause, now, dates=Dates()):
        if cause == "cmd":      # David a coupé la route ; son état dit la suite (lue après un « on », elle date)
            self._route_coupee()
        relue, self._cause_lue = not self._cause_lue, True
        if cause == "muet" and not relue:       # mêmes règles que le sélecteur (T274)
            self._relayer(marche(STOP, DAVID), "pilote", dates)

    def sur_route_off(self, now):
        """L'ordre `route` « off » lui-même (T195) : pilote de route mort, sa cause ne viendra pas."""
        self._route = "off"         # mort sur « on », le pilote ne le dira pas
        self._route_coupee()

    def _route_coupee(self):
        self.sorties.append(("animation", False))
        self._journal("annulation", "David a coupé la route → séquence en cours coupée (mode dégradé)")

    def sur_route_on(self, now):
        """L'ordre « on » (T261) : lu après un « off » en retard sur l'état, celui-ci ne dit plus rien."""
        self._route = "on"
        self._couper_bug_interdit()

    def sur_seance(self, etat, now):
        """rehearsal/state (latché) ; illisible : le dernier état lu reste. Le PREMIER sous un arrêt posé vaut
        un STOP de David, d'auteur inconnu ; `arret_david` vaut tant que le dernier état le dit (mêmes règles
        que bug.Bugs.etat_regisseur)."""
        if not isinstance(etat, dict):
            return
        self._curseur_a_zero = etat.get("curseur_a_zero") is True
        self._arret_david = etat.get("arret_david") is True
        if not self._etat_vu and etat.get("arret_vocal") is True:
            self.verrou = self.verrou or VERROU_VOIX
        self._etat_vu = True
        self._couper_bug_interdit()

    def sur_route_state(self, etat, now):
        self._route = etat
        self._couper_bug_interdit()

    def sur_animation_state(self, nom, now):
        self._en_scene = nom if isinstance(nom, str) else ""
        self._couper_bug_interdit()

    def sur_impro(self, raw, now):
        """STOP IMPRO (T256) : un geste composé en scène est coupé ; il n'y a rien d'autre à éteindre ici."""
        if impro.decoder_commande(raw) == impro.OFF and self._en_scene == geste_libre.NOM:
            self.sorties.append(("animation", False))
            self._journal("annulation", "impro coupée → geste inventé coupé (mode dégradé)")

    def _couper_bug_interdit(self):
        arrete = self.verrou_david or self._arret_david
        en_route = self._route in ("on", "goto")     # « on » aussi quand Didier s'est arrêté : elle tient les roues
        if (self._en_scene in self.bugs_connus or self._en_scene == geste_libre.NOM) and (arrete or self._curseur_a_zero or en_route):
            raison = ("David l'a arrêté" if arrete else "le curseur de vitesse est à 0" if self._curseur_a_zero
                      else "la route tient ses roues")
            self.sorties.append(("animation", False))
            self._journal("annulation", f"bug joué « {self._en_scene} » coupé : {raison} (mode dégradé)")

    @property
    def verrou_david(self) -> bool:
        return self.verrou is not None

    def __getattr__(self, nom):
        # Toute autre entrée (person_box, poi_event…) est ignorée.
        if nom.startswith("sur_"):
            return lambda *a, **k: None
        raise AttributeError(nom)

    def tick(self, now):
        return None

    def intention(self, now):
        return {"action": "degrade", "cible": None, "verrou": self.verrou_david, "t_ms": int(now * 1000),
                "pourquoi": f"mode dégradé : relais stop/go seul ({self.raison})"}

    def vider_sorties(self):
        out, self.sorties = self.sorties, []
        return out
