"""Filtre Ansible `calculer_cmdline` : la ligne neuve de /boot/firmware/cmdline.txt (L4d-1c c-0, D40,
spec L4 décision 61) — la logique de la tâche « Compute the new kernel command line » du rôle
config-hote, PURE (stdlib, ni Ansible ni Pi), gravée par didier_core/test/unit/test_cmdline_txt.py
sur les neuf cas de la revue 4 §1.

  {{ cmdline_lu.content | b64decode | calculer_cmdline(cmdline_txt) }}

Un cmdline.txt cassé = un Pi qui ne démarre plus : tout ce qui n'est pas compris est REFUSÉ
(ValueError : Ansible arrête le jeu sur cette tâche, rien n'est écrit).
- Une option de `cmdline_txt` est UN mot `clé=valeur` : une option sans `=` (`quiet`) ne se
  reconnaîtrait jamais sur le Pi et serait ajoutée à chaque déploiement ; une entrée à deux mots
  en cache une.
- Chaque option REMPLACE sur le Pi celles de même préfixe : jusqu'au premier « : » s'il y en a un
  (`video=HDMI-A-1:` — une option par connecteur), sinon jusqu'au « = » (`console=` les retire
  toutes, série comprise). Rejouer ne duplique rien, changer de valeur remplace.
- Une option retirée de la liste, ou dont le connecteur change, RESTE sur le Pi : limite écrite
  dans docs/operations.md (la retirer demanderait de marquer les options posées).
- La ligne neuve garde `root=` avec une valeur ; le fichier du Pi tient sur une ligne (la suite
  d'un fichier de deux lignes deviendrait active si on les fusionnait).
"""
import re

OPTION = re.compile(r"[^\s=]+=\S*")
RACINE = re.compile(r"(^| )root=\S")


def prefixe(option):
    """`video=HDMI-A-1:720x480@60` -> `video=HDMI-A-1:` ; `console=tty3` -> `console=`."""
    return option.split(":")[0] + ":" if ":" in option else option.split("=")[0] + "="


def calculer_cmdline(contenu, options):
    """`contenu` : cmdline.txt lu sur le Pi ; `options` : `cmdline_txt` de la machine."""
    for option in options:
        if not OPTION.fullmatch(option):
            raise ValueError(f"cmdline_txt : « {option} » n'est pas UNE option clé=valeur : rien d'écrit.")
    if len([ligne for ligne in contenu.splitlines() if ligne.strip()]) > 1:
        raise ValueError("cmdline.txt du Pi sur plusieurs lignes : rien d'écrit, à remettre sur une ligne à la main.")
    retires = tuple(prefixe(option) for option in options)
    ligne = " ".join([mot for mot in contenu.split() if not mot.startswith(retires)] + list(options))
    if not RACINE.search(ligne):
        raise ValueError(f"cmdline.txt calculé sans root= valué ({ligne}) : rien d'écrit, le Pi ne démarrerait plus.")
    return ligne


class FilterModule:
    def filters(self):
        return {"calculer_cmdline": calculer_cmdline}
