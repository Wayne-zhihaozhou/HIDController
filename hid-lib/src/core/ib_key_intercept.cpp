// ib_key_intercept.cpp — Temporary key interception with queue & replay
// Intercepts physical keyboard input during critical sections (e.g.
// mouse_move_relative -> key_press -> mouse_move_relative sequence).
// Keys are queued and replayed once the critical section ends.
// Uses a lock-free bounded queue so the hook path is zero-lock, zero-alloc
// (~1ms high-frequency trigger friendly).
#include <windows.h>
#include <thread>
#include <atomic>
#include <mutex>
#include <array>
#include <algorithm>
#include <condition_variable>

#include "../include/hid_controller.h"
#include "key_intercept_internal.h"

// ==================== Programmatic send tracking ====================
// Ring buffer: (key, timestamp_ms). When the Logitech driver sends a key,
// it is recorded here. The LL hook checks this to distinguish our own
// programmatic output from physical input.

static constexpr int kRecentSendCapacity = 128;
static std::array<std::pair<KeyCode, DWORD>, kRecentSendCapacity> g_recent_sends;
static int g_recent_send_idx{0};
static std::mutex g_recent_send_mutex;

void on_programmatic_keyboard_send(KeyCode vk) {
    std::lock_guard<std::mutex> lock(g_recent_send_mutex);
    g_recent_sends[g_recent_send_idx % kRecentSendCapacity] = {vk, GetTickCount()};
    ++g_recent_send_idx;
}

static bool was_recently_sent(KeyCode vk) {
    std::lock_guard<std::mutex> lock(g_recent_send_mutex);
    DWORD now = GetTickCount();
    int count = (std::min)(g_recent_send_idx, kRecentSendCapacity);
    for (int i = 0; i < count; ++i) {
        int idx = (g_recent_send_idx - 1 - i) % kRecentSendCapacity;
        auto& entry = g_recent_sends[idx];
        if (entry.first == vk && (now - entry.second) < 100) {
            return true;
        }
    }
    return false;
}

static void reset_recent_sends() {
    std::lock_guard<std::mutex> lock(g_recent_send_mutex);
    g_recent_send_idx = 0;
}

// ==================== VK -> KeyCode (USB HID usage ID) ====================

