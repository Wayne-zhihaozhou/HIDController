// ib_send_mouse.cpp - Logitech mouse control
#include "pch.h"
#include "logitech.h"

// 全局系数缓存
static float mouse_move_coefficient_ = 1.0f;
static int original_params_[3];
static int original_speed_;
static bool mouse_settings_backed_up_ = false;

DLLAPI float WINAPI get_mouse_move_coefficient() {
	return mouse_move_coefficient_;
}

static bool backup_mouse_settings() {
	if (!SystemParametersInfo(SPI_GETMOUSE, 0, original_params_, 0)) return false;
	if (!SystemParametersInfo(SPI_GETMOUSESPEED, 0, &original_speed_, 0)) return false;
	mouse_settings_backed_up_ = true;
	return true;
}

static bool send_mouse_input_bulk(const MOUSEINPUT* inputs, uint32_t count) {
	auto& logitech = send::Logitech::get_logitech_instance();
	for (uint32_t i = 0; i < count; ++i) {
		if (!logitech.send_mouse_report(inputs[i])) return false;
	}
	return true;
}

struct MouseMapping {
	DWORD down;
	DWORD up;
	DWORD data;
};

static constexpr MouseMapping kMappings[] = {
	{MOUSEEVENTF_LEFTDOWN,   MOUSEEVENTF_LEFTUP,   0},      // LEFT   = 1
	{MOUSEEVENTF_RIGHTDOWN,  MOUSEEVENTF_RIGHTUP,  0},      // RIGHT  = 2
	{MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP, 0},      // MIDDLE = 3
	{MOUSEEVENTF_XDOWN,      MOUSEEVENTF_XUP,      0x0001}, // X1     = 4
	{MOUSEEVENTF_XDOWN,      MOUSEEVENTF_XUP,      0x0002}, // X2     = 5
};

static const MouseMapping* lookup(MouseButton button) {
	auto idx = static_cast<uint16_t>(button);
	if (idx < 1 || idx > 5) return nullptr;
	return &kMappings[idx - 1];
}

// float→int32_t is UB when the value is out of range or NaN; x64 silently yields
// INT32_MIN, which then drives a bogus split instead of the requested motion.
static int32_t saturate_to_int32(float v) {
    if (std::isnan(v)) return 0;
    if (v >= 2147483648.0f) return INT32_MAX;  // 2^31 = first float above INT32_MAX
    if (v <= -2147483648.0f) return INT32_MIN;
    return static_cast<int32_t>(v);
}

static int32_t saturate_to_int32(int64_t v) {
    if (v > INT32_MAX) return INT32_MAX;
    if (v < INT32_MIN) return INT32_MIN;
    return static_cast<int32_t>(v);
}

// 将大数值拆分为多个 HID 兼容的步进报告
template<typename F>
static bool step_reports(int32_t total_dx, int32_t total_dy, int32_t max_step, F&& fill) {
    // Split on absolute values then apply sign: the remainder stays non-negative and
    // sum(delta[i]) == total exactly. int64_t because |INT32_MIN| and the
    // abs + max_step - 1 numerator both overflow int32_t.
    const bool neg_dx = total_dx < 0;
    const bool neg_dy = total_dy < 0;
    const int64_t abs_dx = neg_dx ? -static_cast<int64_t>(total_dx) : total_dx;
    const int64_t abs_dy = neg_dy ? -static_cast<int64_t>(total_dy) : total_dy;
    const int64_t step = max_step;

    int64_t steps = (std::max)(
        (abs_dx + step - 1) / step,
        (abs_dy + step - 1) / step);
    if (steps < 1) steps = 1;

    const int64_t base_dx = abs_dx / steps;
    const int64_t rem_dx = abs_dx % steps;
    const int64_t base_dy = abs_dy / steps;
    const int64_t rem_dy = abs_dy % steps;

    std::vector<MOUSEINPUT> reports;
    reports.reserve(static_cast<size_t>(steps));
    for (int64_t i = 0; i < steps; ++i) {
        int32_t delta_x = static_cast<int32_t>(base_dx + (i < rem_dx ? 1 : 0));
        int32_t delta_y = static_cast<int32_t>(base_dy + (i < rem_dy ? 1 : 0));
        if (neg_dx) delta_x = -delta_x;
        if (neg_dy) delta_y = -delta_y;

        MOUSEINPUT mi{};
        fill(mi, delta_x, delta_y);
        reports.push_back(mi);
    }
    return send_mouse_input_bulk(reports.data(), static_cast<uint32_t>(reports.size()));
}

DLLAPI bool WINAPI mouse_down(MouseButton button) {
	auto m = lookup(button);
	if (!m) return false;
	MOUSEINPUT mi{};
	mi.dwFlags = m->down;
	mi.mouseData = m->data;
	return send_mouse_input_bulk(&mi, 1);
}

DLLAPI bool WINAPI mouse_up(MouseButton button) {
	auto m = lookup(button);
	if (!m) return false;
	MOUSEINPUT mi{};
	mi.dwFlags = m->up;
	mi.mouseData = m->data;
	return send_mouse_input_bulk(&mi, 1);
}

