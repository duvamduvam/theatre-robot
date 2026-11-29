"""Règles PURES de la télécommande (geste G4, spec L4 décisions 6 à 16) : stdlib + contrats purs,
horloge passée en argument (ms, horloge murale), pilotes et publication injectés.

Le nœud (noeud.py) appelle `etat(t_ms)`, `repos()`, `tic(t_ms)` (20 Hz) et un rappel par topic lu ;
il ne décide rien. UNE porte d'entrée : `action(nom, origine, arg, t_ms)` (`origine` : `ecran` ou
`gant`) ; un toucher est traduit en action par la table des zones de l'écran affiché
(`ecran.zone_touchee`). `vue(t_ms)` est TOUT ce que l'écran sait (ecran.py le dessine, sans règle).

Ce que le robot dit (spec décision 8) : la télécommande n'invente rien, elle affiche.
- liaison `ok` : `corps/etat` reçu depuis moins de 3 s ; `perdue` : il l'a été, il ne l'est plus
  (voile rouge, rien ne part) ; `absente` : jamais reçu — le vrai robot aujourd'hui, sans
  `didier_jeu` : « pas de jeu sur ce robot ». « Pas de jeu » n'est PAS « liaison perdue »
  (précisé le 29/11) : le fil (Envoyer, Coupe) reste disponible, les ordres et GO sont refusés.
- séance lancée = `rehearsal/state` à `en_cours` (comme le sélecteur de jeu) ;
- verrou de David = la cause de `corps/etat` (STOP console, mot d'arrêt, route off).

Refus (maquette, dans cet ordre) : liaison perdue, pas de jeu, séance pas lancée, STOP actif. Un
refus est dit à l'écran (bandeau) et dans l'enveloppe d'état (`refus`, remis à None par la
première action acceptée).

Ce que L4a ne fait PAS : le manche et les roues (armement refusé « L4b »), le BUG (« L4c »), la
luminosité du visage n'est pas publiée (aucun contrat), l'impro est gelée (STOP IMPRO sans effet).
"""
import json
import time

from theatre_contrats import appareils, corps_etat, objets, seance

from telecommande_core import contrat, ecran

FLASH_MS = 2500
BATTEMENT_MS = 200          # superviseur/battement : 5 Hz (spec décision 14)
PRESENCE_MS = 500           # jeu/console {"presence": true} : 2 Hz
CIBLES_MAX = 5              # ce qui tient à l'écran avec « Retour »
PAS_REGLAGE = 20            # vitesse et luminosité : 20, 40 … 100 %, puis retour à 20
REGLAGE_DEFAUT = 60
CAUSES_VERROU = {corps_etat.DAVID_STOP_CONSOLE: "console", corps_etat.DAVID_STOP_VOIX: "voix",
                 corps_etat.DAVID_ROUTE_OFF: "route off"}
LIBELLES_ORDRES = {"va_la": "Va là", "joue_avec": "Joue avec lui", "ignore": "Ignore",
                   "reviens": "Reviens", "plus_lent": "Plus lent"}
# Les six tuiles de l'écran Ordres, dans l'ordre : (libellé, commande) ; la dernière est le BUG.
TUILES = (("Va là", "va_la"), ("Joue avec lui", "joue_avec"), ("Ignore", "ignore"),
          ("Reviens", "reviens"), ("Plus lent", "plus_lent"), ("Bug", "bug"))
MENTION_PAS_DE_JEU = "pas de jeu sur ce robot"

LIAISON_PERDUE = ("liaison_perdue", "refusé : liaison perdue")
PAS_DE_JEU = ("pas_de_jeu", "refusé : " + MENTION_PAS_DE_JEU)
SEANCE_PAS_LANCEE = ("seance_non_lancee", "refusé : séance pas lancée")
STOP_ACTIF = ("stop_actif", "refusé : STOP, GO d'abord")


def heure_locale(t_ms):
    return time.strftime("%H:%M", time.localtime(t_ms / 1000))


