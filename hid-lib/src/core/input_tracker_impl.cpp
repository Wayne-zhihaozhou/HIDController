// input_tracker_impl.cpp — Pure C++ input tracking implementation (no pybind11)
// HIDController project — Windows RAW INPUT API keyboard and mouse event detection
#include "input_tracker_internal.h"
#include "../include/hid_controller.h"
#include <unordered_map>
#include <future>

// ==================== Global state ====================
static std::atomic<bool> running_{false};
static std::thread worker_thread_;
static std::atomic<DWORD> worker_thread_id_{0};

struct TrackerCallbacks {
    mouse_move_fn mouse_move;
    keyboard_fn key;
    mouse_button_fn mouse_button;
    mouse_wheel_fn mouse_wheel;
};

static std::mutex callback_mutex_;
static TrackerCallbacks callbacks_;

static std::mutex delta_mutex_;
static std::unordered_map<uintptr_t, std::pair<long, long>> device_deltas_;

static std::mutex key_mutex_;
static std::set<uint16_t> pressed_keys_;

static constexpr wchar_t kWindowClassName[] = L"HIDInputTrackerClass";

// stop_tracking_impl can clear the callbacks while a dispatch is in flight, so the
// window proc works off a copy that keeps every target alive for the whole call.
static TrackerCallbacks snapshot_callbacks() {
    std::lock_guard<std::mutex> lock(callback_mutex_);
    return callbacks_;
}

// ==================== Device Name Query ====================

std::wstring get_device_name_impl(uintptr_t device_handle) {
    HANDLE device = reinterpret_cast<HANDLE>(device_handle);
    if (device == INVALID_HANDLE_VALUE || device == nullptr)
        return L"";

    // First get the required buffer size
    UINT buffer_size = 0;
    if (!GetRawInputDeviceInfoW(device, RIDI_DEVICENAME, nullptr, &buffer_size))
        return L"";

    // buffer_size includes null terminator
    if (buffer_size == 0 || buffer_size > 1024)
        return L"";

    std::wstring name(buffer_size, L'\0');
    UINT size = buffer_size;
    if (GetRawInputDeviceInfoW(device, RIDI_DEVICENAME, &name.front(), &size) == 0)
        return L"";

    // Strip trailing nulls
    while (!name.empty() && name.back() == L'\0')
        name.pop_back();
    return name;
}

// ==================== Window Procedure ====================

static LRESULT CALLBACK wnd_proc(HWND hwnd, UINT msg, WPARAM wParam, LPARAM lParam) {
	if (msg == WM_INPUT) {
		UINT size = 0;
		GetRawInputData((HRAWINPUT)lParam, RID_INPUT, nullptr, &size, sizeof(RAWINPUTHEADER));

		if (size > 0) {
			std::vector<BYTE> buffer(size);
			if (GetRawInputData((HRAWINPUT)lParam, RID_INPUT, buffer.data(), &size, sizeof(RAWINPUTHEADER)) == size) {
				RAWINPUT* raw = reinterpret_cast<RAWINPUT*>(buffer.data());
				TrackerCallbacks cbs = snapshot_callbacks();

				if (raw->header.dwType == RIM_TYPEMOUSE) {
					const RAWMOUSE& mouse = raw->data.mouse;
					long dx = mouse.lLastX;
					long dy = mouse.lLastY;
					uintptr_t device_handle = reinterpret_cast<uintptr_t>(raw->header.hDevice);

					{
						std::lock_guard<std::mutex> lock(delta_mutex_);
						auto& d = device_deltas_[device_handle];
						d.first += dx;
						d.second += dy;
					}

					if (cbs.mouse_move && (dx != 0 || dy != 0)) {
						cbs.mouse_move(device_handle, dx, dy);
					}

					#define CHECK_BTN(flag, num, pressed) \
						if (mouse.usButtonFlags & flag) { \
							if (cbs.mouse_button) cbs.mouse_button(device_handle, num, (pressed)); \
						}
					CHECK_BTN(RI_MOUSE_LEFT_BUTTON_DOWN, 1, true)
					CHECK_BTN(RI_MOUSE_LEFT_BUTTON_UP, 1, false)
					CHECK_BTN(RI_MOUSE_RIGHT_BUTTON_DOWN, 2, true)
					CHECK_BTN(RI_MOUSE_RIGHT_BUTTON_UP, 2, false)
					CHECK_BTN(RI_MOUSE_MIDDLE_BUTTON_DOWN, 3, true)
					CHECK_BTN(RI_MOUSE_MIDDLE_BUTTON_UP, 3, false)

					// XButton1/XButton2
					CHECK_BTN(RI_MOUSE_BUTTON_4_DOWN, 4, true)
					CHECK_BTN(RI_MOUSE_BUTTON_4_UP, 4, false)
					CHECK_BTN(RI_MOUSE_BUTTON_5_DOWN, 5, true)
					CHECK_BTN(RI_MOUSE_BUTTON_5_UP, 5, false)

					auto to_signed = [](WORD w) -> int32_t {
						return (w > 32767) ? (static_cast<int32_t>(w) - 65536) : static_cast<int32_t>(w);
					};

					// Vertical wheel
					if (mouse.usButtonFlags & RI_MOUSE_WHEEL) {
						if (cbs.mouse_wheel) {
							cbs.mouse_wheel(device_handle, to_signed(mouse.usButtonData), 0);
						}
					}

					// Horizontal wheel (Windows 8+)
					if (mouse.usButtonFlags & RI_MOUSE_HWHEEL) {
						if (cbs.mouse_wheel) {
							cbs.mouse_wheel(device_handle, to_signed(mouse.usButtonData), 1);
						}
					}
				}
				else if (raw->header.dwType == RIM_TYPEKEYBOARD) {
					uint16_t vkey = raw->data.keyboard.VKey;
					bool is_down = !(raw->data.keyboard.Flags & RI_KEY_BREAK);
					uintptr_t device_handle = reinterpret_cast<uintptr_t>(raw->header.hDevice);

					{
						std::lock_guard<std::mutex> lock(key_mutex_);
						if (is_down) pressed_keys_.insert(vkey);
						else pressed_keys_.erase(vkey);
					}

					if (cbs.key) {
						cbs.key(device_handle, vkey, is_down);
					}

				}
			}
		}
		return 0;
	}
	return DefWindowProc(hwnd, msg, wParam, lParam);
}

