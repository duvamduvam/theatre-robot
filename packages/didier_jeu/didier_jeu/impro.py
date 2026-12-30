"""STOP IMPRO (lot I1a, 28/12) : l'UNIQUE interrupteur des initiatives de Didier — logique pure.

Contrat : theatre_contrats.impro ; pourquoi : docs/etudes/etude-improvisation.md §4, spec I3 (révision du
28/12). Le sélecteur est le seul écrivain de `jeu/impro_state` : il porte cet objet, et l'appelle.

- ÉTEINTE au démarrage, au premier « off », et d'elle-même sur arrêt d'urgence, corps sûr verrouillé, ou sans
  battement de la page depuis superviseur.impro_silence_max_s (pas d'impro sans un bouton d'arrêt vivant). Elle
  ne se rallume JAMAIS seule : un « on » de David, refusé tant qu'une de ces causes dure.
- ÉTEINDRE coupe ce que Didier a lancé (expression, bug, geste composé, lubie pas encore arrêtée, son approche en plusieurs
  étapes) et ce qu'il proposerait. Un « off » reçu, même déjà éteinte, coupe aussi un geste composé venu d'ailleurs : après
  une relance du sélecteur, c'est peut-être le sien. Un bug lancé par David, jamais.
  Restent : les ordres de David (« joue avec » compris), les gestes de la bouche, le stop et le go relayés, le regard
  vers une personne, la séquence que David a lancée.
- LES ROUES : ni go ni verrou d'ici, et un seul stop, d'origine « didier » : celui du pivot de SA lubie, qui roule ou
  vient d'être demandé (`_pivot_de_lubie` ; jamais un ordre de David), ou celui du trajet proposé par le scénariste
  (didier_jeu.trajet, dès sa demande). Une route en cours continue ; une étape d'approche née de sa curiosité et déjà
  confiée au régisseur va à son terme, sans la suivante. S'il s'est arrêté de lui-même, il RESTE arrêté : sa reprise tombe (`retient`), c'est David qui dit go.
"""
from theatre_contrats import corps_etat
from theatre_contrats import impro as contrat

from didier_jeu import bug, geste, trajet
from didier_jeu.relais import DAVID, DIDIER, STOP, marche
from didier_jeu.scores import RIEN

EXPRESSIONS = ("accueil", "spontanee")
RAISONS = {"e_stop": "arrêt d'urgence", "corps_sur": "corps verrouillé par sécurité",
           "sans_superviseur": "personne ne surveille (page fermée)", "cmd": "David l'a éteinte"}
MARQUEURS = {bug.ACTION: bug.MARQUEUR, geste.ACTION: geste.MARQUEUR}
COUPEE = "impro coupée"
EPS = 1e-6


