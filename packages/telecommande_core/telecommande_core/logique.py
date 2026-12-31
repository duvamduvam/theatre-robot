"""Règles PURES de la télécommande (geste G4, spec L4 décisions 6 à 16) : stdlib + contrats purs,
horloge passée en argument (ms, horloge murale), pilotes et publication injectés.

Le nœud (noeud.py) appelle `etat(t_ms)`, `repos()`, `tic(t_ms)` (20 Hz) et un rappel par topic lu ;
il ne décide rien. UNE porte d'entrée : `action(nom, origine, arg, t_ms)` (`origine` : `ecran` ou
`gant`) ; un toucher est traduit en action par la table des zones de l'écran AFFICHÉ, la vue du
dernier rendu, jamais une vue recalculée à l'instant du contact (D45, décision 69 : le doigt vise ce
qu'il voit) ; écran pas `ok`, aucun toucher n'agit. `vue(t_ms)` est TOUT ce que l'écran sait (ecran.py
le dessine, sans règle).

Ce que le robot dit (spec décisions 8 et 27) : la télécommande n'invente rien, elle affiche. Deux
signaux, séparés depuis L4d-1a :
- la LIAISON se lit sur `roues/battement` (5 Hz, publié par le deadman du robot) : `ok` = reçu depuis
  LIAISON_PERIMEE_MS au plus ; `perdue` = déjà reçu, plus depuis ; `absente` = jamais reçu. C'est le
  signal de sécurité des ROUES (décision 63, L4d-1c c-2) : seuls l'armement, `cmd_vel_remote` et la
  8e cause en dépendent ; armer exige en plus BATTEMENTS_POUR_ARMER battements dans la dernière
  seconde (décision 62 : un Wi-Fi trop faible se voit avant de rouler). Tout le reste part sans elle
  et se perd sans dommage si le robot n'écoute pas ; elle se LIT (point de l'en-tête, coche « robot »,
  écran Conduire, bandeau), elle ne bloque rien d'autre : plus de voile (décision 64) ;
- le JEU se lit sur `corps/etat` (périmé à 3 s) : `ok`, `perdu`, `absent`. « Pas de jeu » (absent,
  séance inconnue) : le fil reste disponible, les ordres et GO sont refusés ; jeu perdu : ordres et
  GO refusés (`jeu_perdu`). Armer et Envoyer n'en dépendent pas. Le pied le lit comme la page scène
  (`didier_web/paire_jeu.py`, décision 65) : pas de `corps/etat` frais = « aucun retour du robot » ;
- séance lancée = `rehearsal/state` à `en_cours` (comme le sélecteur de jeu) ;
- verrou de David = la cause de `corps/etat` (STOP console, mot d'arrêt, route off), jeu `ok`.

Refus de GO et des ordres (dans cet ordre) : pas de jeu, jeu perdu, séance pas lancée, STOP actif.
Refus d'armer : liaison perdue ou absente, liaison faible, manche muet, pas au centre. Un refus est dit à l'écran (bandeau) et dans l'enveloppe d'état (`refus`, remis
à None par la première action acceptée).

Le chemin roues (L4b, décisions 17 à 22 bis) : un Twist sur `cmd_vel_remote` à chaque tic (20 Hz),
SEULEMENT manche armé. Armer (onglet Conduire) est refusé sans liaison `ok`, manche muet (aucune
position depuis MANCHE_MUET_MS), liaison faible (décision 62) ou pas au centre (faders : les DEUX au centre — un fader ne revient
pas seul). Huit causes de désarmement : « Lâcher », STOP, onglet quitté, DESARME_CENTRE_MS au
centre, rendu en retard de plus de RENDU_BLOQUE_MS (« écran figé » : un rendu ne compte que si l'écran
ET le toucher sont `ok`, L4d-1c décision 48), manche muet, liaison perdue (L4d-1a, décision
28 : rien ne réarme seul au retour du lien), arrêt du nœud (`repos`) ; chacune publie ZEROS Twist
nuls puis plus rien (le deadman de 400 ms du robot couvre la suite) et, sauf le STOP qui envoie le
sien, `jeu/console` stop : Didier reste à l'arrêt jusqu'à GO (décision 20).
Sans homme-mort (décision 22) : un manche coincé une fois armé n'est arrêté que par STOP ou un
changement d'onglet ; la télécommande qui tombe, par le deadman du robot ; la radio perdue, par le
deadman du robot (400 ms) puis la 8e cause (1 s).
Consigne : zone morte revérifiée, × vitesse manuelle × plafond des réglages, puis bornée au plafond ; la
rotation maximale est DÉRIVÉE du plafond linéaire et de la voie (D46, décision 68) : faders, chaque
fader commande sa roue, un fader au centre la laisse à 0.
Anti-rebond (relecture adverse de L4b) : la zone « Lâcher » tombait sur « Armer », et le pied passe
de STOP à GO au même endroit ; pendant REBOND_MS après un STOP ou un désarmement, armer et GO sont
refusés (dit à l'écran). Décision 71 : un GO touché moins de REBOND_MS après la première image qui
montre un bouton GO là où il n'était pas (pied passé à GO, quelle qu'en soit la cause, ou tuile « lance
la séance ») est refusé aussi : le doigt visait ce qui était là avant. Une position illisible du manche
ne compte pas : il devient muet.
L'horloge `t_ms` est MONOTONE (theatre_gabarit.noeud.maintenant_ms) : tous ces délais sont des durées.

L'accusé du STOP (T56, décisions de David du 05/12) : aucun nouveau chemin, l'accusé se lit sur
`jeu/intention` (son `verrou`, le verrou de David, booléen), et c'est la COULEUR du bouton STOP du
pied qui le dit (`vue["stop_bouton"]`). Un STOP pris alors que le pied montre le bouton STOP ET que le
jeu est `ok` ouvre un cycle, après ses envois : le bouton CLIGNOTE (rouge) tant qu'aucune intention
traitée après le STOP ne dit `verrou` vrai, sans limite de temps ; au-delà de corps_etat.PEREMPTION_S,
le bandeau dit STOP_NON_RECU. Jeu pas `ok` : aucun cycle, le bouton reste rouge (le pied dit déjà
« aucun retour du robot ») ; un cycle en cours n'est ni relancé ni fermé (N1 : il clignote encore,
le bandeau du STOP dit STOP_NON_RECU). Accusé : le bouton passe GRIS jusqu'à une intention à `verrou`
faux (Didier repart : rouge) ; jeu pas `ok`, rouge. L'accusé, un GO envoyé ou un nouveau STOP avec un
jeu `ok` ferment le cycle. Le pied ne change pas : un verrou de David y remplace STOP par GO
(décision 65) et le gris ne se voit alors pas. Limites acceptées : une intention publiée AVANT le STOP
(encore en vol, ou en file) et traitée après compte comme accusé — juste après un GO, elle peut encore
dire `verrou` vrai, d'où un faux gris si le jeu meurt entre le GO et le STOP ; un jeu_node relancé qui
relit une route coupée par David reprend son verrou (Didier est déjà arrêté par David).

Journal (T46, essai E2 de L4d-1c c-2) : chaque contact (pixel, zone visée, écran affiché, résultat) et
les trames du manche (toutes celles d'un tic, quand la position change ou manche armé : rien au repos)
partent dans `journal` (le logger du nœud), pour compter par l'outil et non à l'œil.

L4c : BUG = un texte sur `ticket` (le pont web l'écrit) ; la luminosité part sur `robot_lights`
{"brightness"} (le contrat existant, global au ruban). L'impro reste gelée (STOP IMPRO sans effet).

« Éteindre la télécommande » (L4d-1c c-3, spec L4 décisions 40 et 58) : 4e ligne de Réglages, puis un
écran de confirmation (« Retour », « Éteindre », hors de la bande de la ligne touchée). `eteindre`
n'est acceptée que de l'écran ; elle passe TOUJOURS par le chemin du STOP, manche armé ou non
(décision 73 : éteindre la télécommande, c'est perdre son STOP ; Didier est arrêté avant) — Twist nuls
si armé, `animation` false, `jeu/console` stop —, puis appelle le pilote `hote`, même juste après un
STOP (aucun anti-rebond ici). Une demande que l'hôte n'a pas pu poser est un refus dit au bandeau.

« Boutons du gant » (décision 79) : 5e ligne de Réglages, la liste (`sous` = "boutons") puis l'attente
d'un appui ("appui"), où le tic lit les touches BRUTES du gant : la première enfoncée va à l'action
choisie et n'en exécute aucune (ni son rebond : filtre_gant.py, décision 78). Le bouton de STOP n'est
jamais capturé : il fait STOP, et tout STOP ferme l'attente. STOP change de bouton en DEUX appuis du même,
il n'en est jamais privé. Hors de l'onglet Conduire, donc manche désarmé ; fermée 10 s après l'ouverture.
"""
import json
import math
import time