class Telecommande:
    def __init__(self, pilotes, config, publier, heure=heure_locale):
        """`config` : telecommande_core.reglages.valider ; `publier(topic, valeur, duree_ms=0)` :
        envoie sur un topic du robot (le nœud y met le codec StringTime) ; `heure(t_ms)` : « HH:MM »."""
        self.pilotes = pilotes
        self.rendu_ms = config["rendu_ms"]
        self.publier = publier
        self.heure = heure
        self.onglet, self.sous, self.curseur_sous = "jeu", None, 0
        self.fil, self.i_fil = None, 0
        self.fils = []
        self.vitesse = self.lumiere = REGLAGE_DEFAUT
        self._corps = None              # (EtatCorps, reçu à t_ms) ; None = jamais reçu
        self._corps_vu = False
        self._verrou = ("", "")         # (cause, « HH:MM » où on l'a vue naître)
        self._seance = None
        self._objets, self._objets_ms = objets.VIDE, None
        self._cible_intention = None
        self._flash, self._flash_ms = "", None
        self._refus = None
        self._prochain = {}

    # --- ce que dit le robot ------------------------------------------------------------
    def _liaison(self, t_ms):
        if self._corps is not None and t_ms - self._corps[1] <= corps_etat.PEREMPTION_S * 1000:
            return "ok"
        return "perdue" if self._corps_vu else "absente"

    def _pas_de_jeu(self, t_ms):
        return self._liaison(t_ms) == "absente" and self._seance is None

    def _lancee(self):
        return self._seance == seance.EN_COURS

    def _verrou_actif(self, t_ms):
        return self._liaison(t_ms) == "ok" and self._corps[0].cause in CAUSES_VERROU

    def corps(self, brut, t_ms):
        """`corps/etat` (latché, republié toutes les 2 s)."""
        etat = corps_etat.decoder(brut)
        self._corps, self._corps_vu = (etat, t_ms), True
        if etat.cause in CAUSES_VERROU and self._verrou[0] != etat.cause:
            self._verrou = (etat.cause, self.heure(t_ms))
        elif etat.cause not in CAUSES_VERROU:
            self._verrou = ("", "")

    def seance(self, brut, t_ms):
        """`rehearsal/state` (latché) : {"seance": "attente"|"en_cours"|"terminee"}."""
        try:
            valeur = json.loads(brut).get("seance")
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
        """`jeu/intention` : la cible que « Ignore » vise (comme la page scène)."""
        try:
            cible = json.loads(brut).get("cible")
        except (ValueError, TypeError, AttributeError):
            cible = None
        self._cible_intention = cible if isinstance(cible, str) and cible else None

    def catalogue(self, brut, t_ms):
        """`catalogue` : les fils (clé `playlists`) ; illisible -> on garde les précédents."""
        try:
            fils = json.loads(brut)["playlists"]
        except (ValueError, TypeError, KeyError):
            return
        valides = [f for f in fils if isinstance(f, dict) and isinstance(f.get("nom"), str)
                   and isinstance(f.get("repliques"), list) and f["repliques"]] if isinstance(fils, list) else []
        self.fils = valides
        if self.fil not in [f["nom"] for f in valides]:
            self.fil, self.i_fil = (valides[0]["nom"] if valides else None), 0

    def _cibles(self, t_ms):
        if self._objets_ms is None or t_ms - self._objets_ms > objets.PEREMPTION_S * 1000:
            return []
        return list(self._objets.objets[:CIBLES_MAX])

    def _fil(self):
        return next((f for f in self.fils if f["nom"] == self.fil), None)

    # --- état publié ---------------------------------------------------------------------
    def etat(self, t_ms):
        """(organes, refus) de l'enveloppe d'état : les deux témoins, `liaison` et `manche` (armé :
        toujours faux en L4a)."""
        return [appareils.organe_temoin("liaison", self._liaison(t_ms) == "ok"),
                appareils.organe_temoin("manche", False, self.pilotes.manche.sante())], self._refus

    def repos(self):
        """Démarrage, arrêt, exception : aucun actionneur en L4a (L4b y désarmera le manche)."""

    # --- cycle ---------------------------------------------------------------------------
    def tic(self, t_ms):
        """20 Hz : entrées des pilotes, écran, battements. Le battement part APRÈS le rendu, dans le
        même fil : un écran bloqué ou un rendu qui lève = plus de battement."""
        for x, y in self.pilotes.toucher.lire():
            self._toucher(x, y, t_ms)
        for nom in self.pilotes.gant.lire():
            self.action(nom, "gant", None, t_ms)
        if self._du("rendu", t_ms, self.rendu_ms):
            self.pilotes.ecran.afficher(self.vue(t_ms))
        if self._du("battement", t_ms, BATTEMENT_MS):
            self.publier(contrat.BATTEMENT, None)
        if self._du("presence", t_ms, PRESENCE_MS):
            self.publier(contrat.JEU_CONSOLE, {"presence": True})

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

    def _toucher(self, x, y, t_ms):
        zone = ecran.zone_touchee(self.vue(t_ms), x, y)
        if zone is not None:
            self.action(zone[0], "ecran", zone[1], t_ms)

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
        self.onglet, self.sous = arg, None
        return self._accepter()

    def _a_stop(self, origine, arg, t_ms):
        """Le STOP de la page scène, à l'identique (`scene_stop_commands`) ; L4b y ajoutera le
        désarmement du manche EN PREMIER (décision 12)."""
        self.publier(contrat.ANIMATION, False)
        self.publier(contrat.JEU_CONSOLE, {"cmd": "stop"})
        return self._dire("STOP envoyé", t_ms)

    def _a_go(self, origine, arg, t_ms):
        refus = self._refus_liaison(t_ms)
        if refus:
            return self._refuser(*refus, t_ms)
        attente = self._seance == seance.ATTENTE
        if attente:
            self.publier(contrat.REHEARSAL_CMD, "start")
        self.publier(contrat.JEU_CONSOLE, {"cmd": "go", "presence": True})
        return self._dire("séance lancée" if attente else "GO envoyé", t_ms)

    def _a_envoyer(self, origine, arg, t_ms):
        if self._liaison(t_ms) == "perdue":
            return self._refuser(LIAISON_PERDUE[0], "pas parti : liaison perdue", t_ms)
        fil = self._fil()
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
        self.sous = None
        return self._accepter()

    def _a_choisir(self, origine, arg, t_ms):
        if self.sous == "cibles":
            cibles = self._cibles(t_ms)
            self.sous = None
            if not isinstance(arg, int) or not 0 <= arg < len(cibles):
                return self._refuser("cible_inconnue", arg, t_ms)
            return self._ordre("va_la", t_ms, cibles[arg].id, cibles[arg].nom)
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
        if i == 0:
            if not self.fils:
                return self._refuser("aucun_fil", "pas de fil reçu du robot", t_ms)
            self.sous = "fils"
            self.curseur_sous = [f["nom"] for f in self.fils].index(self.fil)
        elif i == 1:
            self.vitesse = self.vitesse + PAS_REGLAGE if self.vitesse < 100 else PAS_REGLAGE
        elif i == 2:
            self.lumiere = self.lumiere + PAS_REGLAGE if self.lumiere < 100 else PAS_REGLAGE
        else:
            return self._refuser("reglage_inconnu", i, t_ms)
        return self._accepter()

    def _a_armer(self, origine, arg, t_ms):
        return self._refuser("conduite_non_disponible", "armement : lot L4b", t_ms)

    def _a_bug(self, origine, arg, t_ms):
        return self._refuser("bug_non_disponible", "BUG : lot L4c", t_ms)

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
        if self._liaison(t_ms) == "perdue":
            return self._refuser(LIAISON_PERDUE[0], "pas parti : liaison perdue", t_ms)
        self.publier(contrat.DESIGNATE, valeur)
        return self._dire(libelle, t_ms)

    def _ordre(self, commande, t_ms, cible=None, libelle=None):
        refus = self._refus_ordre(t_ms)
        if refus:
            return self._refuser(*refus, t_ms)
        ordre = {"cmd": commande, "presence": True}
        cible = cible if cible is not None else (self._cible_intention if commande == "ignore" else None)
        if cible is not None:
            ordre["cible"] = cible
        self.publier(contrat.JEU_CONSOLE, ordre)
        return self._dire(LIBELLES_ORDRES[commande] + (" : " + libelle if libelle else ""), t_ms)

    # --- refus, bandeau ------------------------------------------------------------------
    def _refus_liaison(self, t_ms):
        if self._liaison(t_ms) == "perdue":
            return LIAISON_PERDUE
        return PAS_DE_JEU if self._pas_de_jeu(t_ms) else None

    def _refus_ordre(self, t_ms):
        return (self._refus_liaison(t_ms) or (None if self._lancee() else SEANCE_PAS_LANCEE)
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
        if liaison == "perdue":
            nom_ecran = "voile"
        elif self.sous:
            nom_ecran = self.sous
        elif self.onglet == "conduire":
            nom_ecran = "armer"
        elif self.onglet == "jeu":
            nom_ecran = "pret" if (not self._pas_de_jeu(t_ms) and not self._lancee()) else "jeu"
        else:
            nom_ecran = self.onglet
        flash = self._flash if self._flash_ms is not None and t_ms - self._flash_ms < FLASH_MS else ""
        return {"ecran": nom_ecran, "onglet": self.onglet, "fil": fil["nom"] if fil else "aucun fil",
                "lien_ok": liaison == "ok", "pied": self._pied(liaison, t_ms), "flash": flash,
                "corps": getattr(self, "_corps_" + nom_ecran)(t_ms)}

    def _pied(self, liaison, t_ms):
        if liaison == "perdue":
            return {"classe": "liaison", "etat": "Liaison", "texte": "perdue · rien ne part", "bouton": "stop"}
        if self._pas_de_jeu(t_ms):
            return {"classe": "liaison", "etat": "Liaison", "texte": "aucun retour du robot", "bouton": "stop"}
        if not self._lancee():
            texte = "terminée" if self._seance == seance.TERMINEE else "pas lancée"
            return {"classe": "attente", "etat": "Séance", "texte": texte, "bouton": "go"}
        if self._verrou_actif(t_ms):
            texte = f"{CAUSES_VERROU[self._verrou[0]]} · {self._verrou[1]}"
            return {"classe": "stop", "etat": "Stop", "texte": texte, "bouton": "go"}
        return {"classe": "go", "etat": "Go", "texte": "en route", "bouton": "stop"}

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
                "titre": "GO", "ligne": "séance terminée" if self._seance == seance.TERMINEE else "lance la séance",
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
        return {"lignes": [{"label": "Va là : " + c.nom, "val": ""} for c in self._cibles(t_ms)]}

    def _corps_fils(self, t_ms):
        return {"lignes": [{"label": f["nom"], "val": f"{len(f['repliques'])} répliques",
                            "cur": f["nom"] == self.fil} for f in self.fils]}

    def _corps_reglages(self, t_ms):
        return {"lignes": [{"label": "Fil", "val": (self.fil or "aucun") + " >"},
                           {"label": "Vitesse manuelle", "val": f"{self.vitesse} %"},
                           {"label": "Luminosité du visage", "val": f"{self.lumiere} %"}]}

    def _corps_armer(self, t_ms):
        return {"bouton": "Armer le manche",
                "textes": ["Tant qu'il n'est pas armé, le manche du boîtier ne fait rien.",
                           "Il se désarme seul : STOP, autre onglet, ou 10 s au centre.",
                           "Armement : pas encore disponible (L4b)."]}

    def _corps_voile(self, t_ms):
        return {"titre": "Liaison perdue",
                "lignes": ["Didier s'arrête en moins d'une seconde.",
                           "Rien ne part tant que le point n'est pas vert."]}


# Les noms d'action que `action` accepte : chacun a sa methode `_a_<nom>`.
ACTIONS = ("onglet", "stop", "go", "envoyer", "suivant", "coupe", "haut", "bas", "retour", "choisir",
           "armer", "bug", "stop_impro", "c_est_moi", "regard_libre")