DLLAPI bool WINAPI mouse_click(MouseButton button) {
	auto m = lookup(button);
	if (!m) return false;
	MOUSEINPUT inputs[2]{};
	inputs[0].dwFlags = m->down;
	inputs[0].mouseData = m->data;
	inputs[1].dwFlags = m->up;
	inputs[1].mouseData = m->data;
	return send_mouse_input_bulk(inputs, 2);
}

DLLAPI bool WINAPI mouse_move_relative(int32_t dx, int32_t dy) {
	float coeff = get_mouse_move_coefficient();
	// round() to avoid truncation loss (e.g. 50*0.9804 = 49.02 → 49)
	dx = saturate_to_int32(std::round(dx * coeff));
	dy = saturate_to_int32(std::round(dy * coeff));

	// 127 = int8_t upper bound; 128 would wrap to -128 in the HID report and reverse direction
	return step_reports(dx, dy, 127, [](MOUSEINPUT& mi, int32_t sx, int32_t sy) {
		mi.dx = sx; mi.dy = sy; mi.dwFlags = MOUSEEVENTF_MOVE;
	});
}

DLLAPI bool WINAPI mouse_move_absolute(uint32_t target_x, uint32_t target_y) {
	//高频连续调用MouseMoveAbsolute函数,GetCursorPos(&current_pos)中的数据来不及更新,因此计算的偏移会有偏差
	POINT current_pos;
	if (!GetCursorPos(&current_pos)) {
		return false;
	}

	// int64_t: uint32_t target minus a signed cursor coordinate overflows int32_t
	int32_t dx = saturate_to_int32(static_cast<int64_t>(target_x) - current_pos.x);
	int32_t dy = saturate_to_int32(static_cast<int64_t>(target_y) - current_pos.y);

	return mouse_move_relative(dx, dy);
}

DLLAPI bool WINAPI mouse_wheel(int32_t movement) {
	return step_reports(movement, 0, 120, [](MOUSEINPUT& mi, int32_t delta, int32_t) {
		mi.mouseData = static_cast<DWORD>(delta); mi.dwFlags = MOUSEEVENTF_WHEEL;
	});
}

DLLAPI void WINAPI set_mouse_move_coefficient(float coefficient) {
	mouse_move_coefficient_ = coefficient;
}

DLLAPI void WINAPI auto_calibrate() {
	const int32_t k_test_dx = 300;
	const int32_t k_test_dy = 0;

	// 1. 保存用户当前鼠标位置
	POINT user_pos;
	GetCursorPos(&user_pos);

	// 2. 移动鼠标到初始校准位置
	SetCursorPos(0, 0);
	POINT start_pos;
	GetCursorPos(&start_pos);

	// 3. 重置自动系数
	set_mouse_move_coefficient(1.0f);

	// 4. 原始移动
	mouse_move_relative(k_test_dx, k_test_dy);
	Sleep(1);

	// 获取实际鼠标位置
	POINT end_pos;
	GetCursorPos(&end_pos);

	// 检查鼠标是否移到屏幕边界
	if (end_pos.x >= GetSystemMetrics(SM_CXSCREEN) - 1) {
		printf("鼠标灵敏度过高,自动校准失败,请手动设置系数\n");
		SetCursorPos(user_pos.x, user_pos.y);
		return;
	}

	// 5. 计算实际偏移
	int32_t moved_x = end_pos.x - start_pos.x;

	// 6. 计算系数
	float coeff_x = (moved_x != 0) ? static_cast<float>(k_test_dx) / moved_x : 1.0f;

	// 7. 还原用户鼠标位置
	SetCursorPos(user_pos.x, user_pos.y);

	// 8. 保存系数
	set_mouse_move_coefficient(coeff_x);
	printf("自动校准成功,系数为%f\n", coeff_x);
}

DLLAPI void WINAPI disable_mouse_acceleration() {
	if (!backup_mouse_settings()) {
		printf("读取当前鼠标设置失败,未改动系统设置\n");
		return;
	}
	// 禁用鼠标加速(系统设置)
	int mouseParams[3] = { 0, 0, 0 };
	SystemParametersInfo(SPI_SETMOUSE, 0, mouseParams, SPIF_SENDCHANGE);
	int speed = 10;//（范围 1-20）
	SystemParametersInfo(SPI_SETMOUSESPEED, 0, &speed, SPIF_SENDCHANGE);
	printf("禁用鼠标加速成功\n");
}

DLLAPI void WINAPI enable_mouse_acceleration() {
	if (!mouse_settings_backed_up_) {
		printf("尚未备份鼠标设置,拒绝恢复(须先调用 disable_mouse_acceleration)\n");
		return;
	}
	SystemParametersInfo(SPI_SETMOUSE, 0, original_params_, SPIF_SENDCHANGE);
	SystemParametersInfo(SPI_SETMOUSESPEED, 0, &original_speed_, SPIF_SENDCHANGE);
	printf("恢复鼠标设置成功\n");
}
