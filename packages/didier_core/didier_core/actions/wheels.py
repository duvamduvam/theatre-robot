"""Les roues : le DERNIER maillon avant le PWM (PCA9685), seul chemin depuis L5-1 (D13).

    twist_mux -> twist_deadman -> cmd_vel -> wheels_node -> Wheels.apply_twist -> PWM

Lot L5-1 : la génération 1 est supprimée — `Wheels.update` (StringTime `wheels` posé directement
sur le PWM, hors twist_mux et hors deadman ROS), son échéance d'animation (`animation_deadline`), le
mixage joystick/inclinomètre et les manœuvres jamais appelées (cercle, ligne droite au 9 DOF). Les
séquences passent par wheels_bridge (didier_drive) -> cmd_vel_anim -> corps sûr -> twist_mux.

Deadman LOCAL (`check_stop`, 400 ms) : l'ultime rempart si toute la chaîne amont se tait. Il compte
sur l'horloge MONOTONE (T18) : sur l'heure système, un recul (NTP) le suspendait pendant toute sa
durée. Aucune distinction sim : ces roues ne tournent qu'avec un PCA9685 (Pi du robot, ou faux
matériel injecté en test) ; en sim, `enabled` est faux et rien ne s'exécute.
"""
import logging
import time

from dadou_utils_ros.misc import Misc
from didier_core.robot_static import I2C_ENABLED, WHEEL_LEFT_PWM, WHEEL_RIGHT_PWM, WHEEL_LEFT_DIR, \
    WHEEL_RIGHT_DIR, DIGITAL_CHANNELS_ENABLED
from didier_drive.diff_drive import DiffDrive
from didier_core.robot_config import MAX_PWM_L, MAX_PWM_R


def maintenant_ms():
    """L'horloge du deadman local : monotone, en ms (T18)."""
    return time.monotonic_ns() // 1_000_000


