// logitech.cpp
#include "pch.h"
#include "logitech.h"

namespace send {

	// 构造函数：RAII初始化驱动
	Logitech::Logitech() {
		// 单例只构造一次，此处即「首次」诊断出口
		if (!driver_.create()) {
			OutputDebugStringA("罗技驱动打开失败,所有 HID 发送将返回 false\n");
		}
	}

	// 析构函数：RAII释放驱动
	Logitech::~Logitech() {
		release_all_keys();
		driver_.destroy();
	}

	// 获取单例
	Logitech& Logitech::get_logitech_instance() {
		static Logitech instance; // 延迟初始化，线程安全
		return instance;
	}

// 辅助函数
void update_mouse_button(LogitechDriver::MouseButton& btn, const MOUSEINPUT& mi) {
		// 左键
		if (mi.dwFlags & MOUSEEVENTF_LEFTDOWN) btn.LButton_ = true;
		if (mi.dwFlags & MOUSEEVENTF_LEFTUP)   btn.LButton_ = false;

		// 右键
		if (mi.dwFlags & MOUSEEVENTF_RIGHTDOWN) btn.RButton_ = true;
		if (mi.dwFlags & MOUSEEVENTF_RIGHTUP)   btn.RButton_ = false;

		// 中键
		if (mi.dwFlags & MOUSEEVENTF_MIDDLEDOWN) btn.MButton_ = true;
		if (mi.dwFlags & MOUSEEVENTF_MIDDLEUP)   btn.MButton_ = false;

		// X 按钮
		if (mi.dwFlags & MOUSEEVENTF_XDOWN) {
			if (mi.mouseData & XBUTTON1) btn.XButton1_ = true;
			if (mi.mouseData & XBUTTON2) btn.XButton2_ = true;
		}
		if (mi.dwFlags & MOUSEEVENTF_XUP) {
			if (mi.mouseData & XBUTTON1) btn.XButton1_ = false;
			if (mi.mouseData & XBUTTON2) btn.XButton2_ = false;
		}
	}

	// 发送鼠标报告（支持移动、滚轮、按键等事件）
	bool Logitech::send_mouse_report(const MOUSEINPUT& mi) {
		std::lock_guard lock(mouse_mutex_);

		// 处理鼠标移动
		if (mi.dwFlags & MOUSEEVENTF_MOVE) {
			mouse_report_.x_ = static_cast<int8_t>(mi.dx);
			mouse_report_.y_ = static_cast<int8_t>(mi.dy);
		}
		else {
			//鼠标移动状态不需要维护，清零
			mouse_report_.x_ = 0;
			mouse_report_.y_ = 0;
		}

		// 处理鼠标滚轮
		if (mi.dwFlags & MOUSEEVENTF_WHEEL) {
			mouse_report_.wheel_ = (static_cast<int32_t>(mi.mouseData) > 0) ? 1 : -1;
		}

		// 按键
		if (mi.dwFlags & (MOUSEEVENTF_LEFTDOWN | MOUSEEVENTF_LEFTUP |
			MOUSEEVENTF_RIGHTDOWN | MOUSEEVENTF_RIGHTUP |
			MOUSEEVENTF_MIDDLEDOWN | MOUSEEVENTF_MIDDLEUP |
			MOUSEEVENTF_XDOWN | MOUSEEVENTF_XUP))
		{
			update_mouse_button(mouse_report_.button_, mi);
		}

		return driver_.report_mouse(mouse_report_);
	}

	// USB usage 0xE0-0xE7 → set KeyboardModifiers bitfield
	static void set_modifier(LogitechDriver::KeyboardModifiers& m, uint8_t usage, bool down) {
		switch (usage) {
		case 0xE0: m.LCtrl_ = down; break;
		case 0xE4: m.RCtrl_ = down; break;
		case 0xE1: m.LShift_ = down; break;
		case 0xE5: m.RShift_ = down; break;
		case 0xE2: m.LAlt_ = down; break;
		case 0xE6: m.RAlt_ = down; break;
		case 0xE3: m.LGui_ = down; break;
		case 0xE7: m.RGui_ = down; break;
		}
	}

	// 发送键盘输入事件（支持修饰键状态更新）
	bool Logitech::send_keyboard_report(KeyCode vk, bool keydown) {
		std::lock_guard lock(keyboard_mutex_);

		auto usage = static_cast<uint8_t>(vk);

		// Modifier keys: USB usage IDs 0xE0-0xE7 → driver bitfield
		if (usage >= 0xE0 && usage <= 0xE7) {
			set_modifier(keyboard_report_.modifiers_, usage, keydown);
		}
		else {
			// Normal key: usage ID is the enum value itself
			if (keydown) {
				bool already_pressed = false;
				for (int i = 0; i < 6; i++) {
					if (keyboard_report_.keys_[i] == usage) {
						already_pressed = true;
						break;
					}
				}

				if (already_pressed) {
					return driver_.report_keyboard(keyboard_report_);
				}

				bool inserted = false;
				for (int i = 0; i < 6; i++) {
					if (keyboard_report_.keys_[i] == 0) {
						keyboard_report_.keys_[i] = usage;
						inserted = true;
						break;
					}
				}

				if (!inserted) {
					OutputDebugStringA("按键数量超过6个限制!\n");
				}
			}
			else {
				for (int i = 0; i < 6; i++) {
					if (keyboard_report_.keys_[i] == usage) {
						keyboard_report_.keys_[i] = 0;
						break;
					}
				}
			}
		}

		return driver_.report_keyboard(keyboard_report_);
	}

	//释放所有鼠标按键：清空鼠标 HID 报告并提交
	void Logitech::release_all_mouse() {
		std::lock_guard lock(mouse_mutex_);

		// 清空所有按钮状态
		mouse_report_.button_byte_ = 0;

		// 清空相对位移与滚轮
		mouse_report_.x_ = 0;
		mouse_report_.y_ = 0;
		mouse_report_.wheel_ = 0;

		// 发送全 0 鼠标报告（所有按钮抬起）
		driver_.report_mouse(mouse_report_);
	}

	//释放所有按下的键：清空 HID 报告并提交
	void Logitech::release_all_keys() {
		std::lock_guard lock(keyboard_mutex_);

		memset(&keyboard_report_.modifiers_, 0, sizeof(keyboard_report_.modifiers_));
		memset(keyboard_report_.keys_, 0, sizeof(keyboard_report_.keys_));

		// 发送全 0 HID 报告告诉系统"没有按键按下"
		driver_.report_keyboard(keyboard_report_);
	}



}
