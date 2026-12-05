from os.path import exists

import filetype


class Misc:

    @staticmethod
    def is_audio(file: str):
        if not exists(file):
            return
        kind = filetype.guess(file)
        if kind is None:
            print('Cannot guess file type!')
            return False
        else:
            return 'audio' in kind.mime

    @staticmethod
    def is_raspberrypi():
        try:
            # Tente de lire le fichier qui contient le modèle de l'appareil
            with open('/proc/device-tree/model', 'r') as file:
                model_info = file.read()
            # Recherche la chaîne de caractères "Raspberry Pi" dans le contenu
            return 'Raspberry Pi' in model_info
        except FileNotFoundError:
            # Le fichier n'existe pas, donc probablement pas un Raspberry Pi
            return False

    @staticmethod
    def mapping(v, in_min: int, in_max: int, out_min: int, out_max: int):
        # Check that the value is at least in_min
        if v < in_min:
            v = in_min
        # Check that the value is at most in_max
        if v > in_max:
            v = in_max
        return (v - in_min) * (out_max - out_min) // (in_max - in_min) + out_min

    @staticmethod
    def percentage(value, min_value, max_value):
        return ((value - min_value)/(max_value-min_value))*100
