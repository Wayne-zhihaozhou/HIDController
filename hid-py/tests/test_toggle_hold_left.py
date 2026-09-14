"""交互式手动测试:合并脚本 - F控制左键, =控制W键。"""

from __future__ import annotations

import queue
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import hid_controller


# F 脚本配置
F_TRIGGER_KEY = hid_controller.KeyCode.F
F_HOLD_BUTTON = hid_controller.MouseButton.LEFT

# = 脚本配置
EQUALS_TRIGGER_KEY = hid_controller.KeyCode.OEM_PLUS  # = 键
EQUALS_HOLD_KEY = hid_controller.KeyCode.W

POLL_TIMEOUT = 0.02

# 转换 VK 码
F_TRIGGER_VK = hid_controller.key_code_to_vk(F_TRIGGER_KEY)
if F_TRIGGER_VK == 0:
    raise SystemExit(f"{F_TRIGGER_KEY.name} 没有对应的 Windows VK 码。")

EQUALS_TRIGGER_VK = hid_controller.key_code_to_vk(EQUALS_TRIGGER_KEY)
if EQUALS_TRIGGER_VK == 0:
    raise SystemExit(f"{EQUALS_TRIGGER_KEY.name} 没有对应的 Windows VK 码。")

EQUALS_HOLD_VK = hid_controller.key_code_to_vk(EQUALS_HOLD_KEY)
if EQUALS_HOLD_VK == 0:
    raise SystemExit(f"{EQUALS_HOLD_KEY.name} 没有对应的 Windows VK 码。")


def print_banner() -> None:
    print("=" * 50)
    print("【F 脚本】")
    print(f"  触发键: {F_TRIGGER_KEY.name}(VK 0x{F_TRIGGER_VK:02X})")
    print(f"  目标: 按住鼠标左键")
    print("  按 F 开启，按任意其他键（W除外）取消")
    print()
    print("【= 脚本】")
    print(f"  触发键: {EQUALS_TRIGGER_KEY.name}(VK 0x{EQUALS_TRIGGER_VK:02X})")
    print(f"  目标键: {EQUALS_HOLD_KEY.name}(VK 0x{EQUALS_HOLD_VK:02X})")
    print("  按 = 切换 W 的按住/松开状态")
    print("  按任意其他键（W除外）取消 W 的按住状态")
    print()
    print("Ctrl+C 退出。")
    print("警告: 开启期间鼠标左键或 W 键处于真实按下状态,")
    print("      当前桌面上的一切操作都会受影响。")
    print("=" * 50)
    print()


def ignore_event(*_unused) -> None:
    return None


def make_key_handler(
    toggle_queue: queue.SimpleQueue,
) -> Callable[[int, int, bool], None]:
    # F 脚本状态：用于检测上升沿
    is_f_down = False
    # = 脚本状态：用于检测上升沿
    is_equals_down = False

    def on_key(device_handle: int, vkey: int, is_down: bool) -> None:
        nonlocal is_f_down, is_equals_down

        # ----- F 脚本逻辑 -----
        if vkey == F_TRIGGER_VK:
            if not is_down:
                is_f_down = False
                return
            if not is_f_down:
                is_f_down = True
                toggle_queue.put(("F_TOGGLE",))
            return

        # ----- = 脚本逻辑 -----
        if vkey == EQUALS_TRIGGER_VK:
            if not is_down:
                is_equals_down = False
                return
            if not is_equals_down:
                is_equals_down = True
                toggle_queue.put(("EQUALS_TOGGLE",))
            return

        # ----- 取消逻辑：W 键被排除，其他键触发取消 -----
        if vkey == EQUALS_HOLD_VK:
            # W 键：不触发任何取消
            return

        # 其他任意键：同时取消 F 和 = 的按住状态
        if is_down:
            toggle_queue.put(("CANCEL_ALL",))

    return on_key


def run_toggle_loop(toggle_queue: queue.SimpleQueue) -> None:
    f_holding = False       # 左键是否按住
    equals_holding = False  # W 键是否按住

    try:
        while True:
            try:
                msg = toggle_queue.get(timeout=POLL_TIMEOUT)
            except queue.Empty:
                continue

            action = msg[0]

            if action == "F_TOGGLE":
                if not f_holding:
                    hid_controller.mouse_down(F_HOLD_BUTTON)
                    f_holding = True
                    print("[F ON ] 鼠标左键已按下")
                else:
                    hid_controller.mouse_up(F_HOLD_BUTTON)
                    f_holding = False
                    print("[F OFF] 鼠标左键已松开")

            elif action == "EQUALS_TOGGLE":
                if not equals_holding:
                    hid_controller.key_down(EQUALS_HOLD_KEY)
                    equals_holding = True
                    print(f"[= ON ] {EQUALS_HOLD_KEY.name} 键已按下")
                else:
                    hid_controller.key_up(EQUALS_HOLD_KEY)
                    equals_holding = False
                    print(f"[= OFF] {EQUALS_HOLD_KEY.name} 键已松开")

            elif action == "CANCEL_ALL":
                # 取消 F（左键）
                if f_holding:
                    hid_controller.mouse_up(F_HOLD_BUTTON)
                    f_holding = False
                    print("[F CANCEL] 鼠标左键已松开")
                # 取消 =（W 键）
                if equals_holding:
                    hid_controller.key_up(EQUALS_HOLD_KEY)
                    equals_holding = False
                    print(f"[= CANCEL] {EQUALS_HOLD_KEY.name} 键已松开")
                if not f_holding and not equals_holding:
                    print("[CANCEL] 没有按住的状态需要取消")

    finally:
        if f_holding:
            hid_controller.mouse_up(F_HOLD_BUTTON)
            print("[F OFF] 退出前已松开鼠标左键")
        if equals_holding:
            hid_controller.key_up(EQUALS_HOLD_KEY)
            print(f"[= OFF] 退出前已松开 {EQUALS_HOLD_KEY.name} 键")


def main() -> int:
    toggle_queue: queue.SimpleQueue = queue.SimpleQueue()

    on_key = make_key_handler(toggle_queue)
    hid_controller.start_input_tracking(
        ignore_event, on_key, ignore_event, ignore_event
    )

    try:
        if not hid_controller.is_tracking():
            print("输入跟踪未启动,无法检测触发键。", file=sys.stderr)
            return 1
        print_banner()
        run_toggle_loop(toggle_queue)
    except KeyboardInterrupt:
        print("\n收到 Ctrl+C,已退出。")
    finally:
        hid_controller.stop_input_tracking()
    return 0


if __name__ == "__main__":
    sys.exit(main())