DLLAPI KeyCode WINAPI vk_to_key_code(uint16_t vk) {
    if (vk >= 'A' && vk <= 'Z')
        return static_cast<KeyCode>(vk - 'A' + static_cast<uint16_t>(KeyCode::A));
    // Usage IDs run 1-9 then 0 (0x1E..0x27), so '0' cannot join the linear span:
    // vk - '0' + 0x1E shifted the whole row by one and mapped '9' onto NUM0.
    if (vk >= '1' && vk <= '9')
        return static_cast<KeyCode>(vk - '1' + static_cast<uint16_t>(KeyCode::NUM1));
    if (vk == '0')
        return KeyCode::NUM0;
    if (vk >= VK_F1 && vk <= VK_F12)
        return static_cast<KeyCode>(vk - VK_F1 + static_cast<uint16_t>(KeyCode::F1));
    // F13-F24 usage IDs are not contiguous with F1-F12 (0x68 vs 0x3A), so a
    // single VK_F1..VK_F24 span would land on SNAPSHOT/SCROLL_LOCK/PAUSE/...
    if (vk >= VK_F13 && vk <= VK_F24)
        return static_cast<KeyCode>(vk - VK_F13 + static_cast<uint16_t>(KeyCode::F13));

    switch (vk) {
    case VK_BACK:      return KeyCode::BACK;
    case VK_TAB:       return KeyCode::TAB;
    case VK_RETURN:    return KeyCode::ENTER;
    case VK_SHIFT:     return KeyCode::SHIFT;
    case VK_CONTROL:   return KeyCode::CTRL;
    case VK_MENU:      return KeyCode::ALT;
    case VK_PAUSE:     return KeyCode::PAUSE;
    case VK_CAPITAL:   return KeyCode::CAPS_LOCK;
    case VK_ESCAPE:    return KeyCode::ESCAPE;
    case VK_SPACE:     return KeyCode::SPACE;
    case VK_PRIOR:     return KeyCode::PRIOR;
    case VK_NEXT:      return KeyCode::NEXT;
    case VK_END:       return KeyCode::END;
    case VK_HOME:      return KeyCode::HOME;
    case VK_LEFT:      return KeyCode::LEFT;
    case VK_UP:        return KeyCode::UP;
    case VK_RIGHT:     return KeyCode::RIGHT;
    case VK_DOWN:      return KeyCode::DOWN;
    case VK_SNAPSHOT:  return KeyCode::SNAPSHOT;
    case VK_INSERT:    return KeyCode::INSERT;
    case VK_DELETE:    return KeyCode::DEL;
    case VK_LWIN:      return KeyCode::LWIN;
    case VK_RWIN:      return KeyCode::RWIN;
    case VK_APPS:      return KeyCode::APPS;
    case VK_NUMPAD0:   return KeyCode::NUMPAD0;
    case VK_NUMPAD1:   return KeyCode::NUMPAD1;
    case VK_NUMPAD2:   return KeyCode::NUMPAD2;
    case VK_NUMPAD3:   return KeyCode::NUMPAD3;
    case VK_NUMPAD4:   return KeyCode::NUMPAD4;
    case VK_NUMPAD5:   return KeyCode::NUMPAD5;
    case VK_NUMPAD6:   return KeyCode::NUMPAD6;
    case VK_NUMPAD7:   return KeyCode::NUMPAD7;
    case VK_NUMPAD8:   return KeyCode::NUMPAD8;
    case VK_NUMPAD9:   return KeyCode::NUMPAD9;
    case VK_MULTIPLY:  return KeyCode::MULTIPLY;
    case VK_ADD:       return KeyCode::ADD;
    case VK_SUBTRACT:  return KeyCode::SUBTRACT;
    case VK_DECIMAL:   return KeyCode::DECIMAL;
    case VK_DIVIDE:    return KeyCode::DIVIDE;
    case VK_NUMLOCK:   return KeyCode::NUM_LOCK;
    case VK_SCROLL:    return KeyCode::SCROLL_LOCK;
    case VK_LSHIFT:    return KeyCode::LSHIFT;
    case VK_RSHIFT:    return KeyCode::RSHIFT;
    case VK_LCONTROL:  return KeyCode::LCTRL;
    case VK_RCONTROL:  return KeyCode::RCTRL;
    case VK_LMENU:     return KeyCode::LALT;
    case VK_RMENU:     return KeyCode::RALT;
    case VK_OEM_1:     return KeyCode::OEM_1;
    case VK_OEM_PLUS:  return KeyCode::OEM_PLUS;
    case VK_OEM_COMMA: return KeyCode::OEM_COMMA;
    case VK_OEM_MINUS: return KeyCode::OEM_MINUS;
    case VK_OEM_PERIOD:return KeyCode::OEM_PERIOD;
    case VK_OEM_2:     return KeyCode::OEM_2;
    case VK_OEM_3:     return KeyCode::OEM_3;
    case VK_OEM_4:     return KeyCode::OEM_4;
    case VK_OEM_5:     return KeyCode::OEM_5;
    case VK_OEM_6:     return KeyCode::OEM_6;
    case VK_OEM_7:     return KeyCode::OEM_7;
    case VK_OEM_102:   return KeyCode::OEM_102;
    }
    return static_cast<KeyCode>(0);
}

// ==================== KeyCode (USB HID usage ID) -> VK ====================

