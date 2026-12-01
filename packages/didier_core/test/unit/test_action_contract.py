"""Le contrat Action est STRUCTUREL : toute action des nodes doit implémenter
update() et process(). Avant, c'était une convention de nommage silencieuse —
une classe incomplète ne cassait qu'au runtime, sur le robot."""
import unittest

from didier_core.actions.action import Action


class TestContratAction(unittest.TestCase):

    def test_toutes_les_actions_du_systeme_sont_des_actions(self):
        from didier_core.actions.abstract_json_actions import AbstractJsonActions
        from didier_core.actions.servo import Servo
        from didier_core.actions.wheels import Wheels
        from didier_core.sequences.animation_manager import AnimationManager
        for cls in (AbstractJsonActions, Servo, AnimationManager):
            self.assertTrue(issubclass(cls, Action), cls.__name__)
        # L5-1 (D13) : Wheels n'a plus d'update() (le StringTime posé sur le PWM, génération 1) ;
        # elle ne reçoit que des Twist cmd_vel (apply_twist), ce n'est plus une Action.
        self.assertFalse(issubclass(Wheels, Action))

    def test_action_incomplete_ne_s_instancie_pas(self):
        class Incomplete(Action):
            def update(self, msg):
                return msg
            # process() manquant volontairement

        with self.assertRaises(TypeError):
            Incomplete()


if __name__ == "__main__":
    unittest.main()