class Wheels:
    left = 0
    right = 0

    move_time = 0
    MOVE_TIMEOUT = 400
    MIN_PWM = 5000
    MAX_DIR = 65530

    # Cinématique différentielle : mêmes défauts que le wheels_bridge (didier_drive) pour que sim
    # et vrai robot partagent la même conversion Twist -> paire roues.
    WHEEL_SEPARATION = 0.58
    MAX_WHEEL_SPEED = 1.0

    def __init__(self, config, pca9685=None):

        self.config = config

        self.max_pwm_l = MAX_PWM_L
        self.max_pwm_r = MAX_PWM_R

        # Convertisseur Twist -> paire roues (voir apply_twist). Pur (stdlib), créé même si le PWM
        # est désactivé : inoffensif.
        self.cmd_vel_diff_drive = DiffDrive(
            wheel_separation=self.WHEEL_SEPARATION,
            max_wheel_speed=self.MAX_WHEEL_SPEED,
        )

        # Un pca9685 injecté (faux matériel en test, futur hardware_interface
        # ros2_control) court-circuite la détection Raspberry Pi.
        self.enabled = pca9685 is not None or \
            ((self.config[I2C_ENABLED] or self.config[DIGITAL_CHANNELS_ENABLED]) and Misc.is_raspberrypi())
        logging.info("init  {} wheels i2c enabled {}".format(type, Misc.is_raspberrypi()))
        if not self.enabled:
            logging.warning("i2c pwm disabled")
            return

        if pca9685 is None:
            # Les libs Adafruit ne sont importables que sur le Pi.
            import adafruit_pca9685
            import board
            import busio
            try:
                i2c = busio.I2C(board.SCL, board.SDA)
                pca9685 = adafruit_pca9685.PCA9685(i2c)
                pca9685.frequency = 60
            except ValueError:
                logging.error("can't connect to to i2c")
                self.enabled = False
                return

        self.left_pwm = pca9685.channels[self.config[WHEEL_LEFT_PWM]]
        self.right_pwm = pca9685.channels[self.config[WHEEL_RIGHT_PWM]]
        self.dir_left = pca9685.channels[self.config[WHEEL_LEFT_DIR]]
        self.dir_right = pca9685.channels[self.config[WHEEL_RIGHT_DIR]]
        # Le PCA9685 garde sa dernière consigne quand un processus meurt : `move_time` vaut 0, donc le
        # premier check_stop (100 ms) coupe ce qu'un prédécesseur a laissé tourner (T303).

    def duty(self, pct, max_pwm):
        """Pourcent de consigne -> rapport cyclique. Une roue commandée à 0 reçoit 0, pas MIN_PWM
        (L5-1b, T31 : 7,6 % de PWM sur la roue censée rester à l'arrêt pendant que l'autre tourne)."""
        return 0 if pct == 0 else Misc.mapping(abs(pct), 0, 100, self.MIN_PWM, max_pwm)

    def update_cmd(self, left_wheel, right_wheel):
        self.left = left_wheel
        self.right = right_wheel

        # T79 (06/12) : jamais de couple dans l'ancien sens ni de revers dans le nouveau. Une roue
        # qui CHANGE de sens a son PWM mis à 0 d'abord (sinon l'ancien PWM, 100 % par exemple,
        # pousserait un instant dans le nouveau sens), puis les directions, puis les PWM. Sans
        # changement de sens : directions (inchangées) puis PWM.
        # T80 (06/12) : toute OSError (I²C) sur une de ces écritures = état des sorties inconnu :
        # stop() (PWM à 0), et l'erreur remonte comme avant ; move_time n'est pas repoussé.
        try:
            if self.change_de_sens(left_wheel, self.dir_left):
                self.left_pwm.duty_cycle = 0
            if self.change_de_sens(right_wheel, self.dir_right):
                self.right_pwm.duty_cycle = 0
            self.set_direction(left_wheel, self.dir_left)
            self.set_direction(right_wheel, self.dir_right)
            self.left_pwm.duty_cycle = self.duty(left_wheel, self.max_pwm_l)
            self.right_pwm.duty_cycle = self.duty(right_wheel, self.max_pwm_r)
        except OSError:
            self.stop()
            raise

        self.move_time = maintenant_ms()
        logging.info("cmd left {} duty cycle {} direction {} // cmd right {} duty cycle {} direction {}".
                        format(left_wheel, self.left_pwm.duty_cycle, self.dir_left.duty_cycle, right_wheel, self.right_pwm.duty_cycle, self.dir_right.duty_cycle))


    def apply_twist(self, linear_x, angular_z):
        """Consomme un Twist cmd_vel : cinématique différentielle -> paire roues [-1, 1] -> PWM
        (update_cmd attend des pourcents).

        Le deadman check_stop() 400 ms reste ACTIF : c'est le dernier rempart local si toute la
        chaîne ROS amont (twist_mux + twist_deadman) meurt (plus de Twist -> coupure PWM locale).
        """
        if not self.enabled:
            return

        left, right = self.cmd_vel_diff_drive.twist_to_wheels(linear_x, angular_z)
        left_pct = int(left * 100)
        right_pct = int(right * 100)

        # Twist nul -> coupure franche par stop() (une roue à 0 reçoit 0 depuis L5-1b,
        # mais stop() seul écrit « wheels stopped », que lit le protocole caméra).
        # Et UNE seule fois : au repos, le twist_deadman amont inonde /cmd_vel de
        # zéros à 20 Hz — marteler stop() noierait robot.log (constaté au protocole
        # caméra du 2026-07-04 : une ligne "wheels stopped" toutes les 50 ms).
        if left_pct == 0 and right_pct == 0:
            if self.a_couper():
                self.stop()
            return

        self.update_cmd(left_pct, right_pct)

    @staticmethod
    def change_de_sens(cmd_dir, pwm_dir):
        """Vrai si la consigne demande l'autre sens que celui du canal de direction. Lu par le signe
        (non nul = arrière), pas par égalité à MAX_DIR : le PCA9685 relit 65 530 en 65 520 (12 bits)."""
        return (pwm_dir.duty_cycle != 0) != (cmd_dir < 0)

    def set_direction(self, cmd_dir, pwm_dir):
        if cmd_dir >= 0:
            pwm_dir.duty_cycle = 0
        else:
            pwm_dir.duty_cycle = self.MAX_DIR

    def a_couper(self):
        """Vrai si une roue a du PWM, ou si l'I²C ne permet pas de le savoir (T303)."""
        try:
            return self.left_pwm.duty_cycle != 0 or self.right_pwm.duty_cycle != 0
        except OSError:
            return True

    def stop(self):
        """PWM à 0 sur les DEUX roues : l'échec I²C de l'une n'empêche pas de couper l'autre (T303).
        L'erreur remonte après les deux essais ; check_stop retente tous les 100 ms."""
        erreur = None
        for pwm in (self.left_pwm, self.right_pwm):
            try:
                pwm.duty_cycle = 0
            except OSError as e:
                erreur = e
        if erreur is not None:
            raise erreur
        logging.info("wheels stopped")

    def check_stop(self):

        if not self.enabled:
            return

        if not self.a_couper():
            return

        # Strictement plus de 400 ms depuis la dernière consigne posée (comme TimeUtils.is_time).
        if maintenant_ms() - self.move_time > self.MOVE_TIMEOUT:
            self.stop()

    def process(self):

        if not self.enabled:
            return

        self.check_stop()
