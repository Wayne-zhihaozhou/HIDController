"""Type stubs for hid_controller.

The runtime package forwards every symbol from two compiled extensions
(hid_send, raw_input) through a module-level __getattr__, which is opaque to
static tools; this stub restores completion and type checking.

All extension functions parse their arguments with PyArg_ParseTuple and accept
no keywords, hence the positional-only markers.
"""

from enum import IntEnum
from typing import Callable, overload

__all__ = [
    "MouseButton",
    "KeyCode",
    "get_key_code_map",
    "get_mouse_button_map",
    "vk_to_key_code",
    "key_code_to_vk",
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
    "start_input_tracking",
    "stop_input_tracking",
    "register_raw_input",
    "is_tracking",
    "get_mouse_delta",
    "get_pressed_keys",
    "get_device_name",
    "get_version",
]

class MouseButton(IntEnum):
    LEFT = 1
    RIGHT = 2
    MIDDLE = 3
    X1 = 4
    X2 = 5

class KeyCode(IntEnum):
    """USB HID Keyboard Page Usage IDs — not Windows Virtual-Key codes."""

    CANCEL = 0x9B
    BACK = 0x2A
    TAB = 0x2B
    ENTER = 0x28
    SHIFT = 0xE1
    CTRL = 0xE0
    ALT = 0xE2
    PAUSE = 0x48
    CAPS_LOCK = 0x39
    ESCAPE = 0x29
    SPACE = 0x2C
    PRIOR = 0x4B
    NEXT = 0x4E
    END = 0x4D
    HOME = 0x4A
    LEFT = 0x50
    UP = 0x52
    RIGHT = 0x4F
    DOWN = 0x51
    SNAPSHOT = 0x46
    INSERT = 0x49
    DEL = 0x4C
    NUM0 = 0x27
    NUM1 = 0x1E
    NUM2 = 0x1F
    NUM3 = 0x20
    NUM4 = 0x21
    NUM5 = 0x22
    NUM6 = 0x23
    NUM7 = 0x24
    NUM8 = 0x25
    NUM9 = 0x26
    A = 0x04
    B = 0x05
    C = 0x06
    D = 0x07
    E = 0x08
    F = 0x09
    G = 0x0A
    H = 0x0B
    I = 0x0C
    J = 0x0D
    K = 0x0E
    L = 0x0F
    M = 0x10
    N = 0x11
    O = 0x12
    P = 0x13
    Q = 0x14
    R = 0x15
    S = 0x16
    T = 0x17
    U = 0x18
    V = 0x19
    W = 0x1A
    X = 0x1B
    Y = 0x1C
    Z = 0x1D
    LWIN = 0xE3
    RWIN = 0xE7
    APPS = 0x65
    NUMPAD0 = 0x62
    NUMPAD1 = 0x59
    NUMPAD2 = 0x5A
    NUMPAD3 = 0x5B
    NUMPAD4 = 0x5C
    NUMPAD5 = 0x5D
    NUMPAD6 = 0x5E
    NUMPAD7 = 0x5F
    NUMPAD8 = 0x60
    NUMPAD9 = 0x61
    MULTIPLY = 0x55
    ADD = 0x57
    SUBTRACT = 0x56
    DECIMAL = 0x63
    DIVIDE = 0x54
    F1 = 0x3A
    F2 = 0x3B
    F3 = 0x3C
    F4 = 0x3D
    F5 = 0x3E
    F6 = 0x3F
    F7 = 0x40
    F8 = 0x41
    F9 = 0x42
    F10 = 0x43
    F11 = 0x44
    F12 = 0x45
    F13 = 0x68
    F14 = 0x69
    F15 = 0x6A
    F16 = 0x6B
    F17 = 0x6C
    F18 = 0x6D
    F19 = 0x6E
    F20 = 0x6F
    F21 = 0x70
    F22 = 0x71
    F23 = 0x72
    F24 = 0x73
    NUM_LOCK = 0x53
    SCROLL_LOCK = 0x47
    # Aliases of SHIFT / CTRL / ALT — same usage IDs.
    LSHIFT = 0xE1
    RSHIFT = 0xE5
    LCTRL = 0xE0
    RCTRL = 0xE4
    LALT = 0xE2
    RALT = 0xE6
    OEM_1 = 0x33
    OEM_PLUS = 0x2E
    OEM_COMMA = 0x36
    OEM_MINUS = 0x2D
    OEM_PERIOD = 0x37
    OEM_2 = 0x38
    OEM_3 = 0x35
    OEM_4 = 0x2F
    OEM_5 = 0x31
    OEM_6 = 0x30
    OEM_7 = 0x34
    OEM_102 = 0x64

