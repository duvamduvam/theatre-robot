"""Le filtre des touches du gant (spec L4 décisions 78 et 79) : ce qu'un appui a le droit de faire. Pur,
horloge passée en argument. À chaque tic, logique.py lit par lui (`actions` ou, pendant l'attente d'un
bouton, `fronts`), agit, puis appelle `observer`.

- **Silence** : après un STOP, un bouton retenu ou une attente expirée, le gant ne fait que STOP pendant
  `rebond_ms`.
- **Touche suspecte** : vue enfoncée pendant le silence, elle est ignorée jusqu'à `rebond_ms` après son
  relâchement, sinon le tremblement d'un bouton relâché plus tard ferait partir une réplique. ELLE
  seulement : un bouton collé ne rend pas le reste du gant muet.
- **Touche collée** : enfoncée sans interruption depuis COLLE_MS. Dite à l'écran, sans autre effet.

La touche de STOP n'est jamais suspecte ni ignorée : STOP part toujours, tout de suite.
"""
COLLE_MS = 5000             # personne ne tient une touche aussi longtemps : elle est coincée
STOP_COLLE = "STOP du gant collé : STOP à l'écran"      # collé, il ne fait plus de front : il n'arrête plus rien


class FiltreGant:
    def __init__(self, rebond_ms):
        self.rebond_ms = rebond_ms
        self._silence_ms = None     # le silence court depuis t_ms ; None : aucun
        self._a_redater = False
        self._fronts = []           # les touches enfoncées, lues à ce tic
        self._suspectes = {}        # touche -> t_ms où elle a été vue enfoncée pour la dernière fois
        self._tenues = {}           # touche -> t_ms depuis lequel elle est enfoncée sans interruption

    def taire(self, t_ms, ecriture=False):
        """Le silence court depuis `t_ms`. `ecriture` : ce tic écrit aussi sur la carte SD ; lente, elle
        mangerait le silence avant le tic suivant, qui le redate donc."""
        self._silence_ms, self._a_redater = t_ms, ecriture

    def suspecte(self, n, t_ms):
        """Encore tenue au dernier tic, ou relâchée depuis moins de `rebond_ms`."""
        return n in self._suspectes and (n in self._tenues or t_ms - self._suspectes[n] < self.rebond_ms)

    def _silence(self, t_ms):
        return self._silence_ms is not None and t_ms - self._silence_ms < self.rebond_ms

    def _ouvrir_tic(self, t_ms):
        if self._a_redater:
            self.taire(t_ms)

    def actions(self, gant, t_ms):
        """Les actions à jouer. Décision 78 : un STOP efface les autres touches du même tic."""
        self._ouvrir_tic(t_ms)
        noms, silence = gant.lire(), self._silence(t_ms)
        self._fronts = [gant.touches.get(nom) for nom in noms]
        if "stop" in noms:
            return ["stop"]
        return [nom for nom, n in zip(noms, self._fronts) if not silence and not self.suspecte(n, t_ms)]

    def fronts(self, gant, t_ms):
        """Pendant l'attente : les numéros des touches enfoncées ; le silence n'y retient que les suspectes."""
        self._ouvrir_tic(t_ms)
        self._fronts = gant.lire_fronts()
        return [n for n in self._fronts if n == gant.touches["stop"] or not self.suspecte(n, t_ms)]

    def observer(self, gant, t_ms):
        """En fin de lecture, les actions faites : un STOP, ou un bouton changé, de ce tic compte déjà."""
        tenues, stop = gant.tenues(), gant.touches.get("stop")
        suspectes = {n: vue for n, vue in self._suspectes.items() if self.suspecte(n, t_ms)}
        vues = {*self._fronts, *tenues} if self._silence(t_ms) else suspectes.keys() & set(tenues)
        self._suspectes = {n: vue for n, vue in {**suspectes, **dict.fromkeys(vues, t_ms)}.items() if n != stop}
        self._tenues = {n: t_ms if n in self._fronts else self._tenues.get(n, t_ms) for n in tenues}

    def bandeau(self, gant, t_ms):
        """Ce que l'écran dit d'une touche collée, STOP d'abord ; "" : rien. Gant muet : on ne sait plus."""
        collees = [n for n, depuis in self._tenues.items() if t_ms - depuis >= COLLE_MS]
        if not collees or gant.sante() != "ok":
            return ""
        return STOP_COLLE if gant.touches.get("stop") in collees else f"bouton {collees[0]} collé"
