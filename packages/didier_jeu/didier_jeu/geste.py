"""GESTE COMPOSÉ par le scénariste (lot L2b, 30/12) — règles PURES : quand le sélecteur l'accepte, ce qui le coupe,
et la réponse dans corps/etat.jeu.

Spec : docs/spec-I3-scenariste.md, R2 ter et R4. Le contrat (bornes du geste, composition) est
theatre_contrats.geste_libre ; le sélecteur ne garde que le branchement (Selecteur._proposer_geste, _annuler, _finir).

- TOUT DE SUITE OU JAMAIS (`juger`) : ni file ni annonce, sauf s'il doit s'arrêter pour pivoter (ci-dessous). Refusé
  avec un code, ou composé et publié dans le même passage. L'ordre des refus est celui de theatre_contrats.impro.REFUS_GESTE.
- LES RÈGLES SONT CELLES DE bug.py, appelées : Bugs.interdits (corps sûr, David, curseur, séance, superviseur, calme,
  parole), Bugs.pret (immobilité MESURÉE avant un pivot), Bugs.bouge (avance pendant le pivot). La fréquence des bugs
  ne compte pas : geste.intervalle_min_s depuis la fin de SON geste précédent.
- EN ROULANT (L4a), ou sur sa route sous un arrêt que DIDIER a posé : sans pivot, il ne touche ni la route ni ses
  roues, donc elle ne le refuse pas et ne le coupe pas. S'il ne peut pas s'arrêter pour lui (ci-dessous), son pivot est
  retiré AVANT la composition, jamais tenté ; rien d'autre à jouer : `en_route`. `Faits.retenu` ne dit pas QUI a arrêté : l'arrêt de David est lu par
  Bugs.interdits (verrou, arrete_par_david, curseur) et refusé en `corps`. Manœuvre ou route inconnue : refusé.
- IL S'ARRÊTE POUR PIVOTER (L4b, `Verdict.attend`) : il roule, et la halte est permise (`arret_permis` du sélecteur, vitesse
  mesurée) : accepté entier, il ATTEND (`attend`) la halte et l'immobilité de bug.py. Rien n'est publié sur `animation`
  avant le départ. Tout ce qui le couperait le fait tomber, depuis la PROPOSITION ; de même Didier qui parle, une séquence
  venue d'ailleurs, une halte sans effet, une route qui repart. Tombé : `refuse`, sans écart de 8 s. Parti : un geste
  ordinaire, sa durée et sa rotation comptées depuis le départ.
- SUSPENDU : un geste de David que Didier a suspendu (R4 du lot S1) est un ordre en attente, il passe d'abord.
- COUPÉ (`arret`) par tout ce qui coupe un bug qu'il a choisi, par STOP IMPRO, et s'il n'est jamais vu en scène
  (animations_node l'a refusé) : le scénariste sait alors qu'il n'a pas eu lieu.
- DESCRIPTION HONNÊTE : amputé par la composition (geste_libre.ampute), il joue, mais dit SANS_DESC, et
  corps/etat.jeu porte `ampute` : le scénariste tait la direction qui l'accompagnait.
- FINI SEULEMENT S'IL A QUITTÉ LA SCÈNE (`fini`, Bugs.sortie_du_sien), sa durée comptée depuis qu'il y a PARU : encore
  vu à l'échéance (sa durée et 2 s de marge), ou remplacé avant son terme par un geste de la page, il est coupé, `interrompu`.
- JAMAIS PARU (`paru`) : la réponse part (état, raison), mais Didier n'en dit rien (Jeu.vu_en_scene).
- PIVOT EMPÊCHÉ (T253) : allé à son terme mais tourné, d'après la mesure, de moins de TOURNE_MIN de ce que demandait le
  FORMULAIRE (corps sûr, curseur) : dit coupé, `empeche`, jamais « fini ». Un compte rendu : rien n'est coupé de plus.
  Amputé, il est déjà sans description : jugé sur ce que la séquence demande encore.
- Un geste venu d'AILLEURS (page, sélecteur relancé) est surveillé par Bugs, comme un bug lancé à la main, et coupé
  par un STOP IMPRO reçu (didier_jeu.impro). On n'en connaît ni la description ni la durée : il est dit en cours, jamais fini.
- `references` (posé par le node, relu à chaque geste) rend None si les données sont illisibles : tout est refusé.
"""
from dataclasses import dataclass, replace
from typing import Any, Callable, Dict, List, Optional, Tuple

