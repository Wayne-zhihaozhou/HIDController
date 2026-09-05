"""vk_to_key_code / key_code_to_vk round-trip semantics.

Both are pure lookup tables — calling them sends no input.
"""

from __future__ import annotations

import pytest

import hid_controller
from hid_controller import KeyCode, key_code_to_vk, vk_to_key_code

VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_LSHIFT = 0xA0
VK_LCONTROL = 0xA2
VK_LMENU = 0xA4

# key_code_to_vk collapses each of these onto the generic VK, because raw input
# reports the generic code in RAWKEYBOARD.VKey, never the side-specific one.
GENERIC_MODIFIERS = {
    KeyCode.SHIFT: VK_SHIFT,
    KeyCode.CTRL: VK_CONTROL,
    KeyCode.ALT: VK_MENU,
}

# CANCEL (usage 0x9B) has no Windows VK counterpart.
UNMAPPABLE_KEY_CODES = frozenset({KeyCode.CANCEL})

MAPPABLE_KEY_CODES = [
    member
    for member in KeyCode.__members__.values()
    if member not in UNMAPPABLE_KEY_CODES
]


def mappable_vk_codes() -> list[int]:
    return [vk for vk in range(0x10000) if vk_to_key_code(vk) != 0]


# ==================== KeyCode -> VK -> KeyCode ====================


@pytest.mark.parametrize("code", sorted(set(MAPPABLE_KEY_CODES)))
def test_key_code_round_trips_through_vk(code: KeyCode) -> None:
    vk = key_code_to_vk(code)
    assert vk != 0, f"{code.name} unexpectedly has no VK"
    assert vk_to_key_code(vk) == int(code)


@pytest.mark.parametrize("code", sorted(UNMAPPABLE_KEY_CODES))
def test_unmappable_key_codes_yield_zero(code: KeyCode) -> None:
    assert key_code_to_vk(code) == 0


# ==================== VK -> KeyCode -> VK ====================


def test_every_mappable_vk_round_trips_or_folds_to_generic() -> None:
    side_specific_to_generic = {
        VK_LSHIFT: VK_SHIFT,
        VK_LCONTROL: VK_CONTROL,
        VK_LMENU: VK_MENU,
    }
    mismatches = []
    for vk in mappable_vk_codes():
        back = key_code_to_vk(vk_to_key_code(vk))
        expected = side_specific_to_generic.get(vk, vk)
        if back != expected:
            mismatches.append((hex(vk), hex(back), hex(expected)))
    assert mismatches == []


def test_forward_table_reaches_every_mappable_usage_id() -> None:
    reachable = {vk_to_key_code(vk) for vk in mappable_vk_codes()}
    expected = set(hid_controller.get_key_code_map().values()) - {
        int(code) for code in UNMAPPABLE_KEY_CODES
    }
    assert reachable == expected


def test_only_the_three_modifiers_have_two_vk_spellings() -> None:
    # 0xA0/0xA2/0xA4 land on the same usage IDs as 0x10/0x11/0x12, because
    # SHIFT/CTRL/ALT and LSHIFT/LCTRL/LALT share usage IDs.
    by_usage_id: dict[int, list[int]] = {}
    for vk in mappable_vk_codes():
        by_usage_id.setdefault(vk_to_key_code(vk), []).append(vk)
    collisions = {
        usage_id: sorted(vks)
        for usage_id, vks in by_usage_id.items()
        if len(vks) > 1
    }
    assert collisions == {
        int(KeyCode.SHIFT): [VK_SHIFT, VK_LSHIFT],
        int(KeyCode.CTRL): [VK_CONTROL, VK_LCONTROL],
        int(KeyCode.ALT): [VK_MENU, VK_LMENU],
    }


# ==================== Generic vs side-specific modifiers ====================


@pytest.mark.parametrize(("code", "expected_vk"), sorted(GENERIC_MODIFIERS.items()))
def test_generic_modifiers_yield_generic_vk(code: KeyCode, expected_vk: int) -> None:
    assert key_code_to_vk(code) == expected_vk


def test_left_modifiers_alias_the_generic_ones() -> None:
    # LSHIFT/LCTRL/LALT are the same usage IDs, so they cannot be told apart.
    assert key_code_to_vk(KeyCode.LSHIFT) == VK_SHIFT
    assert key_code_to_vk(KeyCode.LCTRL) == VK_CONTROL
    assert key_code_to_vk(KeyCode.LALT) == VK_MENU


def test_right_modifiers_keep_their_side_specific_vk() -> None:
    assert key_code_to_vk(KeyCode.RSHIFT) == 0xA1
    assert key_code_to_vk(KeyCode.RCTRL) == 0xA3
    assert key_code_to_vk(KeyCode.RALT) == 0xA5


def test_side_specific_vk_maps_to_the_generic_key_code() -> None:
    assert vk_to_key_code(VK_LSHIFT) == KeyCode.SHIFT
    assert vk_to_key_code(VK_LCONTROL) == KeyCode.CTRL
    assert vk_to_key_code(VK_LMENU) == KeyCode.ALT


# ==================== Fixed reference points ====================


def test_f8_bridges_the_two_numbering_systems() -> None:
    # The canonical trap: KeyCode.F8 is 0x41, but get_pressed_keys reports 0x77.
    assert KeyCode.F8 == 0x41
    assert key_code_to_vk(KeyCode.F8) == 0x77
    assert vk_to_key_code(0x77) == KeyCode.F8


@pytest.mark.parametrize(
    ("code", "vk"),
    [
        (KeyCode.A, 0x41),
        (KeyCode.Z, 0x5A),
        (KeyCode.NUM0, 0x30),
        (KeyCode.NUM1, 0x31),
        (KeyCode.NUM9, 0x39),
        (KeyCode.F1, 0x70),
        (KeyCode.F12, 0x7B),
        (KeyCode.F13, 0x7C),
        (KeyCode.F24, 0x87),
        (KeyCode.SPACE, 0x20),
        (KeyCode.ENTER, 0x0D),
        (KeyCode.ESCAPE, 0x1B),
    ],
)
def test_reference_pairs(code: KeyCode, vk: int) -> None:
    assert key_code_to_vk(code) == vk
    assert vk_to_key_code(vk) == int(code)


@pytest.mark.parametrize("vk", [0x00, 0x01, 0x02, 0x04, 0x07, 0x0A, 0xFF, 0xFFFF])
def test_unmappable_vk_yields_zero(vk: int) -> None:
    assert vk_to_key_code(vk) == 0


def test_zero_is_unmappable_in_both_directions() -> None:
    assert vk_to_key_code(0) == 0
    assert key_code_to_vk(0) == 0


# ==================== Argument validation ====================


@pytest.mark.parametrize("vk", [-1, 0x10000])
def test_vk_to_key_code_rejects_out_of_range(vk: int) -> None:
    with pytest.raises(ValueError):
        vk_to_key_code(vk)


@pytest.mark.parametrize("code", [-1, 0x10000])
def test_key_code_to_vk_rejects_out_of_range(code: int) -> None:
    with pytest.raises(ValueError):
        key_code_to_vk(code)


def test_key_code_to_vk_accepts_key_names() -> None:
    assert key_code_to_vk("f8") == 0x77
    assert key_code_to_vk("a") == 0x41
    assert key_code_to_vk("space") == 0x20


def test_key_code_to_vk_rejects_unknown_names() -> None:
    with pytest.raises(ValueError):
        key_code_to_vk("definitely_not_a_key")
