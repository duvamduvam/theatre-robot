"""Capture des écrans de l'ANCIENNE télécommande (SmallGui réel) sous Xvfb 480x320. Aucun ROS :
le nœud est un faux qui note ce qu'on publierait."""
import subprocess, sys, time
sys.argv = ["capture"]
from controller.gui.small_gui import SmallGui
from controller.control_static import PLAYLIST, CONTROL, CONFIG
from dadou_utils_ros.utils_static import MODE, DEFAULT

class FauxNoeud:
    def publish(self, m): print("publierait", m)

g = SmallGui(FauxNoeud())
g.geometry("480x320+0+0")  # sur le Pi : plein écran (largeur < 1000), ici pas de gestionnaire de fenêtres
def photo(nom):
    for _ in range(15):
        g.update(); time.sleep(0.05)
    subprocess.run(["import", "-window", "root", f"/sortie/{nom}.png"], check=True)
    print("capture", nom, g.winfo_width(), g.winfo_height())

photo("1-playlist")
g.main.next(); g.main.next(); photo("1b-playlist-3e")
g.change_window(MODE, None); photo("2-mode-depuis-playlist")
try:
    g.change_window(CONTROL, DEFAULT); photo("3-clavier")
    g.change_window(MODE, None); photo("4-mode-depuis-clavier")
except Exception as e:
    print("ECRAN K EN PANNE :", repr(e)); photo("3-clavier-en-panne")
g.change_window(CONFIG, DEFAULT); photo("5-config")
g.change_window(PLAYLIST, "grandlieu"); photo("6-playlist-grandlieu")
g.show_popup("animation : bug"); photo("7-popup")
