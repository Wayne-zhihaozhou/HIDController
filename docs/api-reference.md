# HIDController API Reference

HIDController is a Windows DLL library for sending raw HID (Human Interface Device) mouse and keyboard input, and monitoring raw input devices. The library bypasses standard Windows input APIs to deliver direct hardware-level input reports.

---

## Quick Start

```cpp
#include "hid_controller.h"

// Mouse: move 100 units right, click left button
mouse_move_relative(100, 0);
mouse_click(MouseButton::LEFT);

// Keyboard: press A, release A
key_down(KeyCode::A);
key_up(KeyCode::A);

// Keyboard: type "hello" (press + release sequence)
key_seq({KeyCode::H, KeyCode::E, KeyCode::L, KeyCode::L, KeyCode::O});

// Keyboard: Ctrl+C combo
key_combo({KeyCode::LCTRL, KeyCode::C});
```

---

## Types

### `MouseButton` (enum class, uint16_t)

Defined in [hid_controller.h](hid-lib/include/hid_controller.h).

| Value       | Meaning  |
|-------------|----------|
| `LEFT`      | Left     |
| `RIGHT`     | Right    |
| `MIDDLE`    | Middle   |
| `X1`        | X Button 1 |
| `X2`        | X Button 2 |

### `KeyCode` (enum class, uint16_t)

Defined in [hid_controller.h](hid-lib/include/hid_controller.h). Values are USB HID Keyboard Page Usage IDs.

