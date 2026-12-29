"""L'écran de la télécommande, direction « Régie » (maquette docs/etudes/ux-telecommande/maquette-regie.html,
29/11) : la DISPOSITION et le DESSIN d'une vue, rien d'autre. Aucune règle ici (spec L4 §7) : la
logique (logique.py) décide de tout — quel écran, quels textes, grisé ou non, quel pied — et
rend une `vue` (dictionnaire de données) ; ce module la dessine (`rendre`) et dit où l'on peut
toucher (`zones`, `zone_touchee`).

Deux moitiés, pour que la logique n'importe pas Pillow :
- la géométrie (constantes, `zones`) est de la stdlib pure, la même pour le dessin et pour la table
  des zones touchables : c'est elle qui « tire la table du rendu » (spec L4 décision 7) ;
- `rendre(vue) -> PIL.Image` importe Pillow À L'APPEL et dessine 480 x 320.

Polices : Ubuntu Sans et Ubuntu Sans Mono, EMBARQUÉES (`polices/`, licence Ubuntu Font Licence) :
l'image de référence des tests doit être la même sur le PC, en CI et sur le Pi. Moteur de texte
BASIC (pas raqm), pour la même raison.

Forme de la `vue` (clés lues ici ; la logique les construit, test_logique les grave) :
  ecran    : "jeu" | "pret" | "ordres" | "cibles" | "reglages" | "fils" | "eteindre" | "boutons" | "appui" |
             "armer" | "conduite"
  onglet   : "jeu" | "ordres" | "conduire" | "reglages"   (l'onglet allumé)
  fil      : nom du fil choisi (en-tête, à droite)
  sim      : bool (la pastille « SIM » de l'en-tête : domaine 43, pas le vrai robot)
  lien_ok  : bool (le point de l'en-tête)
  pied     : {"classe": "go"|"stop"|"attente"|"liaison"|"manuel", "etat", "texte", "bouton": "stop"|"go"|None}
  flash    : texte du bandeau orange (2,5 s), "" = aucun
  stop_bouton : "rouge" | "eteint" | "gris" — la couleur du bouton STOP du pied (T56 : l'accusé du
             STOP ; "eteint" = la demi-période sombre du clignotement) ; sans effet sur GO
  corps    : le contenu de l'écran (voir `_corps_*`)
"""
import pathlib

LARGEUR, HAUTEUR = 480, 320
ENTETE_H, PIED_H = 34, 58
CORPS_Y0, CORPS_Y1 = ENTETE_H, HAUTEUR - PIED_H       # 34 .. 262
ONGLETS = ("jeu", "ordres", "conduire", "reglages")
NOMS_ONGLETS = {"jeu": "Jeu", "ordres": "Ordres", "conduire": "Conduire", "reglages": "Réglages"}
LARGEURS_ONGLETS = (60, 80, 96, 100)                  # fixes : la table des zones ne dépend d'aucune police
PASTILLE_SIM = (sum(LARGEURS_ONGLETS) + 6, 3, sum(LARGEURS_ONGLETS) + 60, ENTETE_H - 4)     # hors de toute zone
BOUTON_PIED_L = 124
JEU_COL_X = 330                                       # le fil à gauche, les gros boutons à droite
LISTE_X0, LISTE_X1 = 10, LARGEUR - 10
RANGEE_H, RANGEE_PAS = 34, 36
RANGEES_MAX_PLEIN = 6                                 # au-delà, rangées compactes (7 fils au 29/11)
PAS_LIGNE_COURANTE = 30                               # entre les deux lignes de la réplique en cours