from theatre_contrats import corps_etat, geste_libre, impro

from didier_jeu import bug

ACTION = "geste"
MARQUEUR = "GESTE INVENTÉ"                    # page (jeu/intention) et journal
SANS_DESC = "un geste inventé"
TOURNE_MIN = 0.5                              # part de la rotation demandée sous laquelle il n'a pas pivoté
EPS = 1e-6


@dataclass(frozen=True)
class Sien:
    """Le geste qu'il a lancé et qui n'est pas fini."""
    jeu: corps_etat.Jeu
    pivote: bool
    duree_s: float
    t: float
    tourne_min_deg: float           # Bugs.tourne_deg à atteindre à la fin, sinon il n'a pas pivoté
    vu: Optional[float] = None      # première apparition en scène


@dataclass(frozen=True)
class Verdict:
    """Refusé (`code`, `texte`) ou à jouer (`sequence`)."""
    desc: str
    code: Optional[str] = None
    texte: str = ""
    sequence: Optional[Dict[str, Any]] = None
    corrections: Tuple[str, ...] = ()
    rotation_deg: float = 0.0       # ce dont il doit avoir tourné, à TOURNE_MIN près
    ampute: bool = False
    attend: bool = False            # il roule : à jouer une fois arrêté


@dataclass(frozen=True)
class Attente:
    """Le geste accepté en roulant, jusqu'à son départ ou sa chute."""
    p: impro.Proposition
    v: Verdict
    t: float                        # sa proposition


def desc(geste: object) -> str:
    """Ce que le public voit, sur une ligne ; le LLM a pu l'oublier."""
    return geste_libre.decrire(geste) or SANS_DESC


def _sur_sa_route(bugs: bug.Bugs, f: bug.Faits) -> bool:
    """Il roule sur sa route, ou elle le retient sous un arrêt. La halte d'un bug compte pour `en_route`, pas ici."""
    return f.retenu or (f.en_route and not bugs.en_halte)


def _sans_pivot(geste: Any) -> Tuple[Any, bool]:
    """Le formulaire sans ses « tourne », et s'il en avait."""
    temps = geste.get("temps") if isinstance(geste, dict) else None
    if not isinstance(temps, list) or not any(isinstance(t, dict) and "tourne" in t for t in temps):
        return geste, False
    return dict(geste, temps=[{cle: v for cle, v in t.items() if cle != "tourne"} if isinstance(t, dict) else t
                              for t in temps]), True


