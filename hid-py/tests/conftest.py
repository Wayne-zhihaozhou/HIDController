"""Shared fixtures and collection rules for the hid-py test suite.

The two .pyd extensions are copied into hid_controller/ at build time, so the
in-tree package is importable without installing.
"""

from __future__ import annotations

import sys
from pathlib import Path

HID_PY_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = HID_PY_ROOT.parent
HID_LIB_ROOT = REPO_ROOT / "hid-lib"

PACKAGE_INIT_PY = HID_PY_ROOT / "hid_controller" / "__init__.py"
PACKAGE_INIT_PYI = HID_PY_ROOT / "hid_controller" / "__init__.pyi"
HEADER = HID_LIB_ROOT / "include" / "hid_controller.h"
DEF_FILE = HID_LIB_ROOT / "hid_controller.def"

if str(HID_PY_ROOT) not in sys.path:
    sys.path.insert(0, str(HID_PY_ROOT))

# Importing this module would be harmless, but it is an interactive driver that
# holds the real mouse button down when run — keep it out of automated runs.
collect_ignore = ["test_toggle_hold_left.py"]