# Couleurs de la maquette (variables CSS .t-A).
FOND, TEXTE, DOUX, FAIT = "#0f0c0d", "#f4ede2", "#a3978d", "#5d544f"
FILET, ENTETE_FOND = "#2e2526", "#171213"
AMBRE, AMBRE_TEXTE = "#fb8b24", "#160c00"
GO, GO_FOND, GO_TEXTE, GO_BTN_TEXTE = "#46d17f", "#12301f", "#8df0b4", "#05140a"
STOP, ATTENTE_FOND = "#d81f26", "#2a2021"
LIAISON_FOND = "#4a1014"      # pied sans liaison : sombre, pour que le bouton STOP rouge ressorte
BTN_FOND, BTN_BORD = "#1c1617", "#3a2f30"
CUR_FOND = ("#3a0c15", "#24090f")
CUR_TEXTE, CUR_N = "#fff6e8", AMBRE
APPEL_FOND = "#111a14"
SIM_FOND, SIM_TEXTE = "#35b6ff", "#04121c"      # un bleu qui ne sert à rien d'autre : ni alerte, ni Go
MANUEL_TEXTE = "#1a1200"      # le pied « Manuel » (manche armé) : fond ambre
# T56 : le bouton STOP du pied, (fond, texte) selon vue["stop_bouton"] ; "rouge" = celui d'avant T56.
STOP_BOUTON = {"rouge": (STOP, "#ffffff"), "eteint": (BTN_FOND, STOP), "gris": (FAIT, TEXTE)}

POLICES = pathlib.Path(__file__).resolve().parent / "polices"


# ======================================================================== géométrie (stdlib)
def _compact(n_rangees):
    """Hauteur et police des rangées d'une liste de `n` entrées + « Retour » : pleine hauteur jusqu'à
    6 rangées, sinon la hauteur qui les fait toutes tenir dans le corps (7 fils = 8 rangées)."""
    if n_rangees <= RANGEES_MAX_PLEIN:
        return RANGEE_H, RANGEE_PAS, 19
    pas = (CORPS_Y1 - CORPS_Y0 - 12) // n_rangees
    return pas - 2, pas, 16


def _rangees(n_entrees, avec_retour=True):
    """[(y0, y1)] des rangées d'une liste (padding haut 6) : les entrées, puis « Retour »."""
    total = n_entrees + (1 if avec_retour else 0)
    h, pas, _ = _compact(total)
    return [(CORPS_Y0 + 6 + i * pas, CORPS_Y0 + 6 + i * pas + h) for i in range(total)]


def _tuiles():
    """Six tuiles en 3 x 2 (padding 8 / 10, écart 8)."""
    w = (LARGEUR - 20 - 16) // 3
    h = (CORPS_Y1 - CORPS_Y0 - 16 - 8) // 2
    return [(10 + c * (w + 8), CORPS_Y0 + 8 + r * (h + 8), 10 + c * (w + 8) + w, CORPS_Y0 + 8 + r * (h + 8) + h)
            for r in range(2) for c in range(3)]


def _jeu_lignes():
    """Les cinq lignes du fil (la faite, la courante, trois à venir) : (y0, y1) ; 220 px centrés."""
    hauteurs = (34, 76, 34, 34, 34)
    y = CORPS_Y0 + (CORPS_Y1 - CORPS_Y0 - (sum(hauteurs) + 2 * 4)) // 2
    out = []
    for h in hauteurs:
        out.append((y, y + h))
        y += h + 2
    return out


def _jeu_boutons():
    """Envoyer, Coupe, ▲, ▼ — la colonne de droite (padding 6 8 6 0, rangées 1fr 54 54, écart 6)."""
    x0, x1, y0, y1 = JEU_COL_X, LARGEUR - 8, CORPS_Y0 + 6, CORPS_Y1 - 6
    coupe = (y1 - 114, y1 - 60)
    haut_bas = (y1 - 54, y1)
    demi = (x1 - x0 - 6) // 2
    return {"envoyer": (x0, y0, x1, coupe[0] - 6), "coupe": (x0, coupe[0], x1, coupe[1]),
            "haut": (x0, haut_bas[0], x0 + demi, haut_bas[1]), "bas": (x1 - demi, haut_bas[0], x1, haut_bas[1])}


def _appel():
    return (194, CORPS_Y0 + 12, LARGEUR - 12, CORPS_Y1 - 12)


def _armer():
    """Dans la colonne de gauche (centrée sur 165, comme les axes de l'écran conduite) : jamais sous
    « Lâcher » (x >= JEU_COL_X), sinon un second contact sur Lâcher réarmerait (relecture de L4b)."""
    return (35, CORPS_Y0 + 34, 295, CORPS_Y0 + 144)


def _lacher():
    """« Lâcher », la colonne de droite de l'écran conduite (150 px, padding 6 8 6 0)."""
    return (JEU_COL_X, CORPS_Y0 + 6, LARGEUR - 8, CORPS_Y1 - 6)


