"""Lock the export name lists that "8 places to sync" is easiest to drift on.

Nothing here triggers real input: only the .def / header text and the module
export tables are read.
"""

from __future__ import annotations

import re

import pytest

from conftest import DEF_FILE, HEADER, PACKAGE_INIT_PYI

import hid_controller
import hid_controller.hid_send as hid_send
import hid_controller.raw_input as raw_input

# The three functions with C++ linkage are exported under their mangled names,
# so the .def entry never matches the plain header identifier.
MANGLED_DEF_ENTRIES = {
    "?get_mouse_delta@@YA?AU?$pair@JJ@std@@XZ": "get_mouse_delta",
    "?get_mouse_delta@@YA?AU?$pair@JJ@std@@_K@Z": "get_mouse_delta",
    "?get_pressed_keys@@YA?AV?$vector@GV?$allocator@G@std@@@std@@XZ": "get_pressed_keys",
}

_DEF_ENTRY_RE = re.compile(r"^\s*(?P<name>\S+)\s+@(?P<ordinal>\d+)\s*$")
_DLLAPI_RE = re.compile(
    r"^DLLAPI\s+(?:[\w:<>,\s*&]+?)\s+WINAPI\s+(?P<name>\w+)\s*\(", re.MULTILINE
)
_DLLAPI_CPP_RE = re.compile(
    r"^DLLAPI_CPP\s+.+?\s(?P<name>\w+)\s*\(", re.MULTILINE
)

# hid_controller.__getattr__ forwards these two extension names, which are the
# Python-visible half of the C++ API.
FORWARDED_FROM_HID_SEND = frozenset(hid_controller._HID_SEND_NAMES)
FORWARDED_FROM_RAW_INPUT = frozenset(hid_controller._RAW_INPUT_NAMES)


def read_def_entries() -> list[tuple[str, int]]:
    entries = []
    for line in DEF_FILE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("LIBRARY", "EXPORTS", ";")):
            continue
        match = _DEF_ENTRY_RE.match(line)
        assert match is not None, f"unparsable .def line: {line!r}"
        entries.append((match["name"], int(match["ordinal"])))
    return entries


def module_exports(module) -> frozenset[str]:
    return frozenset(name for name in dir(module) if not name.startswith("_"))


def stub_exports() -> frozenset[str]:
    source = PACKAGE_INIT_PYI.read_text(encoding="utf-8")
    names = set(re.findall(r"^def (\w+)\(", source, re.MULTILINE))
    names |= set(re.findall(r"^class (\w+)\(", source, re.MULTILINE))
    return frozenset(names)


def stub_all() -> list[str]:
    source = PACKAGE_INIT_PYI.read_text(encoding="utf-8")
    block = re.search(r"^__all__ = \[(.*?)^\]", source, re.MULTILINE | re.DOTALL)
    assert block is not None, "__init__.pyi has no __all__"
    return re.findall(r'"(\w+)"', block[1])


# ==================== .def <-> header ====================


def test_def_ordinals_are_contiguous_and_unique() -> None:
    ordinals = [ordinal for _, ordinal in read_def_entries()]
    assert len(ordinals) == len(set(ordinals)), "duplicate ordinal in hid_controller.def"
    assert sorted(ordinals) == list(range(1, len(ordinals) + 1)), (
        "ordinals must be a contiguous 1..N run with no holes; got "
        f"{sorted(ordinals)}"
    )


def test_def_exports_match_header_declarations() -> None:
    source = HEADER.read_text(encoding="utf-8")
    header_c_names = frozenset(_DLLAPI_RE.findall(source))
    header_cpp_names = frozenset(_DLLAPI_CPP_RE.findall(source))

    def_names = [name for name, _ in read_def_entries()]
    def_c_names = frozenset(n for n in def_names if n not in MANGLED_DEF_ENTRIES)
    def_cpp_names = frozenset(
        MANGLED_DEF_ENTRIES[n] for n in def_names if n in MANGLED_DEF_ENTRIES
    )

    assert def_c_names == header_c_names
    assert def_cpp_names == header_cpp_names


def test_def_export_shape_is_derived_from_the_header() -> None:
    # Counts come from the header rather than literals, so legitimately adding a
    # function stays green while a one-sided edit still fails the match test.
    source = HEADER.read_text(encoding="utf-8")
    def_names = [name for name, _ in read_def_entries()]
    mangled = [n for n in def_names if n in MANGLED_DEF_ENTRIES]
    assert len(mangled) == len(_DLLAPI_CPP_RE.findall(source))
    assert len(def_names) - len(mangled) == len(frozenset(_DLLAPI_RE.findall(source)))


def test_def_names_are_unique() -> None:
    def_names = [name for name, _ in read_def_entries()]
    assert len(def_names) == len(set(def_names))


# ==================== .pyd <-> __all__ <-> __getattr__ <-> .pyi ====================


def test_forwarded_names_match_extension_exports() -> None:
    assert FORWARDED_FROM_HID_SEND == module_exports(hid_send)
    assert FORWARDED_FROM_RAW_INPUT == module_exports(raw_input)


def test_all_matches_forwarded_names_plus_local_symbols() -> None:
    local_only = {"MouseButton", "KeyCode", "get_version"}
    expected = FORWARDED_FROM_HID_SEND | FORWARDED_FROM_RAW_INPUT | local_only
    assert set(hid_controller.__all__) == expected


def test_all_has_no_duplicates() -> None:
    assert len(hid_controller.__all__) == len(set(hid_controller.__all__))


def test_dir_covers_all_plus_aliases() -> None:
    listed = dir(hid_controller)
    assert set(hid_controller.__all__) <= set(listed)
    assert {"start_tracking", "stop_tracking"} <= set(listed)


@pytest.mark.parametrize("name", sorted(set(hid_controller.__all__)))
def test_every_public_name_resolves(name: str) -> None:
    assert getattr(hid_controller, name) is not None


def test_stub_covers_every_public_name() -> None:
    assert set(hid_controller.__all__) <= stub_exports()


def test_stub_all_matches_runtime_all() -> None:
    assert set(stub_all()) == set(hid_controller.__all__)


def test_four_name_lists_agree() -> None:
    extension_exports = module_exports(hid_send) | module_exports(raw_input)
    forwarded = FORWARDED_FROM_HID_SEND | FORWARDED_FROM_RAW_INPUT
    runtime_all = set(hid_controller.__all__)
    local_only = {"MouseButton", "KeyCode", "get_version"}
    assert extension_exports == forwarded == runtime_all - local_only
    assert local_only | forwarded <= stub_exports()


def test_unknown_attribute_raises_attribute_error() -> None:
    with pytest.raises(AttributeError):
        hid_controller.no_such_function


def test_aliases_resolve_to_the_forwarded_functions() -> None:
    assert hid_controller.start_tracking is hid_controller.start_input_tracking
    assert hid_controller.stop_tracking is hid_controller.stop_input_tracking