// SHIFT/CTRL/ALT share their values with LSHIFT/LCTRL/LALT, so those three
// collisions resolve to the generic VK: input_tracker_impl.cpp hands the
// callback raw->data.keyboard.VKey verbatim, and RAWKEYBOARD reports
// VK_SHIFT/VK_CONTROL/VK_MENU there, never the side-specific code.
DLLAPI uint16_t WINAPI key_code_to_vk(KeyCode code) {
    uint16_t usage = static_cast<uint16_t>(code);

    if (usage >= static_cast<uint16_t>(KeyCode::A) && usage <= static_cast<uint16_t>(KeyCode::Z))
        return static_cast<uint16_t>('A' + (usage - static_cast<uint16_t>(KeyCode::A)));
    if (usage >= static_cast<uint16_t>(KeyCode::NUM1) && usage <= static_cast<uint16_t>(KeyCode::NUM9))
        return static_cast<uint16_t>('1' + (usage - static_cast<uint16_t>(KeyCode::NUM1)));
    if (usage >= static_cast<uint16_t>(KeyCode::F1) && usage <= static_cast<uint16_t>(KeyCode::F12))
        return static_cast<uint16_t>(VK_F1 + (usage - static_cast<uint16_t>(KeyCode::F1)));
    if (usage >= static_cast<uint16_t>(KeyCode::F13) && usage <= static_cast<uint16_t>(KeyCode::F24))
        return static_cast<uint16_t>(VK_F13 + (usage - static_cast<uint16_t>(KeyCode::F13)));

    switch (code) {
    case KeyCode::NUM0:       return '0';
    case KeyCode::BACK:       return VK_BACK;
    case KeyCode::TAB:        return VK_TAB;
    case KeyCode::ENTER:      return VK_RETURN;
    case KeyCode::SHIFT:      return VK_SHIFT;
    case KeyCode::CTRL:       return VK_CONTROL;
    case KeyCode::ALT:        return VK_MENU;
    case KeyCode::PAUSE:      return VK_PAUSE;
    case KeyCode::CAPS_LOCK:  return VK_CAPITAL;
    case KeyCode::ESCAPE:     return VK_ESCAPE;
    case KeyCode::SPACE:      return VK_SPACE;
    case KeyCode::PRIOR:      return VK_PRIOR;
    case KeyCode::NEXT:       return VK_NEXT;
    case KeyCode::END:        return VK_END;
    case KeyCode::HOME:       return VK_HOME;
    case KeyCode::LEFT:       return VK_LEFT;
    case KeyCode::UP:         return VK_UP;
    case KeyCode::RIGHT:      return VK_RIGHT;
    case KeyCode::DOWN:       return VK_DOWN;
    case KeyCode::SNAPSHOT:   return VK_SNAPSHOT;
    case KeyCode::INSERT:     return VK_INSERT;
    case KeyCode::DEL:        return VK_DELETE;
    case KeyCode::LWIN:       return VK_LWIN;
    case KeyCode::RWIN:       return VK_RWIN;
    case KeyCode::APPS:       return VK_APPS;
    case KeyCode::NUMPAD0:    return VK_NUMPAD0;
    case KeyCode::NUMPAD1:    return VK_NUMPAD1;
    case KeyCode::NUMPAD2:    return VK_NUMPAD2;
    case KeyCode::NUMPAD3:    return VK_NUMPAD3;
    case KeyCode::NUMPAD4:    return VK_NUMPAD4;
    case KeyCode::NUMPAD5:    return VK_NUMPAD5;
    case KeyCode::NUMPAD6:    return VK_NUMPAD6;
    case KeyCode::NUMPAD7:    return VK_NUMPAD7;
    case KeyCode::NUMPAD8:    return VK_NUMPAD8;
    case KeyCode::NUMPAD9:    return VK_NUMPAD9;
    case KeyCode::MULTIPLY:   return VK_MULTIPLY;
    case KeyCode::ADD:        return VK_ADD;
    case KeyCode::SUBTRACT:   return VK_SUBTRACT;
    case KeyCode::DECIMAL:    return VK_DECIMAL;
    case KeyCode::DIVIDE:     return VK_DIVIDE;
    case KeyCode::NUM_LOCK:   return VK_NUMLOCK;
    case KeyCode::SCROLL_LOCK:return VK_SCROLL;
    case KeyCode::RSHIFT:     return VK_RSHIFT;
    case KeyCode::RCTRL:      return VK_RCONTROL;
    case KeyCode::RALT:       return VK_RMENU;
    case KeyCode::OEM_1:      return VK_OEM_1;
    case KeyCode::OEM_PLUS:   return VK_OEM_PLUS;
    case KeyCode::OEM_COMMA:  return VK_OEM_COMMA;
    case KeyCode::OEM_MINUS:  return VK_OEM_MINUS;
    case KeyCode::OEM_PERIOD: return VK_OEM_PERIOD;
    case KeyCode::OEM_2:      return VK_OEM_2;
    case KeyCode::OEM_3:      return VK_OEM_3;
    case KeyCode::OEM_4:      return VK_OEM_4;
    case KeyCode::OEM_5:      return VK_OEM_5;
    case KeyCode::OEM_6:      return VK_OEM_6;
    case KeyCode::OEM_7:      return VK_OEM_7;
    case KeyCode::OEM_102:    return VK_OEM_102;
    default:                  break;
    }
    return 0;
}