def _confirmation():
    """« Retour » et « Éteindre » (170 x 36, écart 12, centrés), EN BAS du corps : sous TOUTES les
    lignes de Réglages (la dernière, « Boutons du gant », finit à y 218), sinon un second contact — ou une rafale sur
    Vitesse ou Luminosité (relecture adverse de c-3) — éteindrait (spec L4 décision 40, leçon de
    Lâcher / Armer). La logique refuse en plus « Éteindre » pendant 1 s après son apparition."""
    y1 = CORPS_Y1 - 6
    return {"retour": (64, y1 - 36, 234, y1), "eteindre": (246, y1 - 36, 416, y1)}


def _cases():
    """« Boutons du gant » (décision 79) : 2 x 5 cases de 226 x 36, les neuf actions puis « Retour » en bas
    à droite ; la bande du bandeau (y 230 à 256) reste libre dessous."""
    return [(x, CORPS_Y0 + 6 + r * 38, x + 226, CORPS_Y0 + 42 + r * 38) for r in range(5) for x in (10, 244)]


def _appui():
    """L'attente d'un bouton : « Aucun » n'est que sous la case « Retour » de la liste, jamais sous une
    action — un second contact sur une action la laisserait sans bouton (leçon de Lâcher / Armer)."""
    y0, y1 = CORPS_Y1 - 70, CORPS_Y1 - 6
    return {"retour": (10, y0, 236, y1), "liberer": (244, y0, 470, y1)}


def zones(vue):
    """La table des zones touchables de la vue : [(x0, y0, x1, y1, action, arg)]. Une zone ne
    recouvre jamais une autre ; l'en-tête et le bouton du pied sont communs à tous les écrans."""
    z, x = [], 0
    for onglet, w in zip(ONGLETS, LARGEURS_ONGLETS):
        z.append((x, 0, x + w, ENTETE_H, "onglet", onglet))
        x += w
    bouton = vue["pied"]["bouton"]
    if bouton is not None:
        z.append((LARGEUR - BOUTON_PIED_L, CORPS_Y1, LARGEUR, HAUTEUR, bouton, None))
    ecran, corps = vue["ecran"], vue["corps"]
    if ecran == "jeu":
        for i, (y0, y1) in enumerate(_jeu_lignes()):
            ligne = corps["lignes"][i]
            if ligne is not None and ligne["i"] is not None:
                z.append((LISTE_X0, y0, JEU_COL_X - 8, y1, "envoyer" if i == 1 else "choisir",
                          None if i == 1 else ligne["i"]))
        b = _jeu_boutons()
        z += [b[k] + (k, None) for k in ("envoyer", "coupe", "haut", "bas")]
    elif ecran == "pret":
        z.append(_appel() + ("go", None))
    elif ecran == "ordres":
        z += [t + ("choisir", i) for i, t in enumerate(_tuiles())]
    elif ecran in ("cibles", "fils"):
        for i, (y0, y1) in enumerate(_rangees(len(corps["lignes"]))):
            retour = i == len(corps["lignes"])
            z.append((LISTE_X0, y0, LISTE_X1, y1, "retour" if retour else "choisir", None if retour else i))
    elif ecran == "reglages":
        for i, (y0, y1) in enumerate(_rangees(len(corps["lignes"]), avec_retour=False)):
            z.append((LISTE_X0, y0, LISTE_X1, y1, "choisir", i))
    elif ecran == "eteindre":
        z += [r + (action, None) for action, r in _confirmation().items()]
    elif ecran == "boutons":
        *cases, retour = _cases()
        z += [r + ("reassigner", ligne["action"]) for r, ligne in zip(cases, corps["lignes"])]
        z.append(retour + ("retour", None))
    elif ecran == "appui":
        z += [r + (action, None) for action, r in _appui().items() if corps[action]]
    elif ecran == "armer":
        z.append(_armer() + ("armer", None))
    elif ecran == "conduite":
        z.append(_lacher() + ("lacher", None))
    return z


def dans_le_pied(x, y):
    """La bande du pied, toute sa largeur : écran pas `ok`, un contact ici envoie STOP (décision 72)."""
    return 0 <= x < LARGEUR and CORPS_Y1 <= y < HAUTEUR


