# Naming Conventions

This document applies to all C++ and Python code in the HIDController project, including public APIs, internal implementations, and test code. **All code must strictly follow these conventions**, which take priority over any external reference documents.

---

## C++ 命名规范

| 类别 | 风格 | 示例 |
|---|---|---|
| 类 / 结构体 / 枚举类型 | `PascalCase` | `LogitechDriver`, `MouseButton` |
| 函数（成员函数、自由函数） | `snake_case` | `send_mouse_report()`, `get_pressed_keys()` |
| 局部变量 / 函数参数 | `snake_case` | `device_handle`, `wheel_delta` |
| 非静态成员变量 | `snake_case_` 后缀 | `device_`, `mouse_report_` |
| 文件作用域 `static` 变量 | `g_snake_case` | `g_keyboard_hook`, `g_intercept_queue` |
| 静态成员变量（编译期常量） | `kPascalCase` | `kMaxConnections` |
| 常量 / `constexpr` 变量 | `kPascalCase` | `kInterceptQueueSize`, `kWindowClassName` |
| 宏 | `UPPER_SNAKE_CASE` | `DLLAPI`, `KEY_CODE_ENTRY` |
| 命名空间 | `snake_case` | `send` |
| 模板参数 | `PascalCase` | `typename Report` |
| 枚举值（枚举类） | `UPPER_SNAKE_CASE` | `MouseButton::LEFT`, `KeyCode::CAPS_LOCK` |
| 异常类型 | `PascalCase` + `Error`/`Exception` | `NetworkError`, `ParseException` |
| 回调类型别名 | `snake_case` + `_callback` 后缀 | `mouse_move_callback`, `keyboard_callback` |
| Concept（C++20） | `PascalCase` | `Readable` |
| 测试用例名 | `snake_case` | `test_mouse_click`, `test_key_combo` |
| 源文件 / 头文件 | `snake_case.cpp` / `.h` | `input_tracker_impl.cpp`, `hid_controller.h` |
| C++ 测试工程 / 测试文件 | `test_<被测对象>` 目录 + 同名 `.cpp` / `.vcxproj` | `test_raw_input\test_raw_input.cpp` |
| 工程 / 配置文件（`.sln`/`.vcxproj`/`.def` 等） | `snake_case` | `hid_controller.sln`, `hid_controller.vcxproj`, `hid_controller.def` |

唯一例外：`logitech_driver.h` 里 `MouseButton` / `KeyboardModifiers` 的位域成员刻意用 `LButton_` / `LCtrl_` 这类 `PascalCase_` 拼法，对齐 USB HID 报文规范中的字段名，便于与协议文档逐位核对。**该例外仅限描述硬件报文布局的结构体**，新增普通成员变量一律用 `snake_case_`。

### 必须遵守的补充规则

| 规则 | 正确示例 | 错误示例 |
|---|---|---|
| 布尔值查询使用 `is_`/`has_`/`should_` 前缀 | `is_ready()`, `has_data()` | `ready()`, `data_available()` |
| 禁止 Hungarian notation | `session_id` | `pSessionId`, `iCount` |
| Getter 一律带 `get_` 前缀 | `get_mouse_move_coefficient()`, `get_pressed_keys()` | `mouse_move_coefficient()` |
| Setter 一律带 `set_` 前缀，与同名 getter 配对 | `set_mouse_move_coefficient(float)` | `mouse_move_coefficient(float)` |
| 移动构造函数 / 移动赋值 | 必须标记 `noexcept` | 省略 `noexcept` |
| 不可拷贝类 | 显式 `= delete` 拷贝构造和赋值 | 仅注释说明 |
| 转移所有权的方法 | `take_` 前缀 | `release_buffer()` |

---

## Python 命名规范

严格遵循 PEP 8，不得例外。

| 类别 | 风格 | 示例 |
|---|---|---|
| 模块 / 包 | `snake_case` | `hid_controller/`, `test_query_api.py` |
| 类 | `PascalCase` | `CMakeBuild`, `CMakeExtension` |
| 异常类 | `PascalCase` + `Error`/`Exception` | `ValidationError` |
| 函数 / 方法 | `snake_case` | `get_pressed_keys()`, `key_code_to_vk()` |
| 变量（局部/全局） | `snake_case` | `device_handle`, `wheel_delta` |
| 模块级常量 | `UPPER_SNAKE_CASE` | `ENUM_NAME_RE`, `MAPPABLE_KEY_CODES` |
| `@property` 属性 | `snake_case` | `session_id`, `timeout` |
| 内部成员（私有约定） | `_snake_case` 前导单下划线 | `_HID_SEND_NAMES`, `_load_hid_send()` |
| 名称修饰（防子类冲突） | `__snake_case` 双前导下划线 | `__private_attr` |
| 魔法方法 / 魔法属性 | `__xxx__` | `__getattr__`, `__dir__`, `__all__` |
| 类型别名 | `PascalCase`（模块内部用的加 `_` 前导） | `_MouseMoveCallback`, `_KeyboardCallback` |
| 测试文件 / 测试函数 | `test_` 前缀 | `test_key_numbering.py`, `test_f8_bridges_the_two_numbering_systems()` |
| 回调 / 事件处理器 | `on_` 前缀或 `_handler` 后缀 | `on_key()`, `make_key_handler()` |