// ==================== Intercept queue ====================
// Lock-free single-producer (hook thread) / single-consumer (main thread).
// Bounded, drop-newest: once full the hook stops recording rather than
// wrapping, so slot i always holds the i-th intercepted event for the whole
// intercept window and the drain in end_key_intercept can read 0..count-1.
// Drop-newest (not overwrite-oldest) because a replay that silently lost the
// *earliest* events can strand a key logically down: the KEYDOWN gets evicted
// while its KEYUP survives and replays alone.

static std::atomic<bool> g_intercept_enabled{false};

static constexpr int kInterceptQueueSize = 512;
struct InterceptEntry {
    KeyCode code;
    bool is_down;
};
static InterceptEntry g_intercept_queue[kInterceptQueueSize];
static std::atomic<int> g_intercept_count{0};

static void reset_intercept_queue() noexcept {
    g_intercept_count.store(0, std::memory_order_release);
}

// ==================== WH_KEYBOARD_LL hook ====================

static HHOOK g_keyboard_hook = nullptr;
static std::thread g_hook_thread;
static DWORD g_hook_thread_id = 0;
static std::atomic<bool> g_hook_running{false};
static std::atomic<bool> g_hook_ready{false};
static std::mutex g_hook_start_mutex;
static std::condition_variable g_hook_start_cv;

static LRESULT CALLBACK ll_keyboard_proc(int code, WPARAM wParam, LPARAM lParam) {
    if (code < HC_ACTION)
        return CallNextHookEx(nullptr, code, wParam, lParam);

    // 不在拦截窗口内 -> 放行
    if (!g_intercept_enabled.load(std::memory_order_relaxed))
        return CallNextHookEx(nullptr, code, wParam, lParam);

    KBDLLHOOKSTRUCT* kb = reinterpret_cast<KBDLLHOOKSTRUCT*>(lParam);
    uint16_t vk = static_cast<uint16_t>(kb->vkCode);
    if (vk == 0)
        return CallNextHookEx(nullptr, code, wParam, lParam);

    KeyCode kc = vk_to_key_code(vk);

    // 跳过自己的程序发送
    if (was_recently_sent(kc))
        return CallNextHookEx(nullptr, code, wParam, lParam);

    // 入队：满了就丢弃新的，已写入的槽位不会被覆盖
    int slot = g_intercept_count.load(std::memory_order_relaxed);
    if (slot < kInterceptQueueSize) {
        g_intercept_queue[slot] = {kc, (wParam == WM_KEYDOWN || wParam == WM_SYSKEYDOWN)};
        g_intercept_count.store(slot + 1, std::memory_order_release);
    }

    return 1; // 拦截
}

// ==================== Hook message loop ====================