def zone_touchee(vue, x, y):
    """(action, arg) de la zone sous (x, y), ou None."""
    for x0, y0, x1, y1, action, arg in zones(vue):
        if x0 <= x < x1 and y0 <= y < y1:
            return action, arg
    return None


# ======================================================================== dessin (Pillow)
_CACHE_POLICES = {}


def _police(famille, taille, graisse, largeur=100):
    """Ubuntu Sans (axes largeur, graisse) ou Ubuntu Sans Mono (axe graisse) ; mis en cache."""
    cle = (famille, taille, graisse, largeur)
    if cle not in _CACHE_POLICES:
        from PIL import ImageFont
        fichier = POLICES / ("UbuntuSans.ttf" if famille == "sans" else "UbuntuSansMono.ttf")
        police = ImageFont.truetype(str(fichier), taille, layout_engine=ImageFont.Layout.BASIC)
        police.set_variation_by_axes([largeur, graisse] if famille == "sans" else [graisse])
        _CACHE_POLICES[cle] = police
    return _CACHE_POLICES[cle]


def _condensee(taille, graisse=800):
    return _police("sans", taille, graisse, 75)


def _mel(couleur, fond, part):
    """`couleur` fondue vers `fond` à `part` (0 à 1) : l'opacité .32 des tuiles refusées."""
    def c(h):
        return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(round(f + (a - f) * part) for a, f in zip(c(couleur), c(fond)))


def _tronque(texte, police, largeur):
    if police.getlength(texte) <= largeur:
        return texte
    while texte and police.getlength(texte + "…") > largeur:
        texte = texte[:-1]
    return texte + "…"


def _lignes(texte, police, largeur, n=2):
    """`texte` en `n` lignes au plus, retour à la ligne au mot ; ce qui dépasse la dernière ligne
    (ou un mot plus large qu'une ligne) finit en « … »."""
    mots, lignes = texte.split(), []
    while mots and len(lignes) < n - 1:
        ligne = mots.pop(0)
        while mots and police.getlength(ligne + " " + mots[0]) <= largeur:
            ligne += " " + mots.pop(0)
        lignes.append(ligne)
    if mots:
        lignes.append(" ".join(mots))
    return [_tronque(ligne, police, largeur) for ligne in lignes]


def _texte(d, x, y, texte, police, couleur, ancre="lm", largeur=None):
    if largeur is not None:
        texte = _tronque(texte, police, largeur)
    d.text((x, y), texte, font=police, fill=couleur, anchor=ancre)


def _degrade(img, rect, c1, c2):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = rect
    n = max(1, x1 - x0 - 1)
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    for k in range(x1 - x0):
        d.line([(x0 + k, y0), (x0 + k, y1 - 1)], fill=tuple(round(p + (q - p) * k / n) for p, q in zip(a, b)))


def _pointille(d, rect, couleur):
    """Bordure en pointillés de 2 px (le « .appel » de la maquette)."""
    x0, y0, x1, y1 = rect
    for x in range(x0, x1, 8):
        for y in (y0, y1 - 2):
            d.rectangle([x, y, min(x + 4, x1 - 1), y + 1], fill=couleur)
    for y in range(y0, y1, 8):
        for x in (x0, x1 - 2):
            d.rectangle([x, y, x + 1, min(y + 4, y1 - 1)], fill=couleur)


def _icone(d, nom, cx, cy, couleur, t=8):
    """Une icône tracée (la police n'a ni ■ ni ▶ ni ▲ ni ▼) : demi-côté `t`, centrée en (cx, cy)."""
    formes = {"carre": [(cx - t, cy - t), (cx + t, cy - t), (cx + t, cy + t), (cx - t, cy + t)],
              "droite": [(cx - t, cy - t - 2), (cx + t + 2, cy), (cx - t, cy + t + 2)],
              "gauche": [(cx + t, cy - t), (cx - t, cy), (cx + t, cy + t)],
              "haut": [(cx - t - 2, cy + t), (cx, cy - t), (cx + t + 2, cy + t)],
              "bas": [(cx - t - 2, cy - t), (cx, cy + t), (cx + t + 2, cy - t)]}
    d.polygon(formes[nom], fill=couleur)


def _bouton(d, rect, fond, bord, rayon=4):
    d.rounded_rectangle([rect[0], rect[1], rect[2] - 1, rect[3] - 1], radius=rayon, fill=fond, outline=bord)