### Python 必须遵守的补充规则

| 规则 | 正确示例 | 错误示例 |
|---|---|---|
| 禁止 `camelCase` 用于函数/变量 | `process_image()` | `processImage()` |
| 缩写词在类名中保持一致 | 项目统一使用 `HttpSession` 或 `HTTPSession`，选定后不得混用 | 混用 `HttpSession` 和 `HTTPSession` |
| 单字符变量仅限极短作用域 | `for i in range(10):` | 在 50 行函数中使用 `i` 作为有意义变量 |
| 类和函数之间空两行 | 类定义后空两行再定义函数 | 不空行或仅空一行 |
| 避免关键字冲突 | `class_` | `class` |

---

## 跨语言一致性（公开 API）

C++ 和 Python 的**公开 API 名称必须完全一致**，降低用户学习成本。

| 用途 | C++ | Python |
|---|---|---|
| 类 / 类型 | `PascalCase` | `PascalCase` |
| 公开函数 | `snake_case` | `snake_case` |
| 变量 | `snake_case` | `snake_case` |
| 文件名 | `snake_case.cpp` / `.h` | `snake_case.py` |

### 公开 API 对照示例

本项目的公开 API 是**自由函数**，两侧同名；不存在类实例属性，故无 `@property` 对照。

| 功能 | C++ | Python |
|---|---|---|
| 发送输入 | `mouse_click(MouseButton)` | `mouse_click(MouseButton)` |
| 读状态 | `get_mouse_move_coefficient()` | `get_mouse_move_coefficient()` |
| 写状态 | `set_mouse_move_coefficient(float)` | `set_mouse_move_coefficient(float)` |
| 枚举成员 | `KeyCode::F8` | `KeyCode.F8` |

Python 侧独有的两类符号不必在 C++ 有对应物：`get_version()` 是纯 Python 的包版本函数；`get_key_code_map()` / `get_mouse_button_map()` 只存在于 `hid_send_bindings.cpp` 的 `PyMethodDef` 表中，`hid_controller.h` 里没有同名声明——Python 侧枚举靠它们在运行时构造。

### 目录结构（2026-09-05 实测）

新增文件必须落进下表对应目录，不要另建平行目录。

| 语言 / 类型 | 目录 / 位置 |
|---|---|
| 一键构建入口 | `C:\Users\Admin\source\repos\HIDController\build_all.ps1`，仓库根目录唯一的构建脚本 |
| 工程 / 导出定义（`.sln`/`.vcxproj`/`.def`） | `C:\Users\Admin\source\repos\HIDController\hid-lib\`，文件名 `snake_case` |
| C++ 公开头文件 | `C:\Users\Admin\source\repos\HIDController\hid-lib\include\`（**无** `hid_controller` 子目录） |
| C++ 核心实现 | `C:\Users\Admin\source\repos\HIDController\hid-lib\src\core\`，内部头文件（`*_internal.h`）与实现同放此处，不进 `include\` |
| C++ CPython 绑定源 | `C:\Users\Admin\source\repos\HIDController\hid-lib\src\bindings\`，命名 `<模块名>_bindings.cpp` |
| C++ 测试程序 | `hid-lib\` 下每个测试一个独立 MSBuild 工程目录：`test_raw_input\` / `test_mouse_wave\` / `test_hid_controller\`，各含 `<目录名>.cpp` + `<目录名>.vcxproj` |
| Python 包 | `C:\Users\Admin\source\repos\HIDController\hid-py\hid_controller\`：`__init__.py` + `__init__.pyi` + `py.typed` |
| Python 测试文件 | `C:\Users\Admin\source\repos\HIDController\hid-py\tests\`：`conftest.py` + `test_*.py` |

---

## 强制执行

| 要求 | 说明 |
|---|---|
| 新增代码 | 必须符合本规范 |
| 存量代码 | 修改时逐步迁移至本规范 |
| Code Review | 发现违规必须修改后才能合入 |
| 枚举命名有测试兜底 | `hid-py\tests\test_enum_maps.py` 用 `ENUM_NAME_RE = ^[A-Z][A-Z0-9_]*$` 断言两张枚举映射的键全部为 `UPPER_SNAKE_CASE`，改 `hid_controller.h` 枚举时若拼法不符会直接测试失败 |