> **These are not Windows Virtual-Key codes.** `KeyCode` is for the send functions only; raw input
> monitoring reports Virtual-Key codes instead. Comparing the two directly fails silently — convert
> with `key_code_to_vk()` / `vk_to_key_code()` first, see
> [Key codes](#key-codes-raw-input-reports-virtual-key-not-hid-usage-id).

**Standard keys:** `BACK`, `TAB`, `ENTER`, `SHIFT`, `CTRL`, `ALT`, `PAUSE`, `CAPS_LOCK`, `ESCAPE`, `SPACE`

**Navigation:** `PRIOR` (Page Up), `NEXT` (Page Down), `END`, `HOME`, `LEFT`, `UP`, `RIGHT`, `DOWN`, `SNAPSHOT`, `INSERT`, `DEL`

**Alphanumeric:** `NUM0`–`NUM9`, `A`–`Z`

**Function keys:** `F1`–`F24`

**Numpad:** `NUMPAD0`–`NUMPAD9`, `MULTIPLY`, `ADD`, `SUBTRACT`, `DECIMAL`, `DIVIDE`

**Modifiers:** `LSHIFT`/`RSHIFT`, `LCTRL`/`RCTRL`, `LALT`/`RALT`, `LWIN`/`RWIN`, `APPS`

**Status:** `NUM_LOCK`, `SCROLL_LOCK`

**OEM:** `OEM_1` through `OEM_102`

---

## Mouse API

The movement and button functions below return `bool` — `true` on success, `false` on failure. The acceleration-control functions do not; see their `Return` column.

| Function | Return | Description |
|----------|--------|-------------|
| `mouse_move_relative(int32_t dx, int32_t dy)` | `bool` | Move the cursor by a relative offset. |
| `mouse_move_absolute(uint32_t x, uint32_t y)` | `bool` | Move the cursor to an absolute screen position. |
| `mouse_down(MouseButton button)` | `bool` | Press down the specified mouse button. |
| `mouse_up(MouseButton button)` | `bool` | Release the specified mouse button. |
| `mouse_click(MouseButton button)` | `bool` | Press and release the specified button (one-shot click). |
| `mouse_wheel(int32_t movement)` | `bool` | Scroll the mouse wheel. Positive = scroll up. |

### Mouse acceleration control

| Function | Return | Description |
|----------|--------|-------------|
| `set_mouse_move_coefficient(float coefficient)` | `void` | Set the mouse movement scaling coefficient. |
| `get_mouse_move_coefficient()` | `float` | Get the current mouse movement coefficient. |
| `auto_calibrate()` | `void` | Auto-calibrate the mouse movement coefficient. |
| `disable_mouse_acceleration()` | `void` | Disable Windows mouse acceleration. Backs up the current settings first; if that read fails nothing is changed and the backup flag stays clear. |
| `enable_mouse_acceleration()` | `void` | Restore the settings saved by `disable_mouse_acceleration()`. **Refuses and does nothing** if no successful backup was taken — it will not write the zero-initialised buffer over the user's real settings. |

---

## Keyboard API

| Function | Return | Description |
|----------|--------|-------------|
| `key_down(KeyCode vk)` | `bool` | Press down a single key. |
| `key_up(KeyCode vk)` | `bool` | Release a single key. |
| `key_press(KeyCode vk)` | `bool` | Press and release a single key (one-shot). |
| `key_combo(const std::vector<KeyCode>& keys)` | `bool` | Press multiple keys simultaneously (e.g., Ctrl+C). |
| `key_seq(const std::vector<KeyCode>& keys)` | `bool` | Type a sequence of keys in order (press then release each). |
| `release_all_keys()` | `void` | Release all currently pressed keys **and all pressed mouse buttons**. Despite the name it calls both `Logitech::release_all_keys()` and `Logitech::release_all_mouse()`, so it is a full input-state reset. |

---

## Key Interception / Queue & Replay API

Temporarily blocks physical keyboard input during a critical section and replays queued keys after it ends. Uses a `WH_KEYBOARD_LL` low-level hook with a lock-free bounded queue — hook path is zero-lock, zero-alloc, suitable for ~1ms high-frequency triggering.

> **Important**: Only 3 API functions, no setup/teardown needed. Just wrap your critical section.

### API

| Function | Description |
|----------|-------------|
| `begin_key_intercept()` | Start intercepting physical keyboard input. All subsequent key presses are queued and **blocked** from reaching any application. Starts the low-level hook if not already running. |
| `end_key_intercept()` | Stop intercepting. Unhooks **first**, then **replays** all queued keys (down then up for each event) in FIFO order. The count is cleared before the replay begins, so a replay that throws cannot make the next call replay the same events twice. |
| `discard_queued_keys()` | Stop intercepting and discard all queued keys without replaying them. Stops the hook. |

### Usage

```cpp
begin_key_intercept();
mouse_move_relative(dx, dy);
if (useSkills) SimulateKey(attack_skills);
key_press(kAttackKey);
Sleep(kAttackDelayMs);
mouse_move_relative(-dx, -dy);
end_key_intercept();
```

During the `begin_key_intercept()` / `end_key_intercept()` window, all physical keyboard input is queued. After `end_key_intercept()`, keys are replayed in order so the game never misses a press.

### Performance

- **Hook path**: 1× `atomic<bool> load(relaxed)` + 1× `atomic<int> load(relaxed)` + struct write + 1× `store(release)`. No mutex, no allocation, no syscall.
- **Bounded queue**: 512 entries pre-allocated, linear (not wrapping). Once full the hook **drops the newest** events rather than overwriting the oldest, because evicting an early `KEYDOWN` while its `KEYUP` survives would replay the release alone and strand that key logically down.
- **Thread safety**: Release/acquire pairing guarantees the main thread sees fully-written entries when reading the queue. Each of the three public functions is guarded by a `HookScope` RAII object, so any early return or exception still unhooks — a `WH_KEYBOARD_LL` hook that swallows every physical key can never outlive the call that installed it.

---

## Raw Input Monitoring API

Starts a background thread that listens for raw HID input events from connected devices (mice, keyboards) and delivers callbacks on the calling thread.

### Callback types

```cpp
typedef void (*mouse_move_callback)(uintptr_t device_handle, int32_t dx, int32_t dy);
typedef void (*mouse_button_callback)(uintptr_t device_handle, uint32_t button, bool is_down);
typedef void (*keyboard_callback)(uintptr_t device_handle, uint16_t vkey, bool is_down);
typedef void (*mouse_wheel_callback)(uintptr_t device_handle, int32_t wheel_delta, int32_t horizontal);
```

> **Important**: the `vkey` parameter of `keyboard_callback` is a Windows **Virtual-Key code**, *not* a
> `KeyCode` value. Convert with `key_code_to_vk()` before comparing — see
> [Key codes](#key-codes-raw-input-reports-virtual-key-not-hid-usage-id) below.

| Function | Return | Description |
|----------|--------|-------------|
| `start_input_tracking(mouse_move_callback, keyboard_callback, mouse_button_callback, mouse_wheel_callback)` | `bool` | Start raw input monitoring. **Not all callbacks tolerate `nullptr`** — see below. Returns `true` once the worker thread has created its message window and registered for raw input; `false` if either step failed — see below. |
| `stop_input_tracking()` | `void` | Stop raw input monitoring. Must be called to clean up the background thread. |
| `is_tracking()` | `bool` | Returns `true` if monitoring is active. |
| `register_raw_input(HWND hwnd)` | `bool` | Register a window to receive raw input messages. Required on some Windows versions. |
| `get_device_name(uintptr_t device_handle, wchar_t* name, uint32_t* name_length)` | `bool` | Get the human-readable name of a raw input device. `false` also signals "buffer too small" — `name_length` is then set to the required size. |

#### `nullptr` tolerance per callback

`start_input_tracking` does **not** accept `nullptr` uniformly. In [hid_raw_input_dll.cpp](hid-lib/src/core/hid_raw_input_dll.cpp) two of the four callbacks are wrapped in capturing lambdas before being handed to `start_tracking_impl`. A lambda converted to `std::function` is never empty, so the `if (mouse_callback_)` / `if (mouse_wheel_callback_)` guards in [input_tracker_impl.cpp](hid-lib/src/core/input_tracker_impl.cpp) are always true and the wrapper dereferences the null user pointer.

| Callback parameter | `nullptr` safe? | Why |
|--------------------|-----------------|-----|
| `mouse_move_callback` | **No — crashes** | Wrapped in a capturing lambda; the guard never sees an empty `std::function`. |
| `mouse_wheel_callback` | **No — crashes** | Wrapped in a capturing lambda; same as above. |
| `keyboard_callback` | Yes | Passed through raw; a null function pointer yields an empty `std::function`, so the guard is `false`. |
| `mouse_button_callback` | Yes | Passed through raw; same as above. |

> **Important**: If you do not need the mouse-move or mouse-wheel events, pass a no-op function rather than `nullptr`. Passing `nullptr` for either one will crash on the first matching raw input event.

This affects **direct C++ callers only**. The Python binding in [raw_input_bindings.cpp](hid-lib/src/bindings/raw_input_bindings.cpp) requires all four arguments and runs `PyCallable_Check` on each, raising `TypeError` for `None` or any non-callable, so a `nullptr` can never reach the DLL from Python.

##### Return value

`start_input_tracking` reports real startup success. `start_tracking_impl` hands the worker thread a `std::promise<bool>` and blocks on the matching future, so the call does not return until the worker has created its `HWND_MESSAGE` window and called `register_raw_input` on it. `true` means both succeeded and the message loop is running; `false` means one of them failed, in which case the worker is joined and the stored callbacks are cleared before returning, leaving no thread behind. `is_tracking()` agrees with the return value, so branching on the result is now correct.

### Polling functions (C++ linkage)

```cpp
// Returns {delta_x, delta_y} of the latest mouse movement since last poll.
// When called without arguments (Python) or via the no-arg overload (C++),
// returns the combined delta from all devices. When a device_handle is provided,
// returns the delta for that specific device only.
std::pair<long, long> get_mouse_delta();
std::pair<long, long> get_mouse_delta(uintptr_t device_handle);

// Returns a vector of currently pressed virtual-key codes.
std::vector<uint16_t> get_pressed_keys();
```

### Key codes: raw input reports Virtual-Key, not HID Usage ID

The library uses **two disjoint key numbering systems** and never converts between them at the
public API boundary. Comparing a value from one against a value from the other silently never
matches.

| Numbering system | Used by | `F8` is | Source |
|------------------|---------|---------|--------|
| Windows **Virtual-Key** code | `get_pressed_keys()` return values, `keyboard_callback`'s `vkey` parameter | `0x77` (`VK_F8`) | `raw->data.keyboard.VKey` is taken verbatim from `RAWKEYBOARD` in [input_tracker_impl.cpp](hid-lib/src/core/input_tracker_impl.cpp) with no conversion. |
| **USB HID Keyboard Page Usage ID** | `KeyCode` enum, `get_key_code_map()`, and every send function (`key_down` / `key_up` / `key_press` / `key_combo` / `key_seq`) | `0x41` (`KeyCode::F8`) | `KeyCode` values *are* the report bytes sent to the driver — see the enum comment in [hid_controller.h](hid-lib/include/hid_controller.h). |

| Consequence | Detail |
|-------------|--------|
| `KeyCode.F8 in get_pressed_keys()` is **always false** | `0x41 != 0x77`. This is a **silent** failure — no exception, no warning, the branch simply never fires. |
| Convert explicitly instead of comparing across systems | `vk_to_key_code()` / `key_code_to_vk()` are exported from the DLL (`.def` ordinals `@29` / `@30`) and reachable from Python. Both directions are implemented in [ib_key_intercept.cpp](hid-lib/src/core/ib_key_intercept.cpp). |
| What to do in Python | Call `key_code_to_vk(KeyCode.F8)` and compare the result against `get_pressed_keys()` values or a `keyboard_callback` argument. Keep `KeyCode` itself strictly for the send functions. |

*(Verified against the sources on 2026-09-05.)*

### Key code conversion API

Bridges the two numbering systems described above. Both functions return `0` for input they cannot map.

| Function | Return | Description |
|----------|--------|-------------|
| `vk_to_key_code(uint16_t vk)` | `KeyCode` | Convert a Windows Virtual-Key code to the matching USB HID Usage ID. Returns `static_cast<KeyCode>(0)` when `vk` has no HID equivalent. |
| `key_code_to_vk(KeyCode code)` | `uint16_t` | Convert a USB HID Usage ID to the matching Windows Virtual-Key code. Returns `0` when `code` has no VK equivalent. |

```python
import hid_controller as hid

TRIGGER_VK = hid.key_code_to_vk(hid.KeyCode.F8)   # 0x77, no hand-written literal needed
if TRIGGER_VK in hid.get_pressed_keys():
    ...
```

#### The three ambiguous modifiers

`key_code_to_vk` is not injective, because [hid_controller.h](hid-lib/include/hid_controller.h) defines three pairs of
same-valued enumerators — `SHIFT == LSHIFT` (`0xE1`), `CTRL == LCTRL` (`0xE0`), `ALT == LALT` (`0xE2`). Each pair has
two plausible Virtual-Key answers, and the function returns the **generic** one:

| `KeyCode` argument | Returned VK | Rejected alternative | Why |
|--------------------|-------------|----------------------|-----|
| `SHIFT` / `LSHIFT` | `VK_SHIFT` (`0x10`) | `VK_LSHIFT` (`0xA0`) | Raw input never reports the side-specific code. |
| `CTRL` / `LCTRL` | `VK_CONTROL` (`0x11`) | `VK_LCONTROL` (`0xA2`) | Same. |
| `ALT` / `LALT` | `VK_MENU` (`0x12`) | `VK_LMENU` (`0xA4`) | Same. |

[input_tracker_impl.cpp](hid-lib/src/core/input_tracker_impl.cpp) takes `raw->data.keyboard.VKey` verbatim, and
`RAWKEYBOARD` puts the generic `VK_SHIFT` / `VK_CONTROL` / `VK_MENU` in that field — it does not resolve left/right
there. Returning `VK_LSHIFT` would therefore produce a value that can never appear in `get_pressed_keys()` or a
`keyboard_callback` argument: a comparison that silently never matches, which is exactly the class of bug this API
exists to remove.

`RSHIFT` / `RCTRL` / `RALT` are unambiguous and map to `VK_RSHIFT` / `VK_RCONTROL` / `VK_RMENU`. Consequently
`vk_to_key_code(key_code_to_vk(KeyCode::LSHIFT))` yields `KeyCode::SHIFT`, not `LSHIFT` — the round trip is
value-preserving (both are `0xE1`) but not name-preserving.

#### Coverage

| Item | Detail |
|------|--------|
| `KeyCode` values with a VK mapping | 119 of the 120 enumerators. |
| The one exception | `KeyCode::CANCEL` (`0x9B`, HID "Keyboard Cancel") returns `0`. It is unreachable in the other direction too: `VK_CANCEL` (`0x03`, Control-Break) is not in the forward table, so the pair is symmetric — this enumerator simply has no counterpart in either table. |
| Function keys | `F1`–`F24` all map. Note `KeyCode::F13`–`F24` (`0x68`–`0x73`) are **not** contiguous with `F1`–`F12` (`0x3A`–`0x45`); both directions handle the two blocks separately. |

*(Verified against the sources on 2026-09-05.)*

### Python binding: GIL and callback exceptions

Applies to the `raw_input` extension module only; direct C++ callers are unaffected. Implemented in
[raw_input_bindings.cpp](hid-lib/src/bindings/raw_input_bindings.cpp) as of 2026-09-05.

| Behaviour | Detail |
|-----------|--------|
| `stop_input_tracking()` releases the GIL before joining | The call is wrapped in `Py_BEGIN_ALLOW_THREADS` / `Py_END_ALLOW_THREADS`, because `stop_input_tracking()` joins the worker thread while that worker's callback may be blocked in `PyGILState_Ensure()`. Holding the GIL across the join deadlocks both threads. Other Python threads therefore keep running during the join. |
| Callback exceptions do **not** propagate | An exception escaping your callback is reported through `PyErr_WriteUnraisable`, which prints `Exception ignored in: <your callback>` plus a traceback to `stderr` and then **clears** the exception. It never surfaces at the `start_input_tracking()` / `stop_input_tracking()` call site, and no return value indicates it. |
| Wrap your own callbacks in `try` / `except` | A worker-thread callback has no Python frame to propagate to. Without your own handler, a typo in a callback degrades to a `stderr` warning that is easy to miss while the surrounding script appears to run fine. |

---

## Logitech Driver API (internal)

Namespace `send`. These are internal components for sending reports via a Logitech-specific HID driver. They are not part of the public DLL export but are available to library consumers who link against the sources.

### `LogitechDriver`

| Member | Description |
|--------|-------------|
| `LogitechDriver()` | Constructor, initializes `device_` to `INVALID_HANDLE_VALUE`. |
| `~LogitechDriver()` | Destructor, calls `destroy()`. |
| `create()` | Open the Logitech device. Returns `true` on success. |
| `destroy()` | Close the device handle. |
| `report_mouse(const MouseReport& report)` | Send a mouse report via `DeviceIoControl`. |
| `report_keyboard(const KeyboardReport& report)` | Send a keyboard report via `DeviceIoControl`. |

**`MouseReport`** (5 bytes):

| Field | Type | Description |
|-------|------|-------------|
| `button_` / `button_byte_` | uint8_t | Button state (L/R/M/X1/X2 packed into bitfield). |
| `x_` | int8_t | X movement delta. |
| `y_` | int8_t | Y movement delta. |
| `wheel_` | int8_t | Wheel delta. |
| `unknown_t_` | int8_t | Reserved. |

**`KeyboardReport`** (8 bytes):

| Field | Type | Description |
|-------|------|-------------|
| `modifiers_` / `modifiers_byte_` | uint8_t | Modifier key state (LCtrl, LShift, LAlt, LGui, RCtrl, RShift, RAlt, RGui). |
| `reserved_` | uint8_t | Reserved. |
| `keys_[6]` | uint8_t[6] | Up to 6 simultaneously pressed keys. |

### `Logitech` (singleton)

| Static/Member | Description |
|---------------|-------------|
| `static Logitech& get_logitech_instance()` | Get the singleton instance. |
| `send_keyboard_report(KeyCode vk, bool down)` | Send a keyboard press or release. |
| `send_mouse_report(const MOUSEINPUT& mi)` | Send a mouse input report. |
| `release_all_mouse()` | Release all pressed mouse buttons. |
| `release_all_keys()` | Release all pressed keys. |

---

## Error Handling

Public DLL functions do **not** share a single return convention. Of the 30 exported declarations in [hid_controller.h](hid-lib/include/hid_controller.h):

| Return type | Count | Functions | Failure signal |
|-------------|-------|-----------|----------------|
| `bool` | 15 | All mouse movement/button and keyboard send functions, plus `start_input_tracking`, `is_tracking`, `register_raw_input`, `get_device_name` | `false`. Note `start_input_tracking` returns `false` only when the worker failed to create its window or register for raw input; `is_tracking` reports state, not failure. |
| `void` | 9 | `set_mouse_move_coefficient`, `auto_calibrate`, `disable_mouse_acceleration`, `enable_mouse_acceleration`, `release_all_keys`, `begin_key_intercept`, `end_key_intercept`, `discard_queued_keys`, `stop_input_tracking` | None — these cannot report failure. |
| `float` | 1 | `get_mouse_move_coefficient` | None — returns the current coefficient. |
| `KeyCode` | 1 | `vk_to_key_code` | `static_cast<KeyCode>(0)` for an unmappable Virtual-Key code. |
| `uint16_t` | 1 | `key_code_to_vk` | `0` for an unmappable `KeyCode`. |
| STL by value (`DLLAPI_CPP`) | 3 | `get_mouse_delta()`, `get_mouse_delta(uintptr_t)`, `get_pressed_keys()` | None — an empty/zero result is indistinguishable from "no input since last poll". |

`GetLastError()` is only meaningful where a `false` originated from a failing Win32 call (for example `register_raw_input`, which forwards the result of `RegisterRawInputDevices`). The library never calls `SetLastError()` itself, so do not rely on the thread error code after a failure in the send path.

---

## Build

The library is built with MSBuild + Visual Studio 2022 (C++17, Release|x64 only).

```bash
cd hid-lib
"<MSBuild.exe path>" hid_controller.sln -p:Configuration=Release -p:Platform=x64 -m
```

Output: `build/Release/hid_controller.dll` + headers in `include/`.

The solution contains four projects: `hid_controller` plus the three test executables
(`test_raw_input`, `test_mouse_wave`, `test_hid_controller`). Each test project carries a
`<ProjectReference>` to `hid_controller.vcxproj`, so the parallel flag `-m` is safe — MSBuild
derives the build order from those references.
