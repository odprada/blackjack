"""Tests for screen geometry and scaling."""

from types import SimpleNamespace

import pygame
import pytest

from src.game.gui.config import DESIGN_H, DESIGN_W
from src.game.gui.layout import Layout, choose_scale


def test_layout_scales_every_size_by_the_same_factor() -> None:
    """At scale 1.0 the pixel sizes equal the design sizes."""
    L = Layout(1.0)
    assert (L.width, L.height) == (DESIGN_W, DESIGN_H) == (1440, 800)
    assert L.card_size == (90, 126)
    assert L.window == (1440, 800)
    assert L.center_x == 720
    assert L.button_w == 170 and L.button_h == 58 and L.button_gap == 24


def test_layout_rounds_and_never_goes_below_one_pixel() -> None:
    """Tiny scales clamp to at least 1 px; normal scales round."""
    L = Layout(0.5)
    assert L.card_size == (45, 63)
    assert L.width == 720 and L.height == 400

    tiny = Layout(0.001)
    assert tiny.card_radius >= 1
    assert tiny.shadow_dx >= 1 and tiny.shadow_dy >= 1


def test_hand_positions_single_card_is_centred() -> None:
    """One card is centred on center_x."""
    L = Layout(1.0)
    assert L.hand_positions(1, 720, 900) == [720 - 90 // 2]


def test_hand_positions_uses_default_step_when_room_allows() -> None:
    """Three cards use the standard 72 px step."""
    L = Layout(1.0)
    xs = L.hand_positions(3, 720, 900)
    assert xs == [603, 675, 747]
    assert xs[1] - xs[0] == L.card_step


def test_hand_positions_shrinks_step_to_fit_max_width() -> None:
    """When the row is wider than max_width the step shrinks."""
    L = Layout(1.0)
    xs = L.hand_positions(5, 720, 300)
    step = xs[1] - xs[0]
    assert step == (300 - 90) // 4 == 52
    assert xs[-1] + L.card_w - xs[0] <= 300


def test_hand_positions_step_is_at_least_one() -> None:
    """A pathological max_width still yields a positive step."""
    L = Layout(1.0)
    xs = L.hand_positions(10, 720, 10)
    assert xs[1] - xs[0] == 1


def test_choose_scale_honours_the_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    """BLACKJACK_SCALE wins over display detection."""
    monkeypatch.setenv("BLACKJACK_SCALE", "1.25")
    assert choose_scale() == pytest.approx(1.25)


def test_choose_scale_fits_the_desktop(monkeypatch: pytest.MonkeyPatch) -> None:
    """The scale is the smaller of the width and height fits."""
    monkeypatch.delenv("BLACKJACK_SCALE", raising=False)
    monkeypatch.setattr(pygame.display, "Info", lambda: SimpleNamespace(current_w=1920, current_h=1080))
    expected = min(1920 * 0.92 / DESIGN_W, 1080 * 0.88 / DESIGN_H)
    assert choose_scale() == pytest.approx(expected)


def test_choose_scale_clamps_small_and_large_displays(monkeypatch: pytest.MonkeyPatch) -> None:
    """The scale is clamped to [0.6, 2.0]."""
    monkeypatch.delenv("BLACKJACK_SCALE", raising=False)
    monkeypatch.setattr(pygame.display, "Info", lambda: SimpleNamespace(current_w=640, current_h=480))
    assert choose_scale() == pytest.approx(0.6)
    monkeypatch.setattr(pygame.display, "Info", lambda: SimpleNamespace(current_w=8000, current_h=6000))
    assert choose_scale() == pytest.approx(2.0)