static void hook_message_loop() {
    g_hook_thread_id = GetCurrentThreadId();

    HMODULE hmod_dll = nullptr;
    GetModuleHandleEx(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
                      (LPCTSTR)ll_keyboard_proc, &hmod_dll);
    g_keyboard_hook = SetWindowsHookEx(WH_KEYBOARD_LL, ll_keyboard_proc,
                                       hmod_dll, 0);

    // Publish the failure before waking start_hook, so it observes the final
    // g_hook_running value rather than the pre-install one. The store+notify
    // holds the mutex: notifying outside it can slip into the window between
    // start_hook's predicate check and its enqueue on the cv, hanging it.
    if (!g_keyboard_hook)
        g_hook_running.store(false);
    {
        std::lock_guard<std::mutex> lock(g_hook_start_mutex);
        g_hook_ready.store(true);
    }
    g_hook_start_cv.notify_one();

    if (!g_keyboard_hook)
        return;

    MSG msg;
    while (g_hook_running.load() && GetMessage(&msg, nullptr, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessage(&msg);
    }

    if (g_keyboard_hook) {
        UnhookWindowsHookEx(g_keyboard_hook);
        g_keyboard_hook = nullptr;
    }
    g_hook_running.store(false);
}

// ==================== Hook lifecycle ====================

static void stop_hook();

static bool start_hook() {
    if (g_hook_running.load()) return true;
    // Reap the thread left behind by a previous failed install; assigning over
    // a still-joinable std::thread calls std::terminate.
    stop_hook();
    g_hook_ready.store(false);
    g_hook_running.store(true);
    g_hook_thread = std::thread(hook_message_loop);
    {
        std::unique_lock<std::mutex> lock(g_hook_start_mutex);
        g_hook_start_cv.wait(lock, [] { return g_hook_ready.load(); });
    }
    if (!g_hook_running.load()) {
        stop_hook();
        return false;
    }
    return true;
}

static void stop_hook() {
    if (!g_hook_thread.joinable()) return;
    g_hook_running.store(false);
    if (g_hook_thread_id != 0) {
        PostThreadMessage(g_hook_thread_id, WM_QUIT, 0, 0);
    }
    g_hook_thread.join();
    g_hook_thread_id = 0;
    reset_recent_sends();
}

// Owns the installed hook for a scope. begin_key_intercept hands ownership on
// to the matching end_key_intercept / discard_queued_keys via disarm(); every
// other way out of those three functions — early return, or a throw out of
// start_hook or the replay — runs stop_hook() here, so a WH_KEYBOARD_LL hook
// that swallows every physical key can never outlive the call that installed it.
class HookScope {
public:
    HookScope() noexcept = default;
    ~HookScope() {
        if (!is_armed_) return;
        // A throwing destructor would terminate, and no exception may cross the
        // DLL boundary anyway.
        try {
            stop_hook();
        } catch (...) {
        }
    }
    HookScope(const HookScope&) = delete;
    HookScope& operator=(const HookScope&) = delete;

    void unhook_now() {
        stop_hook();
        is_armed_ = false;
    }
    void disarm() noexcept { is_armed_ = false; }

private:
    bool is_armed_{true};
};

// ==================== Public API ====================

DLLAPI void WINAPI begin_key_intercept() {
    try {
        HookScope hook;
        if (!start_hook()) return;
        g_intercept_enabled.store(true, std::memory_order_release);
        hook.disarm();
    } catch (...) {
    }
}

DLLAPI void WINAPI end_key_intercept() {
    g_intercept_enabled.store(false, std::memory_order_release);

    try {
        HookScope hook;
        // 卸钩子必须早于重放：重放走 key_down / key_up，钩子还装着时它们会被
        // 自己的 LL 钩子看到；更要紧的是重放一旦抛异常，钩子就再也卸不掉，
        // 用户会被永久锁在键盘外。
        hook.unhook_now();

        // 钩子线程已 join，生产者不复存在，0..count-1 这些槽位不会再变动。
        // 先清计数再重放：重放中途抛异常时残留条目不会被下一次调用重放两遍。
        const int count = g_intercept_count.load(std::memory_order_acquire);
        reset_intercept_queue();

        for (int i = 0; i < count; ++i) {
            const InterceptEntry& ev = g_intercept_queue[i];
            if (ev.is_down)
                key_down(ev.code);
            else
                key_up(ev.code);
        }
    } catch (...) {
    }
}

DLLAPI void WINAPI discard_queued_keys() {
    g_intercept_enabled.store(false, std::memory_order_release);

    try {
        HookScope hook;
        reset_intercept_queue();
    } catch (...) {
    }
}
