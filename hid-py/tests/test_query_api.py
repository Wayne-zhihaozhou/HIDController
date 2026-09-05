"""Query-only smoke tests for the raw-input and coefficient APIs.

None of these functions produce input. Deliberately absent: mouse_move_*,
mouse_click, key_down / key_up / key_press / key_combo / key_seq (they hijack
the real desktop) and begin_key_intercept (a WH_KEYBOARD_LL hook that swallows
every physical keystroke — an unclean exit locks the user out of the keyboard).

Headless assertions are shape-only: with nobody at the keyboard,
get_mouse_delta() is always (0, 0) and get_pressed_keys() always [].
"""

from __future__ import annotations

import pytest

import hid_controller


@pytest.fixture
def restored_coefficient():
    original = hid_controller.get_mouse_move_coefficient()
    yield original
    hid_controller.set_mouse_move_coefficient(original)


# ==================== Mouse move coefficient ====================


def test_get_mouse_move_coefficient_returns_a_positive_float() -> None:
    coefficient = hid_controller.get_mouse_move_coefficient()
    assert isinstance(coefficient, float)
    assert coefficient > 0.0


@pytest.mark.parametrize("value", [0.5, 1.0, 1.5, 2.25, 10.0])
def test_set_then_get_round_trips(value: float, restored_coefficient: float) -> None:
    hid_controller.set_mouse_move_coefficient(value)
    assert hid_controller.get_mouse_move_coefficient() == pytest.approx(value)


def test_coefficient_is_restored_by_the_fixture(restored_coefficient: float) -> None:
    assert hid_controller.get_mouse_move_coefficient() == pytest.approx(
        restored_coefficient
    )


def test_set_mouse_move_coefficient_returns_none(
    restored_coefficient: float,
) -> None:
    assert hid_controller.set_mouse_move_coefficient(1.0) is None


def test_set_mouse_move_coefficient_rejects_non_numbers(
    restored_coefficient: float,
) -> None:
    with pytest.raises(TypeError):
        hid_controller.set_mouse_move_coefficient("fast")


# ==================== Tracking state ====================


def test_is_tracking_is_false_before_start() -> None:
    assert hid_controller.is_tracking() is False


def test_start_input_tracking_rejects_non_callables() -> None:
    with pytest.raises(TypeError):
        hid_controller.start_input_tracking(None, None, None, None)


def test_start_input_tracking_requires_four_callbacks() -> None:
    with pytest.raises(TypeError):
        hid_controller.start_input_tracking(print, print)


# ==================== Raw input queries ====================


def test_get_mouse_delta_returns_an_int_pair() -> None:
    delta = hid_controller.get_mouse_delta()
    assert isinstance(delta, tuple)
    assert len(delta) == 2
    assert all(isinstance(component, int) for component in delta)


def test_get_mouse_delta_accepts_a_device_handle() -> None:
    delta = hid_controller.get_mouse_delta(0)
    assert isinstance(delta, tuple)
    assert len(delta) == 2


def test_get_mouse_delta_rejects_two_arguments() -> None:
    with pytest.raises(TypeError):
        hid_controller.get_mouse_delta(0, 0)


def test_get_pressed_keys_returns_a_list_of_ints() -> None:
    keys = hid_controller.get_pressed_keys()
    assert isinstance(keys, list)
    assert all(isinstance(key, int) for key in keys)


def test_pressed_keys_are_vk_codes_not_usage_ids() -> None:
    # Reported values are Windows VK codes, so each must survive vk_to_key_code.
    for vk in hid_controller.get_pressed_keys():
        assert 0 <= vk <= 0xFFFF
        assert hid_controller.vk_to_key_code(vk) != 0


def test_register_raw_input_rejects_a_non_integer_handle() -> None:
    with pytest.raises(TypeError):
        hid_controller.register_raw_input("not-a-handle")


def test_get_device_name_rejects_an_invalid_handle() -> None:
    with pytest.raises(RuntimeError):
        hid_controller.get_device_name(0)


# ==================== Package metadata ====================


def test_get_version_returns_a_dotted_string() -> None:
    version = hid_controller.get_version()
    assert isinstance(version, str)
    assert version.count(".") >= 2
