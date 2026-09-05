"""交互式手动测试:触发键切换脚本开关,开启期间按住鼠标左键。"""

from __future__ import annotations

import queue
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import hid_controller


TRIGGER_KEY = hid_controller.KeyCode.F
HOLD_BUTTON = hid_controller.MouseButton.LEFT
POLL_TIMEOUT = 0.02

# raw input 回调送来的是 Windows VK 码,而 KeyCode 是 USB HID usage ID(F8 分别为
# 0x77 / 0x41),两套编号不通用;必须换算成 VK 再比较,否则永远不相等且无任何报错。
TRIGGER_VK = hid_controller.key_code_to_vk(TRIGGER_KEY)
if TRIGGER_VK == 0:
    raise SystemExit(f"{TRIGGER_KEY.name} 没有对应的 Windows VK 码,请换一个触发键。")


def print_banner() -> None:
    print(f"触发键:{TRIGGER_KEY.name}(VK 0x{TRIGGER_VK:02X})")
    print("按触发键切换开启/关闭,Ctrl+C 退出。")
    print("警告:开启期间鼠标左键处于真实按下状态,当前桌面上的一切点击与")
    print("      拖拽行为都会受影响,请先切到安全窗口再开启。")
    print()


def ignore_event(*_unused) -> None:
    return None


def make_key_handler(
    toggle_queue: queue.SimpleQueue,
) -> Callable[[int, int, bool], None]:
    # raw input 在按键按住期间会持续重复发 DOWN,故只认「抬起 -> 按下」的上升沿。
    is_trigger_down = False

    def on_key(device_handle: int, vkey: int, is_down: bool) -> None:
        nonlocal is_trigger_down
        if vkey != TRIGGER_VK:
            return
        if not is_down:
            is_trigger_down = False
            return
        if not is_trigger_down:
            is_trigger_down = True
            toggle_queue.put(True)

    return on_key


def run_toggle_loop(toggle_queue: queue.SimpleQueue) -> None:
    is_holding = False
    try:
        while True:
            try:
                toggle_queue.get(timeout=POLL_TIMEOUT)
            except queue.Empty:
                continue
            if is_holding:
                hid_controller.mouse_up(HOLD_BUTTON)
                is_holding = False
                print("[OFF] 左键已松开")
            else:
                hid_controller.mouse_down(HOLD_BUTTON)
                is_holding = True
                print("[ON ] 左键已按下")
    finally:
        if is_holding:
            hid_controller.mouse_up(HOLD_BUTTON)
            print("[OFF] 退出前已松开左键")


def main() -> int:
    toggle_queue: queue.SimpleQueue = queue.SimpleQueue()

    # 回调跑在 C++ worker 线程上,这里只入队,所有 HID 输出调用留在主线程。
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