class Impro:
    def __init__(self, selecteur) -> None:
        self.sel = selecteur
        self.allumee = False
        self.cause = "demarrage"
        self.e_stop = False                  # jamais reçu = faux, comme le mux et le corps sûr (T84)
        self._publier(0.0)
        self._publie_t = None

    # ---------------------------------------------------------------- entrées
    def sur_commande(self, raw, now: float) -> None:
        """jeu/impro, payload brut. Un « off » est toujours accepté ; illisible : rien ne change."""
        voulu = contrat.decoder_commande(raw)
        if voulu is None:
            self.sel._journal("refus", f"interrupteur de l'impro illisible ({raw!r}) : rien ne change",
                              source="console")
            return
        interdit = self._interdit(now) if voulu == contrat.ON else None
        if interdit is not None:
            self.sel._journal("refus", f"David allume l'impro, mais non : {RAISONS[interdit]}", source="console",
                              code=interdit)
        if voulu == contrat.OFF or interdit is not None:
            self._eteindre(interdit or "cmd", now)
            if voulu == contrat.OFF and self.sel.bugs.geste_en_scene(now):   # déjà éteinte comprise ; le sien est déjà coupé
                self.sel._couper_bug_a_la_main(COUPEE, now)
            return
        self.allumee, self.cause = True, "cmd"
        self._publier(now)
        self.sel._journal("interrupteur", "David allume l'impro : il peut prendre des initiatives")

    def sur_e_stop(self, arret: bool, now: float) -> None:
        self.e_stop = arret
        self.veiller(now)

    def veiller(self, now: float) -> None:
        """À chaque tick, et dès qu'un arrêt d'urgence ou un état du corps sûr arrive."""
        interdit = self._interdit(now) if self.allumee else None
        if interdit is not None:
            self._eteindre(interdit, now)

    # ---------------------------------------------------------------- ce qui est permis
    def permet(self, candidat) -> bool:
        """Éteinte : suivre quelqu'un du regard est le fond, pas une initiative ; « joue avec » est un ordre."""
        avec = self.sel.joue_avec
        return self.allumee or candidat.action in (RIEN, "regarder") or (
            avec is not None and avec["cible"] == candidat.cible)

    def _interdit(self, now: float):
        """La cause qui interdit l'impro maintenant, ou None."""
        corps = self.sel.corps_sur
        verrouille = corps is not None and corps.verrouille
        if self.e_stop or (verrouille and corps.cause == "e_stop"):
            return "e_stop"
        if verrouille:
            return "corps_sur"
        silence = float("inf") if self.sel.presence_t is None else now - self.sel.presence_t
        return "sans_superviseur" if silence > self.sel.r.get("superviseur.impro_silence_max_s") - EPS else None

    def retient(self, reprise: dict, now: float) -> bool:
        """Éteinte, l'arrêt qu'il a décidé de lui-même (`sienne` : ni la suite d'une demande de David, ni pour
        un bug que David a lancé) n'a plus de reprise. Un ordre de David que cet arrêt avait
        suspendu garde la sienne : il lui est dû. Pendant un ordre de David, « dis go » serait faux (T222)."""
        if self.allumee or not reprise["sienne"] or reprise["ordre"] is not None:
            return False
        self.sel._desarmer_reprise(COUPEE)
        if self.sel.en_cours is None or self.sel.en_cours.origine != DAVID:
            self.sel.pourquoi_courant = f"{COUPEE} — dis go"
            self.sel._publier_intention(now)
        return True

    # ---------------------------------------------------------------- effets
    def rafraichir(self, now: float) -> None:
        """Le battement de `jeu/impro_state`, appelé avant chaque vidage comme Selecteur.rafraichir_corps."""
        if self._publie_t is None:
            self._publie_t = now             # l'état du démarrage vient de partir
        elif now - self._publie_t >= contrat.PERIODE_MAX_S - EPS:
            self._publier(now)

    def _publier(self, now: float) -> None:
        self._publie_t = now
        self.sel.sorties.append(("impro_state", contrat.encoder_etat(
            contrat.ON if self.allumee else contrat.OFF, self.cause, int(now * 1000))))

    def _eteindre(self, cause: str, now: float) -> None:
        etait, self.allumee, self.cause = self.allumee, False, cause
        if etait:
            self._couper(now)
        self._publier(now)
        if etait:
            self.sel._journal("interrupteur", f"{COUPEE} ({RAISONS[cause]}) : plus aucune initiative", cause=cause)
            self.sel._publier_intention(now)

    def _couper(self, now: float) -> None:
        sel, e = self.sel, self.sel.en_cours
        if self._pivot_de_lubie():        # d'abord : un arrêt ne passe derrière rien
            sel.sorties.append(("chat_move", marche(STOP, DIDIER)))
            sel._journal("relais_stop", f"{COUPEE} : le pivot de sa lubie s'arrête", source="impro", origine=DIDIER)
        sien = e is not None and e.origine == DIDIER
        sequence = sel._sa_sequence       # même si un ordre de David a pris la place de son engagement
        if e is not None and e.candidat.action in EXPRESSIONS:
            sequence = e.candidat.detail["sequence"] if sien else None
        if sien and trajet.PROPOSE in e.candidat.detail:
            sel._arreter_son_trajet(now, COUPEE)
            sel.pourquoi_courant = f"{COUPEE} — dis go"
        elif sien and e.candidat.deplacement:
            e.etapes.clear()
        elif sien and e.candidat.action != "regarder":
            raison = COUPEE
            if e.candidat.action in MARQUEURS:
                raison = f"{MARQUEURS[e.candidat.action]} {'coupé' if e.lance else 'annulé'} : {COUPEE}"
                if e.remplacee is None or e.lance:      # sinon son mouvement d'ennui joue encore pendant qu'il s'arrête
                    sequence = None       # _annuler coupe lui-même un bug ou un geste lancé
            sel._annuler(now, raison)
        if sequence is not None:
            if sel.animation_state in ("", sequence):
                sel.sorties.append(("animation", False))
                sel.bugs.coupe()          # relancée de la page sous le même nom : ce `false` la coupe aussi
            else:                         # une autre est en scène : la sienne tombera si elle paraît
                sel.bugs.annule_en_vol(sequence, now)

    def _pivot_de_lubie(self) -> bool:
        """Le pivot de sa lubie (toujours son initiative) roule, ou vient d'être demandé (le régisseur l'exécuterait
        après l'extinction). Il peut rouler encore, l'engagement fini. Un stop, un go ou une Route OFF de David
        effacent la reprise de la lubie, un déplacement engagé depuis roule à sa place : ce qui roule n'est alors
        plus elle."""
        sel, e, rep = self.sel, self.sel.en_cours, self.sel.reprise
        if rep is None or rep["genre"] != corps_etat.DIDIER_LUBIE or (e is not None and e.candidat.deplacement):
            return False
        roule = sel.manoeuvre.engagement if sel.route_state == "goto" else (
            e if e is not None and e.stop_envoye and not e.accuse else None)
        return roule is not None and roule.candidat.action == "lubie"
