"""Règles PURES de la sono (geste G4, spec L3 décision 13) : stdlib, horloge passée en argument
(ms, MONOTONE : tenues et débuts sont des durées), pilotes injectés — la logique ne sait pas quel
pilote elle a. Une seule heure murale entre : `murale_ms`, pour le `debut_ms` PUBLIÉ (T5).

Le nœud (noeud.py) appelle `etat(t_ms)`, `repos()`, `tic(t_ms)` (20 Hz), `audio(valeur, t_ms)`
et `relais(valeur, t_ms)` ; il ne décide rien. Les pilotes : `pilote.audio` (PiloteAudio) et
`pilote.relais` (PiloteRelais), pilotes/base.py.

Règles (README § Comportement) :
1. Audio, une piste à la fois : un chemin accepté arrête la lecture en cours puis joue ; le même
   chemin rejoué repart du début ; "stop" arrête ; fin de fichier -> repos (vue au tic).
2. Chemin absolu ou contenant ".." -> refus `chemin_invalide` ; absent du manifeste ->
   `audio_inconnu` ; au manifeste mais absent du disque -> `audio_absent` et organe en `erreur`
   jusqu'au prochain ordre accepté. Un refus ne coupe pas la lecture en cours.
3. Relais = impulsion bornée : un nom connu met le relais actif pendant `tenue_ms`, puis repos ;
   rejoué pendant la tenue, il la prolonge d'une tenue ; "stop" remet tous les relais au repos ;
   nom inconnu -> `relais_inconnu`, rien ne bouge. Aucun ordre ne laisse un relais actif sans fin.
4. `repos()` (démarrage, arrêt, exception — appelé par theatre_gabarit.noeud AVANT de publier ou
   de sortir) : audio arrêté, tous les relais au repos.
5. Payload qui n'est pas une chaîne -> refus `ordre_illisible`.
`refus` = le DERNIER ordre refusé, remis à None par le premier ordre accepté.
"""
import json

from theatre_contrats import appareils

STOP = "stop"
ORGANE_AUDIO = "audio"
CHEMIN_INVALIDE = "chemin_invalide"
AUDIO_INCONNU = "audio_inconnu"
AUDIO_ABSENT = "audio_absent"
RELAIS_INCONNU = "relais_inconnu"
ORDRE_ILLISIBLE = "ordre_illisible"
ERREUR = "erreur"              # santé d'organe (theatre_contrats.appareils.SANTES)


def _detail(valeur):
    texte = valeur if isinstance(valeur, str) else json.dumps(valeur, ensure_ascii=False, default=repr)
    return texte[:appareils.TEXTE_MAX]


def chemin_invalide(chemin):
    return chemin.startswith("/") or ".." in chemin


class Sono:
    def __init__(self, pilote, reglages, manifeste, murale_ms):
        """`reglages` : sono_core.reglages.valider ; `manifeste` : {chemin: durée ms ou None} ;
        `murale_ms` : l'heure du PC (epoch, ms), lue seulement pour publier `debut_ms` (la page
        scène le compare à l'heure du navigateur) — jamais pour mesurer une durée."""
        self.pilote = pilote
        self.murale_ms = murale_ms
        self.manifeste = dict(manifeste)
        self.relais_conf = {n: c for n, c in reglages["relais"].items() if n != "pcf8574_adresse"}
        self._piste = ""
        self._debut_ms = None
        self._duree_ms = None
        self._audio_erreur = False
        self._fin_ms = {}            # relais actif -> fin de tenue (ms) ; absent = au repos
        self._refus = None

    # --- état ----------------------------------------------------------------------------
    def etat(self, t_ms):
        """(organes, refus) de l'enveloppe d'état (theatre_contrats.appareils)."""
        sante_audio = ERREUR if self._audio_erreur else self.pilote.audio.sante()
        # `_debut_ms` est monotone : l'heure publiée = maintenant (murale) moins l'âge de la lecture.
        debut = None if self._debut_ms is None else self.murale_ms() - (t_ms - self._debut_ms)
        organes = [appareils.organe_audio(ORGANE_AUDIO, self._piste, debut,
                                          self._duree_ms, sante_audio)]
        sante_relais = self.pilote.relais.sante()
        organes += [appareils.organe_relais(nom, nom in self._fin_ms, sante_relais)
                    for nom in self.relais_conf]
        return organes, self._refus

    # --- cycle ---------------------------------------------------------------------------
    def repos(self):
        """Tous les pilotes au repos (démarrage, arrêt, exception)."""
        self.pilote.audio.arreter()
        self._silence()
        for conf in self.relais_conf.values():
            self.pilote.relais.ecrire(conf["canal"], False)
        self._fin_ms.clear()

    def tic(self, t_ms):
        """20 Hz : fin de lecture (vue au pilote), fin des impulsions arrivées à terme."""
        if self._piste and not self.pilote.audio.en_cours():
            self._silence()
        for nom in [n for n, fin in self._fin_ms.items() if t_ms >= fin]:
            self.pilote.relais.ecrire(self.relais_conf[nom]["canal"], False)
            del self._fin_ms[nom]

    # --- ordres --------------------------------------------------------------------------
    def audio(self, valeur, t_ms):
        if not isinstance(valeur, str):
            return self._refuser(ORDRE_ILLISIBLE, valeur, t_ms)
        if valeur == STOP:
            self.pilote.audio.arreter()
            self._silence()
            return self._accepter()
        if chemin_invalide(valeur):
            return self._refuser(CHEMIN_INVALIDE, valeur, t_ms)
        if valeur not in self.manifeste:
            return self._refuser(AUDIO_INCONNU, valeur, t_ms)
        if not self.pilote.audio.disponible(valeur):
            self._refuser(AUDIO_ABSENT, valeur, t_ms)
            self._audio_erreur = True
            return
        self.pilote.audio.arreter()
        self.pilote.audio.jouer(valeur)
        self._piste, self._debut_ms, self._duree_ms = valeur, t_ms, self.manifeste[valeur]
        self._accepter()

    def relais(self, valeur, t_ms):
        if not isinstance(valeur, str):
            return self._refuser(ORDRE_ILLISIBLE, valeur, t_ms)
        if valeur == STOP:
            for conf in self.relais_conf.values():
                self.pilote.relais.ecrire(conf["canal"], False)
            self._fin_ms.clear()
            return self._accepter()
        if valeur not in self.relais_conf:
            return self._refuser(RELAIS_INCONNU, valeur, t_ms)
        tenue = self.relais_conf[valeur]["tenue_ms"]
        if valeur in self._fin_ms:
            self._fin_ms[valeur] += tenue
        else:
            self.pilote.relais.ecrire(self.relais_conf[valeur]["canal"], True)
            self._fin_ms[valeur] = t_ms + tenue
        self._accepter()

    # --- interne -------------------------------------------------------------------------
    def _silence(self):
        self._piste, self._debut_ms, self._duree_ms = "", None, None

    def _accepter(self):
        self._refus = None
        self._audio_erreur = False

    def _refuser(self, code, valeur, t_ms):
        self._refus = appareils.refus(code, _detail(valeur), t_ms)
