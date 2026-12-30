"""`designate` reçu par person_tracker (T241) : le vrai rappel et le vrai TargetPicker, rclpy et cv2 factices.

Un passant à l'azimut 0, David à +0,25 et une grosse boîte à -0,6 : l'azimut rendu dit quelle règle a choisi.
"""
import sys
import types
from collections import namedtuple
from pathlib import Path

import pytest

from didier_vision.tracking.target_picker import TargetPicker

FACTICES = Path(__file__).resolve().parents[4] / "tests" / "factices"
Det = namedtuple("Det", "x1 y1 x2 y2 score")
IMAGE = [Det(45, 40, 55, 60, 0.9), Det(57.5, 40, 67.5, 60, 0.9), Det(5, 0, 35, 100, 0.9)]
PASSANT, DAVID, GROSSE = 0.0, 0.25, -0.6


@pytest.fixture
def vision(monkeypatch):
    monkeypatch.syspath_prepend(str(FACTICES))
    import rclpy_factice
    banc = rclpy_factice.installer(monkeypatch)
    monkeypatch.setitem(sys.modules, "cv2", types.ModuleType("cv2"))
    noeud_vision = banc.importer("didier_vision.nodes.person_tracker_node").PersonTrackerNode
    journal = rclpy_factice.Journal()
    soi = types.SimpleNamespace(_picker=TargetPicker(), get_logger=lambda: journal, journal=journal)
    soi.recevoir = lambda texte: noeud_vision._on_designate(soi, rclpy_factice.StringTime(msg=texte))
    soi.choisi = lambda: soi._picker.update(IMAGE, 100.0, 100.0).azimuth
    return soi


@pytest.mark.parametrize("texte, azimut", [
    ('{"azimut": 0.25}', DAVID), ('"on"', PASSANT), ("on", PASSANT), ("true", PASSANT), ('"off"', GROSSE)])
def test_ordres_reconnus(vision, texte, azimut):
    vision.recevoir(texte)
    assert vision.choisi() == pytest.approx(azimut)
    assert [severite for severite, _ in vision.journal.lignes] == ["info"]


@pytest.mark.parametrize("texte", [
    "n'importe quoi", "{}", "[0.25]", "0.25", '{"azimut": true}', '{"azimut": "0.25"}', '{"azimut": NaN}',
    '{"azimut": 1.5}', '{"azimut": 0.25, "x": 1}'])
@pytest.mark.parametrize("avant, azimut", [('"off"', GROSSE), ('{"azimut": 0.25}', DAVID)])
def test_message_malforme_un_avertissement_et_rien_ne_change(vision, texte, avant, azimut):
    vision.recevoir(avant)
    vision.recevoir(texte)
    assert [severite for severite, _ in vision.journal.lignes] == ["info", "warning"]
    assert vision.choisi() == pytest.approx(azimut)