// ==================== Message Loop ====================

static void message_loop(std::promise<bool> ready) {
	worker_thread_id_.store(GetCurrentThreadId());

	WNDCLASSW wc = {};
	wc.lpfnWndProc = wnd_proc;
	wc.hInstance = GetModuleHandle(nullptr);
	wc.lpszClassName = kWindowClassName;
	RegisterClassW(&wc);

	HWND hwnd = CreateWindowExW(0, kWindowClassName, L"HIDInputTrackerWindow", 0,
								0, 0, 0, 0, HWND_MESSAGE, nullptr, wc.hInstance, nullptr);

	// CreateWindowExW already created this thread's message queue, so the thread id
	// handed to the main thread below is safe to PostThreadMessage to.
	bool ok = (hwnd != nullptr) && register_raw_input(hwnd);
	ready.set_value(ok);

	if (ok) {
		MSG msg;
		while (running_ && GetMessage(&msg, nullptr, 0, 0)) {
			TranslateMessage(&msg);
			DispatchMessage(&msg);
		}
	}

	if (hwnd) DestroyWindow(hwnd);
	UnregisterClassW(kWindowClassName, wc.hInstance);
	worker_thread_id_.store(0);
}

// ==================== Public API ====================

bool start_tracking_impl(mouse_move_fn mc, keyboard_fn kc, mouse_button_fn mbc, mouse_wheel_fn mwc) {
	if (running_) return true;
	{
		std::lock_guard<std::mutex> lock(callback_mutex_);
		callbacks_ = {std::move(mc), std::move(kc), std::move(mbc), std::move(mwc)};
	}
	running_ = true;

	std::promise<bool> ready;
	std::future<bool> ready_future = ready.get_future();
	worker_thread_ = std::thread(message_loop, std::move(ready));

	if (ready_future.get()) return true;

	running_ = false;
	if (worker_thread_.joinable()) worker_thread_.join();
	{
		std::lock_guard<std::mutex> lock(callback_mutex_);
		callbacks_ = {};
	}
	return false;
}

void stop_tracking_impl() {
	running_ = false;
	// WM_QUIT must be posted to the thread queue: the window proc has no WM_CLOSE
	// handler, so a window message would never break GetMessage out of its wait.
	DWORD tid = worker_thread_id_.load();
	if (tid != 0) PostThreadMessage(tid, WM_QUIT, 0, 0);
	if (worker_thread_.joinable()) worker_thread_.join();

	{
		std::lock_guard<std::mutex> lock(callback_mutex_);
		callbacks_ = {};
	}
	{
		std::lock_guard<std::mutex> lock(delta_mutex_);
		device_deltas_.clear();
	}
	{
		std::lock_guard<std::mutex> lock(key_mutex_);
		pressed_keys_.clear();
	}
}

bool is_tracking_impl() {
	return running_.load();
}

std::pair<long, long> get_mouse_delta_impl(uintptr_t device_handle) {
	std::lock_guard<std::mutex> lock(delta_mutex_);
	if (device_handle == 0) {
		long total_dx = 0, total_dy = 0;
		for (auto& [_, d] : device_deltas_) {
			total_dx += d.first;
			total_dy += d.second;
		}
		device_deltas_.clear();
		return {total_dx, total_dy};
	}
	auto it = device_deltas_.find(device_handle);
	if (it == device_deltas_.end()) {
		return {0, 0};
	}
	auto dx = it->second.first;
	auto dy = it->second.second;
	it->second = {0, 0};
	return {dx, dy};
}

std::vector<uint16_t> get_pressed_keys_impl() {
	std::lock_guard<std::mutex> lock(key_mutex_);
	std::vector<uint16_t> keys(pressed_keys_.begin(), pressed_keys_.end());
	return keys;
}
