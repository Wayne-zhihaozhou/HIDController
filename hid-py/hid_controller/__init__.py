"""hid_controller - Mouse and keyboard control via Logitech HID reports.

This package provides Python bindings for HIDController, which sends HID
reports directly to the Logitech virtual driver. Before using, ensure
Logitech Gaming Software (LGS) is installed and the virtual driver is active.
"""

from __future__ import annotations

from enum import IntEnum
from functools import lru_cache

_hid_send = None
_raw_input = None

_ENUM_NAMES = frozenset({
    "MouseButton",
    "KeyCode",
})

_HID_SEND_NAMES = frozenset({
    "mouse_move_relative",
    "mouse_move_absolute",
    "mouse_down",
    "mouse_up",
    "mouse_click",
    "mouse_wheel",
    "set_mouse_move_coefficient",
    "get_mouse_move_coefficient",
    "auto_calibrate",
    "disable_mouse_acceleration",
    "enable_mouse_acceleration",
    "key_down",
    "key_up",
    "key_press",
    "key_combo",
    "key_seq",
    "release_all_keys",
    "begin_key_intercept",
    "end_key_intercept",
    "discard_queued_keys",
    "get_key_code_map",
    "get_mouse_button_map",
    "vk_to_key_code",
    "key_code_to_vk",
})

_RAW_INPUT_NAMES = frozenset({
    "start_input_tracking",
    "stop_input_tracking",
    "register_raw_input",
    "is_tracking",
    "get_mouse_delta",
    "get_pressed_keys",
    "get_device_name",
})

_ALIASES = {
    "start_tracking": "start_input_tracking",
    "stop_tracking": "stop_input_tracking",
}


def _load_hid_send():
    global _hid_send
    if _hid_send is None:
        import hid_controller.hid_send as _mod
        _hid_send = _mod
    return _hid_send


def _load_raw_input():
    global _raw_input
    if _raw_input is None:
        import hid_controller.raw_input as _mod
        _raw_input = _mod
    return _raw_input


@lru_cache(maxsize=None)
def _build_enum(name):
    # Cached: handing out a fresh class per access silently breaks isinstance,
    # pickle and match, since == keeps working through IntEnum's int semantics.
    mod = _load_hid_send()
    mapping = mod.get_key_code_map() if name == "KeyCode" else mod.get_mouse_button_map()
    return IntEnum(name, mapping, module=__name__)


def __getattr__(name):
    if name in _ENUM_NAMES:
        return _build_enum(name)
    if name in _HID_SEND_NAMES:
        return getattr(_load_hid_send(), name)
    if name in _RAW_INPUT_NAMES:
        return getattr(_load_raw_input(), name)
    target = _ALIASES.get(name)
    if target is not None:
        return __getattr__(target)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(set(__all__) | _ALIASES.keys())


__all__ = [
    # Mouse / Key enums
    "MouseButton",
    "KeyCode",
    # Enum mapping queries
    "get_key_code_map",
    "get_mouse_button_map",
    # Key numbering conversion (Virtual-Key <-> USB HID Usage ID)
    "vk_to_key_code",
    "key_code_to_vk",
    # Mouse control
    "mouse_move_relative",
    "mouse_move_absolute",
    "mouse_down",
    "mouse_up",
    "mouse_click",
    "mouse_wheel",
    "set_mouse_move_coefficient",
    "get_mouse_move_coefficient",
    "auto_calibrate",
    "disable_mouse_acceleration",
    "enable_mouse_acceleration",
    # Keyboard control
    "key_down",
    "key_up",
    "key_press",
    "key_combo",
    "key_seq",
    "release_all_keys",
    # Key interception
    "begin_key_intercept",
    "end_key_intercept",
    "discard_queued_keys",
    # Input tracking
    "start_input_tracking",
    "stop_input_tracking",
    "register_raw_input",
    "is_tracking",
    "get_mouse_delta",
    "get_pressed_keys",
    "get_device_name",
    # Package metadata
    "get_version",
]


def get_version() -> str:
    """Return the package version string."""
    return "0.1.0"
