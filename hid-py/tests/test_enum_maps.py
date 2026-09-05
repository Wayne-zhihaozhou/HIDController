"""Enum construction, caching, and enum-map completeness.

Pure queries only — no input is ever sent.
"""

from __future__ import annotations

import pickle
import re

import pytest

from conftest import HEADER

import hid_controller
from hid_controller import KeyCode, MouseButton

# 上限用大写下划线,与 naming-conventions.md 的模块级常量规范一致。
ENUM_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


def header_enum_names(enum_name: str) -> frozenset[str]:
    source = HEADER.read_text(encoding="utf-8")
    body = re.search(
        rf"enum class {enum_name}\s*:\s*\w+\s*\{{(.*?)\}};", source, re.DOTALL
    )
    assert body is not None, f"enum class {enum_name} not found in the header"
    lines = re.sub(r"//[^\n]*", "", body[1])
    return frozenset(re.findall(r"(\w+)\s*=", lines))


# ==================== Caching (defect 1) ====================


def test_enum_classes_are_cached() -> None:
    assert hid_controller.KeyCode is hid_controller.KeyCode
    assert hid_controller.MouseButton is hid_controller.MouseButton


def test_isinstance_survives_a_second_access() -> None:
    stored = hid_controller.KeyCode.F8
    assert isinstance(stored, hid_controller.KeyCode)
    stored_button = hid_controller.MouseButton.LEFT
    assert isinstance(stored_button, hid_controller.MouseButton)


def test_members_are_picklable() -> None:
    assert pickle.loads(pickle.dumps(KeyCode.F8)) is KeyCode.F8
    assert pickle.loads(pickle.dumps(MouseButton.LEFT)) is MouseButton.LEFT


def test_members_are_identical_across_accesses() -> None:
    assert hid_controller.KeyCode.F8 is hid_controller.KeyCode.F8


# ==================== Map completeness ====================


def test_key_code_map_is_non_empty() -> None:
    assert len(hid_controller.get_key_code_map()) > 100


def test_mouse_button_map_has_five_buttons() -> None:
    assert len(hid_controller.get_mouse_button_map()) == 5


@pytest.mark.parametrize(
    "mapping_name", ["get_key_code_map", "get_mouse_button_map"]
)
def test_map_names_follow_the_naming_convention(mapping_name: str) -> None:
    mapping = getattr(hid_controller, mapping_name)()
    bad = [name for name in mapping if not ENUM_NAME_RE.match(name)]
    assert bad == []


@pytest.mark.parametrize(
    "mapping_name", ["get_key_code_map", "get_mouse_button_map"]
)
def test_map_values_are_in_uint16_range(mapping_name: str) -> None:
    mapping = getattr(hid_controller, mapping_name)()
    assert all(isinstance(v, int) for v in mapping.values())
    assert all(0 < v <= 0xFFFF for v in mapping.values())


def test_mouse_button_values_are_unique() -> None:
    values = list(hid_controller.get_mouse_button_map().values())
    assert len(values) == len(set(values))


def test_key_code_duplicate_values_are_only_the_documented_aliases() -> None:
    mapping = hid_controller.get_key_code_map()
    by_value: dict[int, list[str]] = {}
    for name, value in mapping.items():
        by_value.setdefault(value, []).append(name)
    collisions = {
        value: sorted(names) for value, names in by_value.items() if len(names) > 1
    }
    # SHIFT/CTRL/ALT are documented as spellings of the left-side keys.
    assert collisions == {
        KeyCode.SHIFT.value: ["LSHIFT", "SHIFT"],
        KeyCode.CTRL.value: ["CTRL", "LCTRL"],
        KeyCode.ALT.value: ["ALT", "LALT"],
    }


def test_key_code_map_matches_the_header_enum() -> None:
    assert frozenset(hid_controller.get_key_code_map()) == header_enum_names("KeyCode")


def test_mouse_button_map_matches_the_header_enum() -> None:
    assert frozenset(hid_controller.get_mouse_button_map()) == header_enum_names(
        "MouseButton"
    )


def test_enum_members_mirror_the_maps() -> None:
    # IntEnum folds equal-valued names into aliases, so compare via __members__.
    assert set(KeyCode.__members__) == set(hid_controller.get_key_code_map())
    assert set(MouseButton.__members__) == set(
        hid_controller.get_mouse_button_map()
    )


def test_known_key_codes_are_usb_usage_ids() -> None:
    # HID Usage IDs, not Windows VK codes — F8 is 0x41 here, 0x77 as a VK.
    assert KeyCode.F8 == 0x41
    assert KeyCode.A == 0x04
    assert KeyCode.SPACE == 0x2C


def test_known_mouse_buttons() -> None:
    assert MouseButton.LEFT == 1
    assert MouseButton.RIGHT == 2
    assert MouseButton.MIDDLE == 3
    assert MouseButton.X1 == 4
    assert MouseButton.X2 == 5
