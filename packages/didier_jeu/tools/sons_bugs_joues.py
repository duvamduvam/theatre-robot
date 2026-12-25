#!/usr/bin/env python3
"""Fabrique les sons des bugs joués (lots I0 et B2, étude bugs théâtraux §5) — synthèse, rien d'enregistré.

    python3 sons_bugs_joues.py <dossier>                        # bruits (stdlib seule)
    python3 sons_bugs_joues.py <dossier> --voix <didier.onnx>   # + phrases et bégaiement (Piper)

Les sons vont dans les AUDIOS PRIVÉS (`$DIDIER_MEDIAS_PRIVES/audios/bugs-joues/`, jamais dans le
dépôt public), puis au manifeste (`python3 -m theatre_contrats.donnees manifeste-audios data`) :
voir docs/operations.md § « Audios privés ». La voix de Didier (Piper fr_FR-siwis-medium) vit dans
l'image de la vision, d'où la commande documentée dans packages/didier_jeu/README.md (§ Bugs joués).

Format : WAV mono 16 bits, 22 050 Hz, 3 s au plus — le manifeste ne lit la durée que des wav, et la
garantie « son ≤ 4 s » des bugs joués (theatre_contrats.bugs_joues.SON_MAX_S) se juge sur elle.
Déterministe : mêmes octets à chaque fabrication (aléa à graine fixe, voix sans bruit, aucune date).
Exception : begaiement.wav (22/11), synthétisé avec le bruit de Piper, ne se refait pas à l'octet.
"""
import argparse
import io
import math
import os
import random
import struct
import wave

TAUX = 22_050
AMPLITUDE = 0.6          # marge sous la saturation (la mixette remonte le niveau)
FONDU_S = 0.005          # 5 ms d'attaque et de relâche : pas de claquement
# Tout ce que Didier DIT dans un bug (en plus du « Je suis là. » du bégaiement).
PHRASES = {"coupure-hein.wav": "Hein ?",
           "mise-a-jour-phrase.wav": "Mise à jour, trois sur quarante-sept."}


def _enveloppe(i, n, fondu=int(FONDU_S * TAUX)):
    return min(1.0, i / fondu if fondu else 1.0, (n - 1 - i) / fondu if fondu else 1.0)


def bip(freq, duree_s, volume=1.0):
    n = int(duree_s * TAUX)
    return [volume * _enveloppe(i, n) * math.sin(2 * math.pi * freq * i / TAUX) for i in range(n)]


def silence(duree_s):
    return [0.0] * int(duree_s * TAUX)


def cloche(freq, duree_s, volume=1.0):
    """Note de cloche douce : fondamentale + octave, décroissance exponentielle."""
    n = int(duree_s * TAUX)
    return [volume * _enveloppe(i, n) * math.exp(-3.0 * i / n)
            * (0.75 * math.sin(2 * math.pi * freq * i / TAUX) + 0.25 * math.sin(4 * math.pi * freq * i / TAUX))
            for i in range(n)]


def balayage(f0, f1, duree_s, volume=1.0):
    """Montée de fréquence (ronflement de mise sous tension), phase continue."""
    n = int(duree_s * TAUX)
    echantillons, phase = [], 0.0
    for i in range(n):
        f = f0 + (f1 - f0) * i / n
        phase += 2 * math.pi * f / TAUX
        echantillons.append(volume * _enveloppe(i, n) * (i / n) * (0.7 * math.sin(phase) + 0.3 * math.sin(3 * phase)))
    return echantillons


def mixer(*pistes):
    n = max(len(p) for p in pistes)
    return [sum(p[i] for p in pistes if i < len(p)) for i in range(n)]


def bruit(duree_s, graine, volume=1.0):
    """Bruit blanc à graine fixe (mêmes octets à chaque fabrication)."""
    n = int(duree_s * TAUX)
    alea = random.Random(graine)
    return [volume * _enveloppe(i, n) * (2.0 * alea.random() - 1.0) for i in range(n)]