class Gestes:
    def __init__(self, reglages) -> None:
        self.r = reglages
        self.references: Callable[[], Optional[Dict[str, Any]]] = lambda: None
        self.attend: Optional[Attente] = None
        self._sien: Optional[Sien] = None
        self._fin: Optional[float] = None           # fin de son geste précédent, coupé compris

    # ---------------------------------------------------------------- la proposition
    def juger(self, p: impro.Proposition, now: float, bugs: bug.Bugs, f: bug.Faits, *, allumee: bool, ordre_david: bool,
              occupe: bool, arret_permis: bool = False) -> Verdict:
        """Accepté ou refusé, à l'instant. `occupe` : une action engagée, ou un regard demandé, tient le corps.
        `arret_permis` : le sélecteur ne voit rien contre une halte (ni go récent, ni arrêt récent ou en cours)."""
        dit = desc(p.geste)
        if not allumee:
            return Verdict(dit, impro.REFUS_IMPRO_COUPEE, "impro coupée")
        if p.n is None or p.geste is None:
            return Verdict(dit, impro.REFUS_INCONNU, "sans numéro ou sans geste")
        references = self.references()
        if references is None:
            return Verdict(dit, impro.REFUS_INCONNU, "données du robot illisibles")
        sur_sa_route = _sur_sa_route(bugs, f)
        forme, pivot_retire = _sans_pivot(p.geste) if sur_sa_route else (p.geste, False)
        sequence, corrections = geste_libre.composer(forme, references)
        attend = False
        if pivot_retire and arret_permis and f.en_route and bugs.sans_mesure(now) is None:
            entiere, notes = geste_libre.composer(p.geste, references)
            if "wheels" in (entiere or ()):
                sequence, corrections, pivot_retire, attend = entiere, notes, False, True
        if sequence is None and not pivot_retire:
            return Verdict(dit, impro.REFUS_INCONNU, " ; ".join(corrections[-3:]))
        causes = bugs.interdits(now, replace(f, retenu=False)) + [(code, texte) for vrai, code, texte in (
            (ordre_david, impro.REFUS_ORDRE_DAVID, "un ordre de David passe d'abord"),
            (bugs.chat_state in bug.CHAT_OCCUPE, impro.REFUS_PAROLE, "il parle ou réfléchit"),
            (not f.a_l_arret and not sur_sa_route, impro.REFUS_EN_ROUTE, "il manœuvre, ou sa route n'a rien dit"),
            (sequence is None, impro.REFUS_EN_ROUTE, "sur sa route il ne pivote pas, et le geste n'a rien d'autre"),
            (occupe or bool(f.sequence), impro.REFUS_OCCUPE, "il fait déjà autre chose"),
            ("wheels" in (sequence or ()) and not attend and not bugs.pret(now, f), impro.REFUS_MOUVEMENT,
             "il pivoterait sans être mesuré immobile"),
            (self._fin is not None and now - self._fin < self.r.get("geste.intervalle_min_s") - EPS,
             impro.REFUS_TROP_TOT, "trop tôt après son geste précédent"),
        ) if vrai]
        if causes:
            code, texte = min(causes, key=lambda c: impro.REFUS_GESTE.index(c[0]))
            return Verdict(dit, code, texte)
        rotation_deg = geste_libre.rotation_du_formulaire(p.geste)
        assert sequence is not None
        if pivot_retire:
            corrections = ["sur sa route : « tourne » retiré"] + corrections
        ampute = geste_libre.ampute(p.geste, sequence)
        if ampute:
            rotation_deg = geste_libre.rotation_demandee(sequence)
            dit, corrections = SANS_DESC, [f"description tue, le geste est amputé : {dit}"] + corrections
        return Verdict(dit, sequence=sequence, corrections=tuple(corrections), rotation_deg=rotation_deg,
                       ampute=ampute, attend=attend)

    def refuser(self, p: impro.Proposition, v: Verdict, now: float, bugs: bug.Bugs) -> None:
        """La réponse au scénariste, qui ne remplace jamais un jeu en cours."""
        if self._sien is None and self.attend is None and not bugs.en_scene(now):
            bugs.noter(self._jeu(v.desc, corps_etat.JEU_REFUSE, p.n, v.code), now)

    def lancer(self, p: impro.Proposition, v: Verdict, now: float, bugs: bug.Bugs) -> float:
        """Le geste accepté part : -> sa durée (s)."""
        assert v.sequence is not None
        self.attend = None
        duree_s = v.sequence["duration"] / 1000.0
        jeu = replace(self._jeu(v.desc, corps_etat.JEU_EN_COURS, p.n), ampute=v.ampute)
        self._sien = Sien(jeu, "wheels" in v.sequence, duree_s, now,
                          bugs.tourne_deg + TOURNE_MIN * v.rotation_deg)
        return duree_s

    @staticmethod
    def _jeu(dit: str, etat: str, n: Optional[int] = None, raison: Optional[str] = None) -> corps_etat.Jeu:
        return corps_etat.Jeu(corps_etat.JEU_GESTE, geste_libre.NOM, dit, etat, n, raison)

    # ---------------------------------------------------------------- pendant, et la fin
    def paru(self, now: float) -> None:
        """animation_state montre la séquence engagée ; seule la première fois compte."""
        if self._sien is not None and self._sien.vu is None:
            self._sien = replace(self._sien, vu=now)

    def arret(self, now: float, bugs: bug.Bugs, f: bug.Faits, allumee: bool) -> Optional[Tuple[str, str]]:
        """Ce qui COUPE le sien, ou fait TOMBER celui qui attend, (code, texte) ; None = rien."""
        if self.attend is not None:
            return self._chute(self.attend, now, bugs, f, allumee)
        s = self._sien
        if s is None:
            return None
        if not allumee:
            return impro.REFUS_IMPRO_COUPEE, "impro coupée"
        # Relancé sous le même nom par la page : on ne sait plus s'il pivote, donc il pivote. Sans pivot, la route peut
        # partir, manœuvrer ou s'arrêter sous lui.
        pivote = s.pivote or bugs.a_la_main(now) is not None
        causes: List[Tuple[str, str]] = bugs.interdits(now, f if pivote else replace(f, retenu=False), s.t)
        if causes:
            return causes[0]
        if pivote and not f.a_l_arret:
            return impro.REFUS_EN_ROUTE, "il roule"
        bouge = bugs.bouge(now, f, en_jeu=True) if pivote else None
        if bouge is not None:
            return impro.REFUS_MOUVEMENT, bouge
        if not bugs.geste_en_scene(now) and now - s.t >= bug.FIN_ATTENDUE_S - EPS:
            return impro.COUPE_SANS_SUITE, "il n'a jamais paru en scène"
        return None

    def _chute(self, a: Attente, now: float, bugs: bug.Bugs, f: bug.Faits, allumee: bool) -> Optional[Tuple[str, str]]:
        pret = bugs.pret(now, f)
        causes = bugs.interdits(now, f, a.t) + [(code, texte) for vrai, code, texte in (
            (bugs.chat_state in bug.CHAT_OCCUPE, impro.REFUS_PAROLE, "il parle ou réfléchit"),
            (bool(f.sequence), impro.REFUS_OCCUPE, "une autre séquence joue"),
            # Halte refusée, sans suite, ou route rallumée depuis (Bugs.route) : jamais un pivot en roulant.
            (not f.a_l_arret and not bugs.en_halte, impro.REFUS_MOUVEMENT, "sa route ne s'arrête pas, ou repart"),
            (not pret and now - a.t >= self.r.get("bug.arret_max_s") - EPS, impro.REFUS_MOUVEMENT,
             "il ne s'est pas arrêté à temps"),
        ) if vrai]
        return (impro.REFUS_IMPRO_COUPEE, "impro coupée") if not allumee else causes[0] if causes else None

    def coupe(self, now: float, bugs: bug.Bugs, f: bug.Faits, allumee: bool) -> Dict[str, Any]:
        """Le sélecteur le coupe, ou y renonce avant son départ : -> ce que le journal en dit (`n`, `code`). Celui qui
        attend et que rien n'interdit cède à autre chose : un regard demandé."""
        raison = self.arret(now, bugs, f, allumee)
        a, self.attend = self.attend, None
        if a is not None:       # rien n'a été joué : un refus, et l'écart de 8 s ne repart pas
            code = impro.REFUS_OCCUPE if raison is None else raison[0]
            bugs.noter(self._jeu(a.v.desc, corps_etat.JEU_REFUSE, a.p.n, code), now)
            return {"n": a.p.n, "code": code}
        return self._clore(now, bugs, corps_etat.JEU_COUPE, impro.COUPE_INTERROMPU if raison is None else raison[0])

    def fini(self, now: float, bugs: bug.Bugs) -> Dict[str, Any]:
        """Il a quitté la scène, à son heure ou arrêté par un autre que le sélecteur ; ou son échéance est passée."""
        if self._sien is not None:
            sortie, vu = bugs.sortie_du_sien(now), self._sien.vu
            if sortie is None or vu is None or sortie - vu < self._sien.duree_s - bug.FIN_TOLERANCE_S - EPS:
                return self._clore(now, bugs, corps_etat.JEU_COUPE, impro.COUPE_INTERROMPU)
        if self._sien is not None and self._sien.pivote and bugs.tourne_deg < self._sien.tourne_min_deg:
            return self._clore(now, bugs, corps_etat.JEU_COUPE, impro.COUPE_EMPECHE)
        return self._clore(now, bugs, corps_etat.JEU_FINI, None)

    def _clore(self, now: float, bugs: bug.Bugs, etat: str, code: Optional[str]) -> Dict[str, Any]:
        s, self._sien, self._fin = self._sien, None, now
        if s is None:
            return {}
        bugs.noter(replace(s.jeu, etat=etat, raison=code, vu_en_scene=s.vu is not None), now)
        return {"n": s.jeu.n, "code": code}

    # ---------------------------------------------------------------- ce que Didier en sait
    def jeu(self, now: float, bugs: bug.Bugs) -> Optional[corps_etat.Jeu]:
        """Le champ `jeu` de corps/etat : le geste vu en scène, le sien ou celui d'ailleurs ; sinon ce qu'en disent les
        bugs (qui gardent aussi le souvenir d'un geste)."""
        if self.attend is not None:
            return self._jeu(self.attend.v.desc, corps_etat.JEU_ANNONCE, self.attend.p.n)
        if bugs.geste_en_scene(now):
            if self._sien is not None:
                return self._sien.jeu
            if bugs.a_la_main(now) is not None:
                return self._jeu(SANS_DESC, corps_etat.JEU_EN_COURS)
        return bugs.jeu(now)