from theatre_contrats import appareils, corps_etat, objets, seance, stringtime
from theatre_contrats import fils as fils_catalogue
from theatre_contrats.corps_etat import CAUSES_VERROU
from theatre_contrats.domaine import est_sim

from telecommande_core import contrat, ecran
from telecommande_core.filtre_gant import FiltreGant

FLASH_MS = 2500
CIBLES_MAX = 5              # ce qui tient à l'écran avec « Retour »
PAS_REGLAGE = 20            # vitesse et luminosité : 20, 40 … 100 %, puis retour à 20
REGLAGE_DEFAUT = 60
# T8 (L4c) : 100 % = 0,3, le haut de la réglette de l'ancienne télécommande (0,05 à 0,3) ; le ruban du
# robot (visage ET corps, un seul ruban) démarre à 0,05 (robot_config BRIGHTNESS), non republié :
# l'écran affiche « — » tant qu'aucune valeur n'est partie (spec L4 décision 43, T14).
LUMINOSITE_MAX = 0.3
# Chemin roues (spec L4 décision 19) : valeurs de la spec, gravées par test_logique.py.
MANCHE_MUET_MS = 200        # aucune position du manche depuis 200 ms : muet
RENDU_BLOQUE_MS = 1000      # aucun rendu depuis 1 s : écran figé (reglages.RENDU_MS_MAX laisse la marge)
DESARME_CENTRE_MS = 10000   # 10 s au centre, armé : désarmé
ZEROS = 5                   # Twist nuls au désarmement, puis plus rien
ZONE_MORTE = 0.1            # |axe| <= 10 % de la course : au centre (revérifiée ici, appliquée à bord)
REBOND_MS = 1000            # après un STOP ou un désarmement : ni armer ni GO (un second contact)
ECRANS_GARDES = ("eteindre", "boutons", "appui")     # rien ne s'y change pendant REBOND_MS (« Retour », si)
CONFIRMATION_MS = 10000     # la confirmation d'« Éteindre » se referme seule après 10 s sans contact
# La liaison (spec L4 décision 27) : `roues/battement` à 5 Hz (période dans twist_deadman_node), périmé
# à 1,0 s — les chiffres de `superviseur/battement` (theatre_contrats/topics.py).
LIAISON_PERIMEE_MS = 1000
BATTEMENTS_POUR_ARMER = 3   # décision 62 (T22) : sur les cinq attendus dans la dernière seconde
LIBELLES_ORDRES = {"va_la": "Va là", "joue_avec": "Joue avec lui", "ignore": "Ignore",
                   "reviens": "Reviens", "plus_lent": "Plus lent"}
# Les six tuiles de l'écran Ordres, dans l'ordre : (libellé, commande) ; la dernière est le BUG.
TUILES = (("Va là", "va_la"), ("Joue avec lui", "joue_avec"), ("Ignore", "ignore"),
          ("Reviens", "reviens"), ("Plus lent", "plus_lent"), ("Bug", "bug"))
# Décision 79 : ce qu'une touche du gant peut faire (reglages.ACTIONS_GANT_ADMISES), dans l'ordre de l'écran.
LIBELLES_GANT = {"stop": "STOP", "suivant": "Suivant", "c_est_moi": "C'est moi", "regard_libre": "Regard libre",
                 "stop_impro": "STOP impro", "coupe": "Couper la réplique", "haut": "Haut dans le fil",
                 "bas": "Bas dans le fil", "bug": "Noter un bug"}
DOIGTS, RANGS = ("index", "majeur", "annulaire", "auriculaire"), ("1er", "2e", "3e")   # touche = 3 × doigt + rang
MENTION_PAS_DE_JEU = "pas de jeu sur ce robot"
# T56 : le bouton STOP clignote par demi-période de CLIGNOTE_MS tant que son accusé n'est pas arrivé.
CLIGNOTE_MS = 500
STOP_NON_RECU = "STOP non reçu · retente"
TABLE_REFUSEE = "gant : réglage perdu, boutons d'origine"
GANT_MUET = {"absent": "Gant débranché", "erreur": "Le gant ne répond plus"}     # par santé du pilote

LIAISON_PERDUE = ("liaison_perdue", "refusé : liaison perdue")
LIAISON_ABSENTE = ("liaison_absente", "refusé : aucun retour du robot")
LIAISON_FAIBLE = ("liaison_faible", "refusé : liaison trop faible pour armer")
PAS_DE_JEU = ("pas_de_jeu", "refusé : " + MENTION_PAS_DE_JEU)
JEU_PERDU = ("jeu_perdu", "refusé : le jeu ne répond plus")
SEANCE_PAS_LANCEE = ("seance_non_lancee", "refusé : séance pas lancée")
STOP_ACTIF = ("stop_actif", "refusé : STOP, GO d'abord")
MANCHE_MUET = ("manche_muet", "refusé : manche muet")
REBOND = ("rebond", "refusé : arrêté à l'instant, retouche dans 1 s")
GO_TROP_TOT = ("go_trop_tot", "refusé : GO trop tôt, retouche dans 1 s")
ETEINDRE_TROP_TOT = ("eteindre_trop_tot", "refusé : Éteindre trop tôt, retouche dans 1 s")
BOUTONS_TROP_TOT = ("boutons_trop_tot", "refusé : trop tôt, retouche dans 1 s")
EXTINCTION_EN_COURS = ("extinction_en_cours", "refusé : extinction en cours")
PAS_AU_CENTRE = {"boitier": ("manche_pas_au_centre", "refusé : manche pas au centre"),
                 "faders": ("manche_pas_au_centre", "refusé : faders pas au centre")}


def heure_locale(t_ms):
    """« HH:MM » de l'heure MURALE du moment : `t_ms` est monotone, il ne dit pas l'heure."""
    return time.strftime("%H:%M")


def _lisible(lecture):
    """Une position de manche : deux nombres (pas un booléen, pas None). Sinon, elle ne compte pas."""
    return (isinstance(lecture, tuple) and len(lecture) == 2
            and all(type(v) in (int, float) for v in lecture))


def _bouton_gant(n):
    """« bouton 4 · majeur 2e », le rang compté depuis la paume (T53) ; None : « aucun »."""
    return "aucun" if n is None else f"bouton {n} · {DOIGTS[n // 3]} {RANGS[n % 3]}"


def _axe(v):
    """Un axe lu, borné à [-1, 1], nul dans la zone morte ; non fini (NaN, inf) = nul."""
    if not math.isfinite(v):
        return 0.0
    v = max(-1.0, min(1.0, float(v)))
    return 0.0 if abs(v) <= ZONE_MORTE else v


def _borner(v, plafond):
    return max(-plafond, min(plafond, v))