def glissando(f0, f1, duree_s, volume=1.0):
    """Sifflement qui glisse de f0 à f1, phase continue, amplitude constante."""
    n = int(duree_s * TAUX)
    echantillons, phase = [], 0.0
    for i in range(n):
        phase += 2 * math.pi * (f0 + (f1 - f0) * i / n) / TAUX
        echantillons.append(volume * _enveloppe(i, n) * math.sin(phase))
    return echantillons


def bzzt():
    """Coup de court-jus : dent de scie grave hachée (0,25 s)."""
    n = int(0.25 * TAUX)
    return [_enveloppe(i, n) * (2.0 * ((i * 110.0 / TAUX) % 1.0) - 1.0) * (1.0 if (i * 45 // TAUX) % 2 == 0 else 0.3)
            for i in range(n)]


def sifflement():
    """Coupure : le courant qui tombe (1,6 s)."""
    return glissando(1400, 90, 1.6, volume=0.8)


def crepitement():
    """Court-circuit : trois salves de claquements (2,9 s)."""
    sons = []
    for salve in range(3):
        for k in range(14):
            sons += bruit(0.012, 100 * salve + k) + silence(0.018 + 0.009 * ((k * 7 + salve) % 5))
        if salve < 2:
            sons += silence(0.3)
    return sons


def crans():
    """Mise à jour : un bip par cran, sept crans à 0,4 s (2,5 s)."""
    sons = []
    for k in range(7):
        sons += bip(880 + 60 * k, 0.08) + silence(0.32 if k < 6 else 0.02)
    return sons


def tension():
    """Faux redémarrage : mise sous tension qui monte, puis accord de démarrage (2,9 s)."""
    monte = balayage(70, 420, 1.0, volume=0.8)
    accord = []
    for k, f in enumerate((523.25, 659.25, 783.99, 1046.5)):     # do mi sol do
        accord = mixer(accord, silence(0.1 * k) + cloche(f, 1.5, volume=0.35))
    return monte + silence(0.1) + accord


def bip_organe():
    """Faux redémarrage : un bip par organe essayé (0,15 s)."""
    return bip(1200, 0.15)


def grincement():
    """Tête figée : un engrenage qui force (2,5 s)."""
    n = int(2.5 * TAUX)
    sons, phase = [], 0.0
    for i in range(n):
        t = i / TAUX
        phase += 2 * math.pi * (310 + 90 * math.sin(2 * math.pi * 2.3 * t)) / TAUX
        stries = 0.35 + 0.65 * ((t * 38) % 1.0)
        sons.append(0.6 * _enveloppe(i, n) * stries * (math.sin(phase) + 0.5 * math.sin(2.7 * phase)))
    return sons


def clac():
    """Tête figée : elle se décoince (0,12 s)."""
    n = int(0.12 * TAUX)
    return [v * math.exp(-9.0 * i / n) for i, v in enumerate(bruit(0.12, 7))]


def clonk():
    """Bras en grève : la pale qui retombe contre le buste (0,5 s)."""
    n = int(0.5 * TAUX)
    return [_enveloppe(i, n) * math.exp(-8.0 * i / n)
            * (math.sin(2 * math.pi * 140 * i / TAUX) + 0.5 * math.sin(2 * math.pi * 367 * i / TAUX))
            for i in range(n)]


def soupir():
    """Bras en grève : souffle qui retombe (1,4 s)."""
    brut = bruit(1.4, 11)
    n, doux, sons = len(brut), 0.0, []
    for i, v in enumerate(brut):
        ouverture = 0.25 - 0.21 * i / n          # passe-bas qui se ferme : le souffle s'assombrit
        doux += ouverture * (v - doux)
        sons.append(doux * math.sin(math.pi * i / n) ** 2)
    return sons


def _pcm_vers_flottants(pcm):
    n = len(pcm) // 2
    return [v / 32768.0 for v in struct.unpack("<{}h".format(n), pcm[:2 * n])]


def _reechantillonner(echantillons, taux_source):
    if taux_source == TAUX:
        return echantillons
    n = int(len(echantillons) * TAUX / taux_source)
    return [echantillons[min(len(echantillons) - 1, int(i * taux_source / TAUX))] for i in range(n)]


def _syllabe(echantillons, duree_s=0.26, seuil=0.04):
    """La première syllabe : depuis la première attaque au-dessus du seuil, duree_s."""
    debut = next((i for i, v in enumerate(echantillons) if abs(v) > seuil), 0)
    morceau = echantillons[debut:debut + int(duree_s * TAUX)]
    return [v * _enveloppe(i, len(morceau)) for i, v in enumerate(morceau)]


def _diseur(chemin_voix, reglages=None):
    """dire(texte) -> échantillons à TAUX, par la voix de Didier."""
    from piper import PiperVoice   # image vision seulement
    voix = PiperVoice.load(chemin_voix)

    def dire(texte):
        tampon = io.BytesIO()
        with wave.open(tampon, "wb") as w:
            voix.synthesize_wav(texte, w, syn_config=reglages)
        tampon.seek(0)
        with wave.open(tampon, "rb") as r:
            taux, pcm = r.getframerate(), r.readframes(r.getnframes())
        return _reechantillonner(_pcm_vers_flottants(pcm), taux)

    return dire


def phrase_nette(chemin_voix, texte):
    """Une phrase de Didier, sans le bruit de synthèse (mêmes octets à chaque fois)."""
    from piper import SynthesisConfig
    dire = _diseur(chemin_voix, SynthesisConfig(noise_scale=0.0, noise_w_scale=0.0))
    return dire(texte)


def begaiement(chemin_voix):
    """La voix de Didier bute sur « je » quatre fois, puis repart (≈ 2,2 s)."""
    dire = _diseur(chemin_voix)
    phrase = dire("Je suis là.")
    # « Je » dit SEUL : dans la phrase, la voyelle est trop courte pour être reconnue en boucle
    # (vérifié par transcription, 22/11).
    je = _syllabe(dire("Je"))
    sons = []
    for k in range(4):
        sons += je + silence(0.03 + 0.02 * k)     # coupure de plus en plus longue : ça cale
    # La phrase entière, normalisée à l'amplitude des bips.
    crete = max(1e-6, max(abs(v) for v in phrase))
    return [v / crete for v in sons + phrase]


def ecrire_wav(chemin, echantillons):
    crete = max(1e-6, max(abs(v) for v in echantillons))
    echelle = AMPLITUDE * 32767 / max(1.0, crete)
    donnees = struct.pack("<{}h".format(len(echantillons)),
                          *(int(max(-32767, min(32767, round(v * echelle)))) for v in echantillons))
    with wave.open(chemin, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAUX)
        w.writeframes(donnees)
    return len(echantillons) / TAUX


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dossier")
    parser.add_argument("--voix", help="modèle Piper de Didier (.onnx, son .json à côté)")
    args = parser.parse_args()
    os.makedirs(args.dossier, exist_ok=True)
    # Les « -2 » : audio_node ignore un son redemandé moins de 2 s après lui-même (anti-rebond).
    sons = {"tic-bzzt.wav": bzzt, "tic-bzzt-2.wav": bzzt, "coupure-sifflement.wav": sifflement,
            "court-circuit-crepitement.wav": crepitement, "mise-a-jour-crans.wav": crans,
            "redemarrage-tension.wav": tension, "redemarrage-bip.wav": bip_organe,
            "redemarrage-bip-2.wav": bip_organe,
            "tete-figee-grincement.wav": grincement, "tete-figee-clac.wav": clac,
            "bras-clonk.wav": clonk, "bras-soupir.wav": soupir}
    if args.voix:
        sons["begaiement.wav"] = lambda: begaiement(args.voix)
        for nom, texte in PHRASES.items():
            sons[nom] = lambda texte=texte: phrase_nette(args.voix, texte)
    for nom, fabrique in sons.items():
        duree = ecrire_wav(os.path.join(args.dossier, nom), fabrique())
        print("{} : {:.2f} s".format(nom, duree))


if __name__ == "__main__":
    main()