def _ligne_courante(img, d, rect, n, label, taille):
    """La ligne courante : dégradé bordeaux, barre ambre à gauche de 5 px, texte clair."""
    _degrade(img, rect, *CUR_FOND)
    d.rectangle([rect[0], rect[1], rect[0] + 4, rect[3] - 1], fill=AMBRE)
    _texte(d, rect[0] + 14, rect[1] + 12, n, _police("mono", 13, 500), CUR_N)
    police, milieu = _police("sans", taille, 800), (rect[1] + rect[3]) // 2
    lignes = _lignes(label, police, rect[2] - rect[0] - 48)        # la réplique tient sur 2 lignes
    for k, ligne in enumerate(lignes):
        _texte(d, rect[0] + 40, milieu + (2 * k - len(lignes) + 1) * PAS_LIGNE_COURANTE // 2, ligne, police, CUR_TEXTE)


def _entete(d, vue):
    d.rectangle([0, 0, LARGEUR - 1, ENTETE_H - 1], fill=ENTETE_FOND)
    d.line([(0, ENTETE_H - 1), (LARGEUR, ENTETE_H - 1)], fill=FILET)
    x = 0
    for onglet, w in zip(ONGLETS, LARGEURS_ONGLETS):
        allume = onglet == vue["onglet"]
        if allume:
            d.rectangle([x, 0, x + w - 1, ENTETE_H - 2], fill=AMBRE)
        _texte(d, x + w // 2, 16, NOMS_ONGLETS[onglet].upper(), _condensee(14), FOND if allume else DOUX, "mm")
        x += w
    if vue["sim"]:
        d.rounded_rectangle(PASTILLE_SIM, radius=4, fill=SIM_FOND)
        x = PASTILLE_SIM[2]
        _texte(d, (PASTILLE_SIM[0] + x) // 2, 17, "SIM", _condensee(24), SIM_TEXTE, "mm")
    _texte(d, LARGEUR - 32, 17, vue["fil"], _police("sans", 15, 500), DOUX, "rm", largeur=LARGEUR - 32 - x - 8)
    d.ellipse([LARGEUR - 22, 11, LARGEUR - 11, 22], fill=GO if vue["lien_ok"] else STOP)


def _pied(d, vue):
    p = vue["pied"]
    fond, texte = {"go": (GO_FOND, GO_TEXTE), "stop": (STOP, "#ffffff"), "liaison": (LIAISON_FOND, "#ffffff"),
                   "attente": (ATTENTE_FOND, TEXTE), "manuel": (AMBRE, MANUEL_TEXTE)}[p["classe"]]
    d.rectangle([0, CORPS_Y1, LARGEUR - 1, HAUTEUR - 1], fill=fond)
    d.line([(0, CORPS_Y1), (LARGEUR, CORPS_Y1)], fill=FILET)
    police = _condensee(24)
    d.text((12, CORPS_Y1 + 30), p["etat"].upper(), font=police, fill=texte, anchor="lm")
    x = 12 + int(police.getlength(p["etat"].upper())) + 12
    fin = LARGEUR - (BOUTON_PIED_L if p["bouton"] else 0) - 12
    _texte(d, x, CORPS_Y1 + 30, p["texte"], _police("sans", 16, 600), texte, largeur=fin - x)
    if p["bouton"]:
        stop = p["bouton"] == "stop"
        fond_b, couleur = STOP_BOUTON[vue["stop_bouton"]] if stop else (GO, GO_BTN_TEXTE)
        d.rectangle([LARGEUR - BOUTON_PIED_L, CORPS_Y1 + 1, LARGEUR - 1, HAUTEUR - 1], fill=fond_b)
        mot = "STOP" if stop else "GO"
        largeur = int(police.getlength(mot))
        x0 = LARGEUR - BOUTON_PIED_L // 2 - (largeur + 26) // 2
        _icone(d, "carre" if stop else "droite", x0 + 8, CORPS_Y1 + 30, couleur, 7)
        d.text((x0 + 26, CORPS_Y1 + 30), mot, font=police, fill=couleur, anchor="lm")


def _flash(d, vue, droite, y1=CORPS_Y1 - 6):
    if vue["flash"]:
        d.rounded_rectangle([10, y1 - 26, droite, y1], radius=4, fill=AMBRE)
        _texte(d, 20, y1 - 13, vue["flash"], _police("sans", 15, 700), AMBRE_TEXTE, largeur=droite - 30)


def _corps_jeu(img, d, vue):
    c = vue["corps"]
    rangees = _jeu_lignes()
    for i, (ligne, (y0, y1)) in enumerate(zip(c["lignes"], rangees)):
        if ligne is None:
            continue
        if i == 1:
            _ligne_courante(img, d, (LISTE_X0, y0, JEU_COL_X - 8, y1), ligne["n"], ligne["label"], 27)
            continue
        couleur = FAIT if i == 0 else TEXTE
        _texte(d, LISTE_X0 + 8, (y0 + y1) // 2, ligne["n"], _police("mono", 13, 500), FAIT if i == 0 else DOUX)
        _texte(d, LISTE_X0 + 38, (y0 + y1) // 2, ligne["label"], _police("sans", 19, 600), couleur,
               largeur=JEU_COL_X - 8 - LISTE_X0 - 42)
    b = _jeu_boutons()
    _bouton(d, b["envoyer"], AMBRE, AMBRE, 4)
    cx = (b["envoyer"][0] + b["envoyer"][2]) // 2
    _texte(d, cx, b["envoyer"][1] + 40, "ENVOYER", _condensee(25), AMBRE_TEXTE, "mm")
    _texte(d, cx, b["envoyer"][1] + 64, "ou SUIVANT au gant", _police("sans", 12, 500), _mel(AMBRE_TEXTE, AMBRE, .75), "mm")
    for cle in ("coupe", "haut", "bas"):
        r = b[cle]
        _bouton(d, r, BTN_FOND, BTN_BORD)
        centre = ((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)
        if cle == "coupe":
            _texte(d, centre[0], centre[1], "COUPE", _condensee(21), TEXTE, "mm")
        else:
            _icone(d, cle, centre[0], centre[1], TEXTE, 9)
    _flash(d, vue, JEU_COL_X - 10)


def _coche(d, x, y, bon):
    """✔ vert ou ✘ rouge, tracés (la police n'a pas ces signes)."""
    if bon:
        d.line([(x, y), (x + 5, y + 6), (x + 14, y - 8)], fill=GO, width=3)
    else:
        d.line([(x, y - 7), (x + 12, y + 7)], fill=STOP, width=3)
        d.line([(x, y + 7), (x + 12, y - 7)], fill=STOP, width=3)


def _corps_pret(img, d, vue):
    c = vue["corps"]
    for i, (nom, bon) in enumerate(c["coches"]):
        y = CORPS_Y0 + 14 + 14 + i * 33
        _coche(d, 18, y, bon)
        _texte(d, 44, y, nom, _police("sans", 19, 600), TEXTE if bon else DOUX)
    r = _appel()
    d.rectangle([r[0], r[1], r[2] - 1, r[3] - 1], fill=APPEL_FOND)
    _pointille(d, r, GO)
    cx = (r[0] + r[2]) // 2
    _texte(d, cx, r[1] + 70, c["titre"], _condensee(68), GO, "mm")
    _texte(d, cx, r[1] + 126, c["ligne"], _police("sans", 19, 600), TEXTE, "mm")
    _texte(d, cx, r[1] + 152, c["aide"], _police("sans", 12, 500), DOUX, "mm")
    _flash(d, vue, LARGEUR - 10)        # l'écran du démarrage : c'est là que la table refusée se dit


def _corps_ordres(img, d, vue):
    c = vue["corps"]
    for tuile, (x0, y0, x1, y1) in zip(c["tuiles"], _tuiles()):
        grise = tuile["grise"]
        fond, bord, texte, doux = BTN_FOND, BTN_BORD, TEXTE, DOUX
        if grise:
            fond, bord, texte, doux = (_mel(v, FOND, .32) for v in (fond, bord, texte, doux))
        _bouton(d, (x0, y0, x1, y1), fond, bord)
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        dy = 9 if tuile["sous"] else 0
        _texte(d, cx, cy - dy, tuile["label"].upper(), _condensee(22), texte, "mm", largeur=x1 - x0 - 8)
        if tuile["sous"]:
            _texte(d, cx, cy + 16, tuile["sous"], _police("sans", 12, 500), doux, "mm", largeur=x1 - x0 - 8)
    if c["mention"]:
        _texte(d, LARGEUR // 2, CORPS_Y1 - 14, c["mention"], _police("sans", 14, 600), DOUX, "mm")
    _flash(d, vue, LARGEUR - 10)


def _corps_liste(img, d, vue):
    lignes = vue["corps"]["lignes"]
    rangees = _rangees(len(lignes))
    _, _, taille = _compact(len(rangees))
    for ligne, (y0, y1) in zip(lignes, rangees):
        rect = (LISTE_X0, y0, LISTE_X1, y1)
        cy = (y0 + y1) // 2
        if ligne.get("cur"):
            _degrade(img, rect, *CUR_FOND)
            d.rectangle([rect[0], y0, rect[0] + 4, y1 - 1], fill=AMBRE)
        _texte(d, LISTE_X0 + 10, cy, ligne["label"], _police("sans", taille, 600),
               CUR_TEXTE if ligne.get("cur") else (STOP if ligne.get("danger") else TEXTE), largeur=250)
        if ligne.get("val"):
            _texte(d, LISTE_X1 - 10, cy, ligne["val"], _police("mono", 17, 600),
                   AMBRE if ligne.get("cur") else DOUX, "rm", largeur=180)
    y0, y1 = rangees[len(lignes)] if len(rangees) > len(lignes) else (0, 0)
    if y1:
        _icone(d, "gauche", LISTE_X0 + 18, (y0 + y1) // 2, DOUX, 5)
        _texte(d, LISTE_X0 + 34, (y0 + y1) // 2, "Retour", _police("sans", taille, 600), DOUX)
    _flash(d, vue, LARGEUR - 10)


def _corps_reglages(img, d, vue):
    rangees = _rangees(len(vue["corps"]["lignes"]), avec_retour=False)
    for ligne, (y0, y1) in zip(vue["corps"]["lignes"], rangees):
        cy = (y0 + y1) // 2
        _texte(d, LISTE_X0 + 10, cy, ligne["label"], _police("sans", 19, 600),
               STOP if ligne.get("danger") else TEXTE)
        _texte(d, LISTE_X1 - 10, cy, ligne["val"], _police("mono", 17, 600), DOUX, "rm", largeur=200)
    _flash(d, vue, LARGEUR - 10)


def _corps_eteindre(img, d, vue):
    """La question et l'aide en haut, le bandeau sous elles, les deux boutons en bas ; « Éteindre »
    bordé de rouge."""
    c = vue["corps"]
    _texte(d, LARGEUR // 2, CORPS_Y0 + 26, c["question"], _police("sans", 21, 700), TEXTE, "mm")
    _texte(d, LARGEUR // 2, CORPS_Y0 + 56, c["aide"], _police("sans", 14, 500), DOUX, "mm")
    for cle, r in _confirmation().items():
        _bouton(d, r, BTN_FOND, STOP if cle == "eteindre" else BTN_BORD)
        _texte(d, (r[0] + r[2]) // 2, (r[1] + r[3]) // 2, c[cle].upper(), _condensee(25),
               STOP if cle == "eteindre" else TEXTE, "mm")
    _flash(d, vue, LARGEUR - 10, CORPS_Y0 + 100)       # au-dessus des boutons, qu'il ne cache pas


def _corps_boutons(img, d, vue):
    """Chaque action, et dessous son bouton du gant ; l'aide laisse sa place au bandeau."""
    *cases, retour = _cases()
    for ligne, r in zip(vue["corps"]["lignes"], cases):
        _bouton(d, r, BTN_FOND, BTN_BORD)
        _texte(d, r[0] + 10, r[1] + 11, ligne["label"], _police("sans", 16, 700), TEXTE, largeur=206)
        _texte(d, r[0] + 10, r[1] + 26, ligne["val"], _police("sans", 13, 500),
               AMBRE if ligne["prise"] else DOUX, largeur=206)
    _icone(d, "gauche", retour[0] + 18, (retour[1] + retour[3]) // 2, DOUX, 5)
    _texte(d, retour[0] + 34, (retour[1] + retour[3]) // 2, "Retour", _police("sans", 19, 600), DOUX)
    if not vue["flash"]:
        _texte(d, LARGEUR // 2, CORPS_Y1 - 19, vue["corps"]["aide"], _police("sans", 13, 500), DOUX, "mm")
    _flash(d, vue, LARGEUR - 10)


def _corps_appui(img, d, vue):
    c = vue["corps"]
    _texte(d, LARGEUR // 2, CORPS_Y0 + 28, c["action"].upper(), _condensee(34), AMBRE, "mm")
    _texte(d, LARGEUR // 2, CORPS_Y0 + 66, c["consigne"], _police("sans", 21, 700), TEXTE, "mm")
    _texte(d, LARGEUR // 2, CORPS_Y0 + 96, c["aide"], _police("sans", 14, 500), DOUX, "mm")
    for cle, r in _appui().items():
        if c[cle]:
            _bouton(d, r, BTN_FOND, BTN_BORD)
            _texte(d, (r[0] + r[2]) // 2, (r[1] + r[3]) // 2, c[cle].upper(), _condensee(25), TEXTE, "mm")
    _flash(d, vue, LARGEUR - 10, CORPS_Y0 + 146)       # au-dessus des boutons, qu'il ne cache pas


def _corps_armer(img, d, vue):
    c = vue["corps"]
    r = _armer()
    _bouton(d, r, BTN_FOND, AMBRE)
    _texte(d, (r[0] + r[2]) // 2, (r[1] + r[3]) // 2, c["bouton"].upper(), _condensee(25), AMBRE, "mm")
    for i, ligne in enumerate(c["textes"]):
        _texte(d, LARGEUR // 2, r[3] + 22 + i * 19, ligne, _police("sans", 14, 500), DOUX, "mm")
    _flash(d, vue, LARGEUR - 10)


def _corps_conduite(img, d, vue):
    """Avance et rotation en %, le manche (cercle de 110 px, point ambre décalé de 0,35 px par %),
    le compte à rebours au centre, « Lâcher » à droite."""
    c = vue["corps"]
    for i, (libelle, v) in enumerate((("AVANCE", c["avance"]), ("ROTATION", c["droite"]))):
        y = CORPS_Y0 + 30 + i * 78
        _texte(d, 18, y, libelle, _police("sans", 13, 600), DOUX)
        chiffre = ("+" if v >= 0 else "−") + str(abs(v))
        police = _police("mono", 54, 800)
        _texte(d, 18, y + 36, chiffre, police, TEXTE)
        _texte(d, 18 + int(police.getlength(chiffre)) + 4, y + 44, "%", _police("sans", 20, 500), DOUX)
    cx, cy, r = JEU_COL_X - 62, CORPS_Y0 + 88, 55
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ENTETE_FOND, outline=BTN_BORD, width=2)
    d.line([(cx, cy - r + 10), (cx, cy + r - 10)], fill=BTN_BORD)
    d.line([(cx - r + 10, cy), (cx + r - 10, cy)], fill=BTN_BORD)
    px, py = cx + round(c["droite"] * 0.35), cy - round(c["avance"] * 0.35)
    d.ellipse([px - 17, py - 17, px + 17, py + 17], fill=AMBRE)
    if c["compte"]:
        _texte(d, 18, CORPS_Y0 + 196, c["compte"], _police("mono", 13, 500), DOUX)
    r = _lacher()
    _bouton(d, r, BTN_FOND, BTN_BORD)
    cx = (r[0] + r[2]) // 2
    _texte(d, cx, (r[1] + r[3]) // 2 - 10, c["bouton"].upper(), _condensee(25), TEXTE, "mm")
    _texte(d, cx, (r[1] + r[3]) // 2 + 18, c["aide"], _police("sans", 12, 500), DOUX, "mm")


_CORPS = {"jeu": _corps_jeu, "pret": _corps_pret, "ordres": _corps_ordres, "cibles": _corps_liste,
          "fils": _corps_liste, "reglages": _corps_reglages, "eteindre": _corps_eteindre,
          "boutons": _corps_boutons, "appui": _corps_appui, "armer": _corps_armer, "conduite": _corps_conduite}


def rendre(vue):
    """La vue dessinée : une image RGB 480 x 320. Fonction PURE : même vue, mêmes pixels."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (LARGEUR, HAUTEUR), FOND)
    d = ImageDraw.Draw(img)
    _entete(d, vue)
    _CORPS[vue["ecran"]](img, d, vue)
    _pied(d, vue)
    return img