# Button accepts an index 1-5, a MouseButton, or a name:
# "left" / "right" / "middle" / "xbutton1" / "xbutton2" / "x1" / "x2".
_ButtonLike = int | MouseButton | str
# Key accepts a usage ID 0-65535, a KeyCode, a name ("space", "f8", "ctrl", ...)
# or a single ASCII character.
_KeyLike = int | KeyCode | str

_MouseMoveCallback = Callable[[int, int, int], None]
_KeyboardCallback = Callable[[int, int, bool], None]
_MouseButtonCallback = Callable[[int, int, bool], None]
_MouseWheelCallback = Callable[[int, int, bool], None]

# -------------------- Enum mapping queries --------------------

def get_key_code_map() -> dict[str, int]: ...
def get_mouse_button_map() -> dict[str, int]: ...

# -------------------- Key numbering conversion --------------------

def vk_to_key_code(vk: int, /) -> int: ...
def key_code_to_vk(code: _KeyLike, /) -> int: ...

# -------------------- Mouse control --------------------

def mouse_move_relative(dx: int, dy: int, /) -> bool: ...
def mouse_move_absolute(x: int, y: int, /) -> bool: ...
def mouse_down(button: _ButtonLike, /) -> bool: ...
def mouse_up(button: _ButtonLike, /) -> bool: ...
def mouse_click(button: _ButtonLike, /) -> bool: ...
def mouse_wheel(movement: int, /) -> bool: ...
def set_mouse_move_coefficient(coefficient: float, /) -> None: ...
def get_mouse_move_coefficient() -> float: ...
def auto_calibrate() -> None: ...
def disable_mouse_acceleration() -> None: ...
def enable_mouse_acceleration() -> None: ...

# -------------------- Keyboard control --------------------

def key_down(vk: _KeyLike, /) -> bool: ...
def key_up(vk: _KeyLike, /) -> bool: ...
def key_press(vk: _KeyLike, /) -> bool: ...
def key_combo(keys: list[_KeyLike], /) -> bool: ...
def key_seq(keys: list[_KeyLike], /) -> bool: ...
def release_all_keys() -> None: ...

# -------------------- Key interception --------------------

def begin_key_intercept() -> None: ...
def end_key_intercept() -> None: ...
def discard_queued_keys() -> None: ...

# -------------------- Input tracking --------------------

def start_input_tracking(
    mouse_callback: _MouseMoveCallback,
    key_callback: _KeyboardCallback,
    mouse_button_callback: _MouseButtonCallback,
    wheel_callback: _MouseWheelCallback,
    /,
) -> bool: ...
def stop_input_tracking() -> None: ...
def register_raw_input(hwnd: int, /) -> bool: ...
def is_tracking() -> bool: ...
@overload
def get_mouse_delta() -> tuple[int, int]: ...
@overload
def get_mouse_delta(device_handle: int, /) -> tuple[int, int]: ...
def get_pressed_keys() -> list[int]: ...
def get_device_name(device_handle: int, /) -> str: ...

# Aliases
start_tracking = start_input_tracking
stop_tracking = stop_input_tracking

def get_version() -> str: ...