class Telecommande:
    def __init__(self, pilotes, config, publier, heure=heure_locale, journal=lambda texte: None, domaine=None):
        """`config` : telecommande_core.reglages.valider ; `publier(topic, valeur, duree_ms=0)` :
        envoie sur un topic du robot (le nœud y met le codec StringTime) ; `heure(t_ms)` : « HH:MM » ;
        `journal(texte)` : une ligne du journal du nœud (T46) ; `domaine` : ROS_DOMAIN_ID (pastille « SIM »)."""
        self.sim = est_sim(domaine)
        self.journal = journal
        self.pilotes = pilotes
        self.rendu_ms = config["rendu_ms"]
        self.manche = config["manche"]  # modele, lineaire_max, port… (reglages.valider)
        self.publier = publier
        self.heure = heure
        self.onglet, self.sous, self.curseur_sous = "jeu", None, 0
        self.fil, self.i_fil = None, 0
        self.fils = []
        self.vitesse = self.lumiere = REGLAGE_DEFAUT
        self._lumiere_envoyee = False   # T14 : aucun retour du robot, l'écran ne montre que ce qui est parti
        self._battement_ms = None       # t_ms du dernier `roues/battement` ; None = jamais reçu
        self._battements = []           # les BATTEMENTS_POUR_ARMER derniers instants (décision 62)
        self._corps = None              # (EtatCorps, reçu à t_ms) ; None = jamais reçu
        self._verrou = ("", "")         # (cause, « HH:MM » où on l'a vue naître)
        self._stop = None               # T56 : None (rouge), "attente" (clignote) ou "accuse" (gris)
        self._stop_ms = None            # t_ms du STOP qui a ouvert le cycle
        self._seance = None
        self._objets, self._objets_ms = objets.VIDE, None
        self._cible_intention = None
        self._flash, self._flash_ms = "", None
        self._refus = None
        self._prochain = {}
        self._arme = False
        self._lecture, self._lecture_ms = None, None     # la dernière position du manche, lue à t_ms
        self._centre_ms = None                           # armé, au centre depuis t_ms (None : hors centre)
        self._rendu_t = None                             # t_ms du dernier rendu
        self._affichee = None                            # la vue du dernier rendu : ce que le doigt vise
        self._contexte_vu = None                         # ce que montrait cette image (_contexte)
        self._stop_pris_ms = None                        # t_ms du dernier STOP (pas un désarmement)
        self._arret_ms = None                            # t_ms du dernier STOP ou désarmement
        self._go_vus = set()                             # les boutons GO (rectangles) du dernier rendu
        self._go_ms = None                               # t_ms du rendu où un bouton GO est apparu
        self._garde_vu = self._garde_ms = None           # l'écran à garde du dernier rendu, et depuis quand
        self._contact_ms = None                          # dernier contact (ou ouverture de la confirmation)
        self._extinction = False                         # extinction demandée : le nœud va mourir
        self._appui = self._appui_ms = None              # décision 79 : l'action qui attend son bouton, et depuis quand
        self._candidat = None                            # le 1er des deux appuis de STOP
        self._filtre = FiltreGant(REBOND_MS)             # silence, touches suspectes et collées du gant

    # --- ce que dit le robot ------------------------------------------------------------
    def _liaison(self, t_ms):
        """`roues/battement` (décision 27) : ok, perdue, absente."""
        if self._battement_ms is None:
            return "absente"
        return "ok" if t_ms - self._battement_ms <= LIAISON_PERIMEE_MS else "perdue"

    def _jeu(self, t_ms):
        """`corps/etat` (décision 27, seuil inchangé) : ok, perdu (périmé, illisible ou inconnu du robot
        lui-même : jamais « Arrêté · GO le relance »), absent."""
        if self._corps is None:
            return "absent"
        frais = t_ms - self._corps[1] <= corps_etat.PEREMPTION_S * 1000
        return "ok" if frais and corps_etat.exploitable(self._corps[0]) else "perdu"

    def _pas_de_jeu(self, t_ms):
        return self._jeu(t_ms) == "absent" and self._seance is None

    def _lancee(self):
        return self._seance == seance.EN_COURS

    def _verrou_actif(self, t_ms):
        return self._jeu(t_ms) == "ok" and self._corps[0].cause in CAUSES_VERROU

    def battement(self, t_ms):
        """`roues/battement` (std_msgs/Empty, best effort) : le robot vit et on l'entend. L'heure est
        celle du traitement : après un tic gelé, les battements en file n'en font qu'un (profondeur 1),
        le sens sûr pour armer."""
        self._battement_ms = t_ms
        self._battements = (self._battements + [t_ms])[-BATTEMENTS_POUR_ARMER:]

    def corps(self, brut, t_ms):
        """`corps/etat` (latché, republié toutes les 2 s)."""
        etat = corps_etat.decoder(brut)
        self._corps = (etat, t_ms)
        if etat.cause in CAUSES_VERROU and self._verrou[0] != etat.cause:
            self._verrou = (etat.cause, self.heure(t_ms))
        elif etat.cause not in CAUSES_VERROU and corps_etat.exploitable(etat):
            self._verrou = ("", "")

    def seance(self, brut, t_ms):
        """`rehearsal/state` (latché) : {"seance": "attente"|"en_cours"|"terminee"}."""
        try:
            valeur = stringtime.loads(brut).get("seance")
        except (ValueError, TypeError, AttributeError):
            valeur = None
        self._seance = valeur if valeur in seance.SEANCES else None

    def objets(self, brut, t_ms):
        """`scene/objets` (latché) : illisible -> on garde le tableau précédent."""
        try:
            self._objets, self._objets_ms = objets.decoder(brut), t_ms
        except ValueError:
            pass

    def intention(self, brut, t_ms):
        """`jeu/intention` : la cible que « Ignore » vise (comme la page scène) ; T56 : son `verrou`
        (le verrou de David) est l'accusé du STOP, puis sa levée rend le rouge."""
        try:
            lue = stringtime.loads(brut)
            cible, verrou = lue.get("cible"), lue.get("verrou")
        except (ValueError, TypeError, AttributeError):
            cible = verrou = None
        self._cible_intention = cible if isinstance(cible, str) and cible else None
        # T56 : « après le STOP » = traitée après lui (une intention en file avant compte aussi :
        # limite acceptée, elle ne dit `verrou` que si David l'avait déjà posé).
        if self._stop == "attente" and verrou is True:
            self._stop = "accuse"
        elif self._stop == "accuse" and verrou is False:
            self._stop = None

    def catalogue(self, brut, t_ms):
        """`catalogue` : les fils (clé `playlists`), décodés par theatre_contrats.fils ; illisible ->
        on garde les précédents. Un fil ou une réplique mal formés sont ignorés et DITS (refus
        `catalogue_mal_forme`, bandeau et état) : jamais une exception dans le tic qui porte le STOP (D27)."""
        try:
            brut_fils = stringtime.loads(brut)["playlists"]
        except (ValueError, TypeError, KeyError):
            return
        valides, ecartes = fils_catalogue.decoder(brut_fils)
        self.fils = valides
        if self.fil not in [f["nom"] for f in valides]:
            self.fil, self.i_fil = (valides[0]["nom"] if valides else None), 0
        if ecartes:
            self._refuser("catalogue_mal_forme", f"catalogue : {ecartes} fil(s) ou réplique(s) mal formé(s) ignoré(s)", t_ms)

    def _cibles_visees(self, t_ms):
        """D45 : la liste que le doigt a VUE (lignes de l'écran Cibles du dernier rendu), pas
        `scene/objets` courant, qui a pu se réordonner depuis ; hors écran affiché (une action
        directe), la liste courante."""
        if self._affichee is not None and self._affichee["ecran"] == "cibles":
            return self._affichee["corps"]["lignes"]
        return self._corps_cibles(t_ms)["lignes"]

    def _cibles(self, t_ms):
        if self._objets_ms is None or t_ms - self._objets_ms > objets.PEREMPTION_S * 1000:
            return []
        return list(self._objets.objets[:CIBLES_MAX])

    def _fil(self):
        return next((f for f in self.fils if f["nom"] == self.fil), None)

    # --- état publié ---------------------------------------------------------------------
    def etat(self, t_ms):
        """(organes, refus) de l'enveloppe d'état : `liaison`, `manche` (armé), puis la santé de
        l'écran, du toucher et du gant (décision 47 : diagnostics en ERROR dès qu'une n'est pas ok)."""
        return [appareils.organe_temoin("liaison", self._liaison(t_ms) == "ok"),
                appareils.organe_temoin("manche", self._arme, self.pilotes.manche.sante()),
                *(appareils.organe_temoin(nom, sante == "ok", sante) for nom, sante in
                  (("ecran", self.pilotes.ecran.sante()), ("toucher", self.pilotes.toucher.sante()),
                   ("gant", self.pilotes.gant.sante())))], self._refus

    def repos(self):
        """Démarrage, arrêt (SIGINT/SIGTERM), exception : manche armé -> désarmé (« arrêt du nœud »)."""
        self._desarmer("arrêt du nœud", None)

    # --- cycle ---------------------------------------------------------------------------
    def tic(self, t_ms):
        """20 Hz : entrées des pilotes, surveillance du manche armé, Twist, écran. Le Twist part
        AVANT le rendu : un rendu qui bloque ne retient pas une consigne qui partirait en retard, et
        le tic qui le suit désarme avant toute autre. Aucun signal de présence (D23, décision de
        David du 30/11) : ni `superviseur/battement`, ni `{"presence": true}` sur jeu/console."""
        lectures = [lecture for lecture in self.pilotes.manche.lire() if _lisible(lecture)]
        if lectures:
            if self._arme or lectures[-1] != self._lecture:
                self.journal("manche " + " ".join(f"({a:+.3f}, {b:+.3f})" for a, b in lectures))
            self._lecture, self._lecture_ms = lectures[-1], t_ms
        contacts = self.pilotes.toucher.lire()
        stops = [c for c in contacts if self._vise(*c)[0] == "stop"]
        if stops and len(contacts) > 1:     # STOP d'abord et seul : rien du même lot ne relance après lui
            self.journal(f"{len(contacts) - 1} contact(s) du même tic que STOP ignoré(s)")
        for x, y in stops[:1] or contacts:
            self._toucher(x, y, t_ms)
        if self.sous == "appui":
            self._capturer(self._filtre.fronts(self.pilotes.gant, t_ms), t_ms)
        else:
            for nom in self._filtre.actions(self.pilotes.gant, t_ms):
                self.action(nom, "gant", None, t_ms)
        self._filtre.observer(self.pilotes.gant, t_ms)
        if self._arme:
            self._surveiller(t_ms)
        if self._arme:
            self.publier(contrat.CMD_VEL_REMOTE, self._twist())
        if self.sous == "eteindre" and t_ms - self._contact_ms >= CONFIRMATION_MS:
            self.sous = None                # relecture adverse de c-3 : la confirmation se referme seule
        if self.sous == "appui" and t_ms - self._appui_ms >= CONFIRMATION_MS:
            self.sous = "boutons"
            self._filtre.taire(t_ms)        # un appui arrivé trop tard n'agit pas non plus
            self._dire("abandonné, rien de changé", t_ms)
        if self._du("rendu", t_ms, self.rendu_ms):
            self._affichee, self._contexte_vu = self.vue(t_ms), self._contexte()
            self.pilotes.ecran.afficher(self._affichee)
            ok = self.pilotes.ecran.sante() == "ok"
            if ok and self.pilotes.toucher.sante() == "ok":
                self._rendu_t = t_ms        # décision 48 : sans toucher, ni « Lâcher » ni STOP
            # Décision 71 : un GO qui n'était pas sur l'image précédente (ou un écran qui revient) date
            # son apparition de CE rendu. Écran pas `ok` : aucun GO n'est vu.
            go = {z[:4] for z in ecran.zones(self._affichee) if z[4] == "go"} if ok else set()
            if go - self._go_vus:
                self._go_ms = t_ms
            self._go_vus = go
            # Même règle pour ECRANS_GARDES (relectures adverses de c-3 et de T219) : daté de l'image.
            garde = self._affichee["ecran"] if ok and self._affichee["ecran"] in ECRANS_GARDES else None
            if garde is not None and garde != self._garde_vu:
                self._garde_ms = t_ms
            self._garde_vu = garde

    def _du(self, nom, t_ms, periode_ms):
        """Échéance périodique sans dérive : la suivante est `prévue + période`, pas `maintenant + période`."""
        prevu = self._prochain.get(nom)
        if prevu is not None and t_ms < prevu:
            return False
        self._prochain[nom] = (prevu if prevu is not None and t_ms - prevu < periode_ms else t_ms) + periode_ms
        return True

    # --- entrées -------------------------------------------------------------------------
    def toucher_sim(self, valeur, t_ms):
        """`telecommande/sim/toucher` {"x", "y"} : un toucher d'essai (le pilote refuse hors sim)."""
        ok = (isinstance(valeur, dict) and set(valeur) == {"x", "y"}
              and all(type(valeur[k]) is int for k in "xy")
              and 0 <= valeur["x"] < ecran.LARGEUR and 0 <= valeur["y"] < ecran.HAUTEUR)
        if not ok:
            return self._refuser("toucher_illisible", valeur, t_ms)
        self.pilotes.toucher.injecter(valeur["x"], valeur["y"])

    def manche_sim(self, valeur, t_ms):
        """`telecommande/sim/manche` : une position d'essai en [-1, 1], {"x", "y"} (boîtier) ou
        {"gauche", "droite"} (faders) selon le modèle des réglages (le pilote refuse hors sim)."""
        cles = ("x", "y") if self.manche["modele"] == "boitier" else ("gauche", "droite")
        ok = (isinstance(valeur, dict) and set(valeur) == set(cles)
              and all(type(valeur[k]) in (int, float) and -1 <= valeur[k] <= 1 for k in cles))
        if not ok:
            return self._refuser("manche_illisible", valeur, t_ms)
        self.pilotes.manche.injecter(valeur[cles[0]], valeur[cles[1]])

    def figer_sim(self, valeur, t_ms):
        """`telecommande/sim/figer` {"ms"} : le prochain rendu bloque `ms` (1 à 5000) millisecondes."""
        if not (isinstance(valeur, dict) and set(valeur) == {"ms"} and type(valeur["ms"]) is int
                and 1 <= valeur["ms"] <= 5000):
            return self._refuser("figer_illisible", valeur, t_ms)
        self.pilotes.ecran.figer(valeur["ms"])

    def _vise(self, x, y):
        """(action, argument) que ce contact vise sur l'image affichée ; (None, None) : rien. Rien de
        montré (décision 72) : le pied seul, et c'est STOP."""
        if self._affichee is None or self.pilotes.ecran.sante() != "ok":
            return ("stop" if ecran.dans_le_pied(x, y) else None), None
        return ecran.zone_touchee(self._affichee, x, y) or (None, None)

    def _toucher(self, x, y, t_ms):
        """D45 (décision 69) : la zone est cherchée dans la vue AFFICHÉE (le dernier rendu, jusqu'à
        rendu_ms plus tôt), pas recalculée : un pied passé de STOP à GO entre l'image et le doigt
        envoie le STOP que le doigt visait. Écran pas `ok` (ou jamais rendu) : rien n'est montré, seul
        un contact dans la bande du pied agit, et c'est STOP (décision 72, amende la 69)."""
        self._contact_ms = t_ms
        ici, (nom, arg) = f"contact ({x}, {y})", self._vise(x, y)
        if self._affichee is None or self.pilotes.ecran.sante() != "ok":
            sante, vu = self.pilotes.ecran.sante(), "aucun rendu" if self._affichee is None else "rien de montré"
            if nom is None:
                return self.journal(f"{ici} ignoré : écran {sante}, {vu}")
            return self.journal(f"{ici} -> stop au pied, écran {sante} ({vu}) : "
                                f"{self.action(nom, 'ecran', None, t_ms) or 'accepté'}")
        vu = f"écran {self._affichee['ecran']}, onglet {self._affichee['onglet']}"
        if nom is None:
            return self.journal(f"{ici} -> hors zone ({vu})")
        # « choisir » seul est un NUMÉRO, lu dans l'écran courant : si une liste s'est ouverte ou fermée
        # depuis l'image, il y désigne autre chose que ce que le doigt a visé (3.2 de la revue du 31/12).
        if nom == "choisir" and self._contexte() != self._contexte_vu:
            return self.journal(f"{ici} -> {nom} {arg} ignoré : image dépassée ({vu})")
        self.journal(f"{ici} -> {nom} {arg} ({vu}) : {self.action(nom, 'ecran', arg, t_ms) or 'accepté'}")

    def _contexte(self):
        """Ce que désigne un numéro touché : la page, et les fils (un catalogue republié est une nouvelle liste)."""
        return self.onglet, self.sous, self.fil, self.fils

    def action(self, nom, origine, arg, t_ms):
        """La porte d'entrée. Rend le texte du refus, ou "" si l'action est acceptée."""
        methode = getattr(self, "_a_" + nom, None) if nom in ACTIONS else None
        if methode is None:
            return self._refuser("action_inconnue", nom, t_ms)
        return methode(origine, arg, t_ms)

    # --- actions -------------------------------------------------------------------------
    def _a_onglet(self, origine, arg, t_ms):
        if arg not in ecran.ONGLETS:
            return self._refuser("onglet_inconnu", arg, t_ms)
        if arg != "conduire":
            self._desarmer("onglet quitté", t_ms)
        self.onglet, self.sous = arg, None
        return self._accepter()

    def _a_stop(self, origine, arg, t_ms):
        """Le désarmement du manche EN PREMIER (décision 12), puis le STOP de la page scène
        (`scene_stop_commands`, sans son `follow off` : `jeu/console` stop coupe déjà le suivi) : son `jeu/console` stop vaut celui du désarmement. T56 :
        l'accusé n'est suivi qu'APRÈS les envois (`_suivre_accuse`)."""
        if self._arme:
            self._zeros()
        self.publier(contrat.ANIMATION, False)
        self.publier(contrat.JEU_CONSOLE, {"cmd": "stop"})
        self.publier(contrat.AUDIO, "stop")
        self._arme, self._centre_ms, self._arret_ms = False, None, t_ms   # désarmé APRÈS les envois
        self._stop_pris_ms = t_ms
        self._filtre.taire(t_ms)            # décision 78 : la réplique d'une main sur deux touches ne part pas
        if self.sous == "appui":
            self.sous = "boutons"           # décision 79 : un STOP rend leurs actions aux touches du gant
        self._suivre_accuse(t_ms)
        return self._dire(STOP_NON_RECU if self._non_recu(t_ms) else "STOP envoyé", t_ms)

    def _suivre_accuse(self, t_ms):
        """T56 : jeu `ok` -> pied à STOP, le cycle (re)part (clignote) ; pied à GO, il se ferme (rouge).
        Jeu pas `ok` : rien ne change (N1, seconde relecture : un STOP « retente » parti lui aussi dans
        le vide ne ferme pas l'alarme en cours ; sans cycle, il n'en ouvre pas). Une erreur ici n'est
        qu'un affichage perdu : journalisée, jamais levée vers le STOP, le cycle inchangé."""
        try:
            if self._jeu(t_ms) != "ok":
                return
            ouvert = self._pied(t_ms)["bouton"] == "stop"
        except Exception as erreur:  # noqa: BLE001
            return self.journal(f"accusé du STOP non suivi : {erreur!r}")
        self._stop, self._stop_ms = ("attente", t_ms) if ouvert else (None, None)

    def _non_recu(self, t_ms):
        """T56 : le cycle attend son accusé depuis plus de corps_etat.PEREMPTION_S."""
        return self._stop == "attente" and t_ms - self._stop_ms > corps_etat.PEREMPTION_S * 1000

    def _a_go(self, origine, arg, t_ms):
        """Décision 71 : un GO touché à l'écran l'est au moins REBOND_MS après son apparition (le gant
        ne vise rien à l'écran, il n'est pas concerné)."""
        trop_tot = origine == "ecran" and self._go_ms is not None and t_ms - self._go_ms < REBOND_MS
        refus = (EXTINCTION_EN_COURS if self._extinction else REBOND if self._rebond(t_ms)
                 else GO_TROP_TOT if trop_tot else self._refus_jeu(t_ms))
        if refus:
            return self._refuser(*refus, t_ms)
        lance = self._seance in seance.LANCEES_PAR_GO     # T114 : terminée aussi, comme la page scène
        if lance:
            self.publier(contrat.REHEARSAL_CMD, "start")
        self.publier(contrat.JEU_CONSOLE, {"cmd": "go"})
        self._stop = None                   # T56 : GO envoyé, le cycle de l'accusé se ferme
        return self._dire("séance lancée" if lance else "GO envoyé", t_ms)

    def _a_envoyer(self, origine, arg, t_ms):
        fil = self._fil()
        if self._stop_pris_ms is not None and t_ms - self._stop_pris_ms < REBOND_MS:
            return self._refuser(*REBOND, t_ms)     # une réplique relance une animation : pas dans la foulée d'un STOP
        if fil is None:
            return self._refuser("aucun_fil", "pas de fil reçu du robot", t_ms)
        if self.i_fil >= len(fil["repliques"]):
            return self._refuser("fil_termine", "fil terminé", t_ms)
        replique = fil["repliques"][self.i_fil]
        duree = replique.get("duration", 0)
        for topic, cle in ((contrat.AUDIO, "audio"), (contrat.ANIMATION, "animation")):
            if cle in replique:
                self.publier(topic, replique[cle], duree)
        self.i_fil += 1
        return self._dire(replique["label"], t_ms)

    _a_suivant = _a_envoyer

    def _a_coupe(self, origine, arg, t_ms):
        self.publier(contrat.AUDIO, "stop")
        self.publier(contrat.ANIMATION, False)
        return self._dire("réplique coupée", t_ms)

    def _a_haut(self, origine, arg, t_ms):
        return self._deplacer(-1)

    def _a_bas(self, origine, arg, t_ms):
        return self._deplacer(1)

    def _deplacer(self, sens):
        fil = self._fil()
        if fil is not None:
            n = len(fil["repliques"])
            self.i_fil = (min(self.i_fil, n - 1) + sens + n) % n
        return self._accepter()

    def _a_retour(self, origine, arg, t_ms):
        self.sous = "boutons" if self.sous == "appui" else None
        return self._accepter()

    # --- les boutons du gant (décision 79) --------------------------------------------------
    def _a_reassigner(self, origine, arg, t_ms):
        """Une action touchée dans la liste : elle attend son bouton."""
        if self.sous not in ("boutons", "appui") or arg not in LIBELLES_GANT:
            return self._refuser("reassigner_hors_liste", "refusé : Réglages, Boutons du gant", t_ms)
        if self._garde(t_ms):
            return self._refuser(*BOUTONS_TROP_TOT, t_ms)
        if self.sous == "boutons":          # l'attente s'ouvre ; un second contact ne la prolonge pas
            self._appui_ms = t_ms
        self.sous, self._appui, self._candidat = "appui", arg, None
        return self._accepter()

    def _capturer(self, fronts, t_ms):
        """Les touches enfoncées pendant l'attente : le bouton de STOP fait STOP (et le dit s'il était
        visé pour autre chose) ; sinon la première va à l'action choisie, aucune n'agit. STOP ne change de
        bouton qu'au SECOND appui du même : jusque-là, l'ancien reste le sien."""
        touches = self.pilotes.gant.touches
        if touches["stop"] in fronts:
            self.action("stop", "gant", None, t_ms)
            if self._appui != "stop":
                self._flash += " · ce bouton reste à STOP"
            return
        if fronts:
            n = fronts[0]
            if self._appui == "stop" and n != self._candidat:
                self._candidat = n
                return self._filtre.taire(t_ms)
            self._filtre.taire(t_ms, ecriture=True)
            prise = next((action for action, k in touches.items() if k == n and action != self._appui), None)
            reste = {action: k for action, k in touches.items() if k != n}
            self._affecter({**reste, self._appui: n}, f"{LIBELLES_GANT[self._appui]} = bouton {n}"
                           + (f" · pris à {LIBELLES_GANT[prise]}" if prise else ""), t_ms)

    def _a_liberer(self, origine, arg, t_ms):
        """« Aucun » : l'action choisie n'a plus de bouton ; jamais STOP."""
        if self.sous != "appui":
            return self._refuser("liberer_hors_attente", "refusé : aucune action choisie", t_ms)
        if self._garde(t_ms):
            return self._refuser(*BOUTONS_TROP_TOT, t_ms)
        if self._appui == "stop":
            return self._refuser("stop_sans_bouton", "refusé : STOP garde toujours un bouton", t_ms)
        touches = {action: k for action, k in self.pilotes.gant.touches.items() if action != self._appui}
        return self._affecter(touches, f"{LIBELLES_GANT[self._appui]} : aucun bouton", t_ms)

    def _affecter(self, touches, texte, t_ms):
        garde = self.pilotes.gant.affecter(touches)
        self.sous = "boutons"
        self.journal(f"gant : table changée à l'écran{'' if garde else ', PAS gardée'} : {touches}")
        return self._dire(texte if garde else "changé, mais perdu au redémarrage (pas écrit)", t_ms)

    def _a_choisir(self, origine, arg, t_ms):
        if self.sous == "cibles":
            cibles = self._cibles_visees(t_ms)
            self.sous = None
            if not isinstance(arg, int) or not 0 <= arg < len(cibles):
                return self._refuser("cible_inconnue", arg, t_ms)
            return self._ordre("va_la", t_ms, cibles[arg]["id"], cibles[arg]["nom"])
        if self.sous == "fils":
            self.sous = None
            if not isinstance(arg, int) or not 0 <= arg < len(self.fils):
                return self._refuser("fil_inconnu", arg, t_ms)
            self.fil, self.i_fil = self.fils[arg]["nom"], 0
            return self._accepter()
        if self.onglet == "jeu":
            fil = self._fil()
            if fil is None or not isinstance(arg, int) or not 0 <= arg < len(fil["repliques"]):
                return self._refuser("replique_inconnue", arg, t_ms)
            self.i_fil = arg
            return self._a_envoyer("ecran", None, t_ms)
        if self.onglet == "ordres":
            return self._tuile(arg, t_ms)
        if self.onglet == "reglages":
            return self._reglage(arg, t_ms)
        return self._accepter()

    def _tuile(self, i, t_ms):
        if not isinstance(i, int) or not 0 <= i < len(TUILES):
            return self._refuser("tuile_inconnue", i, t_ms)
        commande = TUILES[i][1]
        if commande == "bug":
            return self._a_bug("ecran", None, t_ms)
        if commande != "va_la":
            return self._ordre(commande, t_ms)
        refus = self._refus_ordre(t_ms)
        if refus:
            return self._refuser(*refus, t_ms)
        if not self._cibles(t_ms):
            return self._refuser("aucune_cible", "aucune cible vue", t_ms)
        self.sous, self.curseur_sous = "cibles", 0
        return self._accepter()

    def _reglage(self, i, t_ms):
        if i == 3:
            self.sous, self._contact_ms = "eteindre", t_ms
        elif i == 0:
            if not self.fils:
                return self._refuser("aucun_fil", "pas de fil reçu du robot", t_ms)
            self.sous = "fils"
            self.curseur_sous = [f["nom"] for f in self.fils].index(self.fil)
        elif i == 1:
            self.vitesse = self.vitesse + PAS_REGLAGE if self.vitesse < 100 else PAS_REGLAGE
        elif i == 2:
            self.lumiere = self.lumiere + PAS_REGLAGE if self.lumiere < 100 else PAS_REGLAGE
            self.publier(contrat.ROBOT_LIGHTS, {"brightness": round(self.lumiere * LUMINOSITE_MAX / 100, 2)})
            self._lumiere_envoyee = True
        elif i == 4:
            if not self.pilotes.gant.touches:
                return self._refuser("pas_de_gant", "refusé : pas de gant sur cette machine", t_ms)
            self.sous = "boutons"
        else:
            return self._refuser("reglage_inconnu", i, t_ms)
        return self._accepter()

    def _a_armer(self, origine, arg, t_ms):
        """Décision 18 : refusé sans liaison `ok` (perdue ou absente, décision 27), avec moins de
        BATTEMENTS_POUR_ARMER battements dans la dernière seconde (décision 62), manche muet ou pas au
        centre ; hors de l'onglet Conduire aussi (« onglet quitté » ne désarmerait plus rien)."""
        if self._arme:
            return self._accepter()
        refus = (("armer_hors_ecran", "refusé : on arme depuis l'écran") if origine != "ecran"
                 else EXTINCTION_EN_COURS if self._extinction
                 else ("armer_hors_conduire", "refusé : onglet Conduire seulement") if self.onglet != "conduire"
                 else REBOND if self._rebond(t_ms)
                 else self._refus_liaison(t_ms) or (
                     LIAISON_FAIBLE if self._faible(t_ms)
                     else MANCHE_MUET if self._muet(t_ms)
                     else None if self._au_centre() else PAS_AU_CENTRE[self.manche["modele"]]))
        if refus:
            return self._refuser(*refus, t_ms)
        self._arme, self._centre_ms = True, t_ms
        return self._dire("manche armé", t_ms)

    def _a_lacher(self, origine, arg, t_ms):
        self._desarmer("lâché", t_ms)
        return self._accepter()

    def _a_eteindre(self, origine, arg, t_ms):
        """Décisions 40, 58 et 73 : de l'écran seulement ; le STOP AVANT la demande à l'hôte. Relecture
        adverse de c-3 : refusé moins de REBOND_MS après l'apparition de la confirmation (comme GO,
        décision 71) ; liaison pas `ok`, on éteint quand même mais le bandeau dit que le STOP n'est pas
        confirmé ; demande posée, Armer et GO sont refusés jusqu'à la mort du nœud."""
        if origine != "ecran":
            return self._refuser("eteindre_hors_ecran", "refusé : on éteint depuis l'écran", t_ms)
        if self._garde(t_ms):
            return self._refuser(*ETEINDRE_TROP_TOT, t_ms)
        self._a_stop(origine, None, t_ms)
        self.sous = None
        if not self.pilotes.hote.eteindre():
            return self._refuser("extinction_impossible",
                                 f"refusé : extinction impossible (hôte {self.pilotes.hote.sante()})", t_ms)
        self._extinction = True
        liaison = self._liaison(t_ms)
        return self._dire("extinction demandée" if liaison == "ok"
                          else f"extinction : STOP non confirmé, liaison {liaison}", t_ms)

    # --- le chemin roues ----------------------------------------------------------------
    def _garde(self, t_ms):
        """L'écran vient d'apparaître : le doigt visait ce qui était là (« Retour », puis « Noter un bug »)."""
        return self._garde_ms is not None and t_ms - self._garde_ms < REBOND_MS

    def _rebond(self, t_ms):
        return self._arret_ms is not None and t_ms - self._arret_ms < REBOND_MS

    def _faible(self, t_ms):
        """Décision 62 : moins de BATTEMENTS_POUR_ARMER battements depuis LIAISON_PERIMEE_MS. Pour ARMER
        seulement : la liaison `ok`, la 8e cause et le témoin gardent leur règle (un battement)."""
        return sum(t_ms - t <= LIAISON_PERIMEE_MS for t in self._battements) < BATTEMENTS_POUR_ARMER

    def _muet(self, t_ms):
        return self._lecture_ms is None or t_ms - self._lecture_ms > MANCHE_MUET_MS

    def _au_centre(self):
        """Chaque axe lu dans la zone morte : les deux faders, pas seulement leur somme."""
        return self._lecture is not None and all(_axe(v) == 0.0 for v in self._lecture)

    def _consigne(self):
        """(avance, droite) en [-1, 1], zone morte comprise. Boîtier (x, y) : avance y, droite x ;
        faders (gauche, droite) : avance = la moyenne, droite = la demi-différence gauche - droite."""
        if self._lecture is None:
            return 0.0, 0.0
        a, b = (_axe(v) for v in self._lecture)
        return (b, a) if self.manche["modele"] == "boitier" else ((a + b) / 2, (a - b) / 2)

    def _twist(self):
        """(linéaire x m/s, angulaire z rad/s) : × vitesse manuelle × plafond, PUIS borné au plafond
        (REP 103 : z positif = vers la gauche, d'où le signe de `droite`). Plafond angulaire = 2 × lin /
        voie (D46) : le robot rend gauche = avance + droite, droite = avance - droite, aux plafonds près."""
        avance, droite = self._consigne()
        f = self.vitesse / 100
        lin = self.manche["lineaire_max"]
        ang = 2 * lin / contrat.VOIE_M
        return _borner(avance * f * lin, lin), _borner(-droite * f * ang, ang)

    def _surveiller(self, t_ms):
        """Armé, à chaque tic : rendu bloqué, manche muet, liaison perdue (8e cause, décision 28),
        10 s au centre (décision 19). La cause la plus proche est dite la première."""
        if self._rendu_t is None or t_ms - self._rendu_t > RENDU_BLOQUE_MS:
            return self._desarmer("écran figé", t_ms)
        if self._muet(t_ms):
            return self._desarmer("manche muet", t_ms)
        if self._liaison(t_ms) != "ok":
            return self._desarmer("liaison perdue", t_ms)
        if not self._au_centre():
            self._centre_ms = None
        elif self._centre_ms is None:
            self._centre_ms = t_ms
        elif t_ms - self._centre_ms >= DESARME_CENTRE_MS:
            self._desarmer("10 s au centre", t_ms)

    def _zeros(self):
        for _ in range(ZEROS):
            self.publier(contrat.CMD_VEL_REMOTE, (0.0, 0.0))

    def _desarmer(self, cause, t_ms):
        """Les Twist nuls, puis `jeu/console` stop (décision 20) ; dit au bandeau. Désarmé : rien.
        `_arme` ne tombe qu'APRÈS les envois : interrompus (un signal au milieu), le repos les refait."""
        if not self._arme:
            return
        self._zeros()
        self.publier(contrat.JEU_CONSOLE, {"cmd": "stop"})
        self._arme, self._centre_ms = False, None
        if t_ms is not None:
            self._arret_ms = t_ms
            self._flash, self._flash_ms = "manche désarmé : " + cause, t_ms

    def _a_bug(self, origine, arg, t_ms):
        """« Noter un problème » (décision 15) : un texte sur `ticket`, que le pont web écrit avec
        l'instantané des topics. Ce que l'écran montrait y est dit ; part sans liaison (décision 63)."""
        self.publier(contrat.TICKET, f"noté depuis la télécommande ({origine}) : onglet {self.onglet}, "
                                     f"fil {self.fil or 'aucun'}, prochaine réplique {self.i_fil + 1}")
        return self._dire("problème noté", t_ms)

    def _a_stop_impro(self, origine, arg, t_ms):
        """Touche réservée du gant, sans effet tant que l'impro est gelée (décision 16)."""
        return ""

    def _a_c_est_moi(self, origine, arg, t_ms):
        """Touche du gant : `designate` « on » — le suivi se verrouille sur la personne centrée."""
        return self._designer("on", "c'est moi", t_ms)

    def _a_regard_libre(self, origine, arg, t_ms):
        """Touche du gant : `designate` « off » — le regard redevient libre."""
        return self._designer("off", "regard libre", t_ms)

    def _designer(self, valeur, libelle, t_ms):
        self.publier(contrat.DESIGNATE, valeur)
        return self._dire(libelle, t_ms)

    def _ordre(self, commande, t_ms, cible=None, libelle=None):
        refus = self._refus_ordre(t_ms)
        if refus:
            return self._refuser(*refus, t_ms)
        ordre = {"cmd": commande}
        cible = cible if cible is not None else (self._cible_intention if commande == "ignore" else None)
        if cible is not None:
            ordre["cible"] = cible
        self.publier(contrat.JEU_CONSOLE, ordre)
        return self._dire(LIBELLES_ORDRES[commande] + (" : " + libelle if libelle else ""), t_ms)

    # --- refus, bandeau ------------------------------------------------------------------
    def _refus_liaison(self, t_ms):
        """ARMER seulement (décision 63 amendant la 27) : liaison perdue ou absente refuse."""
        return {"perdue": LIAISON_PERDUE, "absente": LIAISON_ABSENTE}.get(self._liaison(t_ms))

    def _refus_jeu(self, t_ms):
        """GO et ordres : le jeu (pas de jeu, jeu perdu), pas la liaison (décision 63)."""
        return (PAS_DE_JEU if self._pas_de_jeu(t_ms) else None) or (JEU_PERDU if self._jeu(t_ms) == "perdu" else None)

    def _refus_ordre(self, t_ms):
        return (self._refus_jeu(t_ms) or (None if self._lancee() else SEANCE_PAS_LANCEE)
                or (STOP_ACTIF if self._verrou_actif(t_ms) else None))

    def _accepter(self):
        self._refus = None
        return ""

    def _dire(self, texte, t_ms):
        self._flash, self._flash_ms = texte, t_ms
        return self._accepter()

    def _refuser(self, code, detail, t_ms):
        texte = detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False, default=repr)
        self._refus = appareils.refus(code, texte[:appareils.TEXTE_MAX], t_ms)
        self._flash, self._flash_ms = texte, t_ms
        return texte

    # --- la vue --------------------------------------------------------------------------
    def vue(self, t_ms):
        """Tout ce que l'écran affiche, décidé ici (ecran.py ne fait que dessiner)."""
        liaison = self._liaison(t_ms)
        fil = self._fil()
        if self._arme:
            nom_ecran = "conduite"
        elif self.sous:
            nom_ecran = self.sous
        elif self.onglet == "conduire":
            nom_ecran = "armer"
        elif self.onglet == "jeu":
            nom_ecran = "pret" if (not self._pas_de_jeu(t_ms) and not self._lancee()) else "jeu"
        else:
            nom_ecran = self.onglet
        flash = self._flash if self._flash_ms is not None and t_ms - self._flash_ms < FLASH_MS else ""
        if not flash and self._non_recu(t_ms):
            flash = STOP_NON_RECU           # T56 : un bandeau plus récent passe devant, 2,5 s
        flash = flash or self._filtre.bandeau(self.pilotes.gant, t_ms)
        if not flash and self.pilotes.gant.refusee and self._contact_ms is None:
            flash = TABLE_REFUSEE           # dès le démarrage, jusqu'au premier contact ; la liste le redit
        return {"ecran": nom_ecran, "onglet": self.onglet, "fil": fil["nom"] if fil else "aucun fil",
                "sim": self.sim, "lien_ok": liaison == "ok", "pied": self._pied(t_ms), "flash": flash,
                "stop_bouton": self._stop_bouton(t_ms), "corps": getattr(self, "_corps_" + nom_ecran)(t_ms)}

    def _stop_bouton(self, t_ms):
        """T56 : la couleur du bouton STOP du pied — "rouge" (repos), "eteint" (la demi-période sombre
        du clignotement, cycle sans accusé) ou "gris" (accusé, jeu `ok`). Sans effet sur un pied à GO."""
        if self._stop == "attente":
            return "eteint" if (t_ms - self._stop_ms) // CLIGNOTE_MS % 2 else "rouge"
        if self._stop == "accuse" and self._jeu(t_ms) == "ok":
            return "gris"
        return "rouge"

    def _pied(self, t_ms):
        """Décision 65 : armé, « Manuel » ; sinon la lecture de la page scène (didier_web/paire_jeu.py),
        sans le battement : pas de `corps/etat` frais (jamais reçu ou périmé), puis la séance, puis le
        verrou de David, puis le corps sûr (T59 : « Retenu », fond d'attente, bouton STOP gardé), puis
        « Go » s'il roule ou fait un geste ; arrêté par Didier (09/12) : « Arrêté », sa raison, bouton
        STOP ; arrêté sans autre cause : « Arrêté · GO le relance ». Même table des deux côtés (test_logique.py)."""
        if self._arme:
            return {"classe": "manuel", "etat": "Manuel", "texte": "manche armé", "bouton": "stop"}
        if self._jeu(t_ms) != "ok":
            return {"classe": "liaison", "etat": "Liaison", "texte": "aucun retour du robot", "bouton": "stop"}
        if not self._lancee() and not self._corps[0].suit:      # « Suis-moi » roule aussi hors séance (T232) : STOP
            texte = "terminée" if self._seance == seance.TERMINEE else "pas lancée"
            return {"classe": "attente", "etat": "Séance", "texte": texte, "bouton": "go"}
        if self._verrou_actif(t_ms):
            texte = f"{CAUSES_VERROU[self._verrou[0]]} · {self._verrou[1]}"
            return {"classe": "stop", "etat": "Stop", "texte": texte, "bouton": "go"}
        if self._corps[0].cause in corps_etat.CAUSES_CORPS_SUR:
            return {"classe": "attente", "etat": "Retenu", "texte": corps_etat.MOT_CORPS_SUR, "bouton": "stop"}
        if self._corps[0].marche == corps_etat.EN_ROUTE:
            return {"classe": "go", "etat": "Go", "texte": "en route", "bouton": "stop"}
        if self._corps[0].marche == corps_etat.GESTE:
            return {"classe": "go", "etat": "Go", "texte": "en plein geste", "bouton": "stop"}
        didier = corps_etat.arret_de_didier(self._corps[0])     # 09/12 : jamais « en route » à l'arrêt
        if didier:
            return {"classe": "attente", "etat": "Arrêté", "texte": didier, "bouton": "stop"}
        return {"classe": "attente", "etat": "Arrêté", "texte": "GO le relance", "bouton": "go"}

    def _corps_jeu(self, t_ms):
        fil = self._fil()
        reps = fil["repliques"] if fil else []
        i = min(self.i_fil, len(reps))

        def ligne(k):
            return {"n": str(k + 1), "label": reps[k]["label"], "i": k} if 0 <= k < len(reps) else None
        if i < len(reps):
            courante = {"n": f"{i + 1}/{len(reps)}", "label": reps[i]["label"], "i": i}
        else:
            courante = {"n": "fin" if reps else "", "label": "fil terminé" if reps else "aucun fil reçu", "i": None}
        return {"lignes": [ligne(i - 1), courante, ligne(i + 1), ligne(i + 2), ligne(i + 3)]}

    def _corps_pret(self, t_ms):
        corps = self._corps[0] if self._corps else None
        return {"coches": [["robot", self._liaison(t_ms) == "ok"],
                           ["gant", self.pilotes.gant.sante() == "ok"],
                           ["corps sûr", corps is not None and corps.cause != corps_etat.CORPS_SUR_VERROU],
                           ["séance", False]],
                "titre": "GO", "ligne": "relance la séance" if self._seance == seance.TERMINEE else "lance la séance",
                "aide": "touche ici, ou GO en bas"}

    def _corps_ordres(self, t_ms):
        grise = self._refus_ordre(t_ms) is not None
        cibles = [c.nom for c in self._cibles(t_ms)]
        sous = {"va_la": ", ".join(cibles[:3]) + ("…" if len(cibles) > 3 else ""),
                "bug": "marque l'instant"}
        return {"tuiles": [{"label": libelle, "sous": sous.get(cmd, ""), "grise": grise and cmd != "bug"}
                           for libelle, cmd in TUILES],
                "mention": MENTION_PAS_DE_JEU if self._pas_de_jeu(t_ms) else ""}

    def _corps_cibles(self, t_ms):
        return {"lignes": [{"label": "Va là : " + c.nom, "val": "", "id": c.id, "nom": c.nom}
                           for c in self._cibles(t_ms)]}

    def _corps_fils(self, t_ms):
        return {"lignes": [{"label": f["nom"], "val": f"{len(f['repliques'])} répliques",
                            "cur": f["nom"] == self.fil} for f in self.fils]}

    def _corps_reglages(self, t_ms):
        return {"lignes": [{"label": "Fil", "val": (self.fil or "aucun") + " >"},
                           {"label": "Vitesse manuelle", "val": f"{self.vitesse} %"},
                           {"label": "Luminosité du visage",
                            "val": f"{self.lumiere} %" if self._lumiere_envoyee else "—"},
                           {"label": "Éteindre la télécommande", "val": ">", "danger": True},
                           {"label": "Boutons du gant", "val": ">"}]}

    def _corps_boutons(self, t_ms):
        touches = self.pilotes.gant.touches
        return {"lignes": [{"action": action, "label": libelle, "val": _bouton_gant(touches.get(action)),
                            "prise": action in touches} for action, libelle in LIBELLES_GANT.items()],
                "aide": TABLE_REFUSEE if self.pilotes.gant.refusee
                else "Touche une action pour changer son bouton (1er : près de la paume)."}

    def _corps_appui(self, t_ms):
        stop, sante = self._appui == "stop", self.pilotes.gant.sante()
        if sante in GANT_MUET:
            consigne = GANT_MUET[sante]
        elif self._candidat is not None:
            consigne = f"Bouton {self._candidat} : " + (
                "relâche, attends" if self._filtre.suspecte(self._candidat, t_ms) else "appuie ENCORE")
        else:
            consigne = "Appuie DEUX FOIS sur le même bouton" if stop else "Appuie sur le bouton du gant"
        return {"action": LIBELLES_GANT[self._appui], "consigne": consigne,
                "aide": "maintenant : " + _bouton_gant(self.pilotes.gant.touches.get(self._appui)),
                "retour": "Retour", "liberer": "" if stop else "Aucun"}

    def _corps_eteindre(self, t_ms):
        return {"question": "Éteindre la télécommande ?", "retour": "Retour", "eteindre": "Éteindre",
                "aide": "pour la rallumer : débrancher puis rebrancher son alimentation"}

    def _corps_armer(self, t_ms):
        """La troisième ligne dit la liaison (décision 64 : le voile n'est plus là pour le dire)."""
        centre = "les deux faders au centre" if self.manche["modele"] == "faders" else "le manche au centre"
        liaison = self._liaison(t_ms)
        derniere = ("liaison perdue : pas de conduite" if liaison == "perdue"
                    else "aucun signal des roues : pas de conduite" if liaison == "absente"
                    else "Pour armer : " + centre + ".")
        return {"bouton": "Armer le manche",
                "textes": ["Tant qu'il n'est pas armé, le manche du boîtier ne fait rien.",
                           "Il se désarme seul : STOP, autre onglet, ou 10 s au centre.", derniere]}

    def _corps_conduite(self, t_ms):
        avance, droite = self._consigne()
        compte = ""
        if self._centre_ms is not None:
            reste = max(0, DESARME_CENTRE_MS // 1000 - (t_ms - self._centre_ms) // 1000)   # la maquette
            compte = f"au centre : désarmé dans {reste} s"
        compte = compte or self._filtre.bandeau(self.pilotes.gant, t_ms)    # cet écran n'a pas de bandeau
        return {"avance": round(avance * 100), "droite": round(droite * 100), "compte": compte,
                "bouton": "Lâcher", "aide": "désarme le manche"}


# Les noms d'action que `action` accepte : chacun a sa methode `_a_<nom>`.
ACTIONS = ("onglet", "stop", "go", "envoyer", "suivant", "coupe", "haut", "bas", "retour", "choisir",
           "armer", "lacher", "bug", "stop_impro", "c_est_moi", "regard_libre", "eteindre",
           "reassigner", "liberer")
