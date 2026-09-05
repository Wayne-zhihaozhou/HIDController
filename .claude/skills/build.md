# Build

编译 HIDController 项目。C++ 库(`hid-lib/`)与 Python 扩展模块(`hid-py/`)分两个阶段构建,顺序不可颠倒。

## 一键构建(推荐)

```powershell
cd C:\Users\Admin\source\repos\HIDController
.\build_all.ps1
```

脚本 `C:\Users\Admin\source\repos\HIDController\build_all.ps1` 串起三个阶段,任一阶段失败立即停止并返回非零退出码。

| 阶段 | 内容 |
| --- | --- |
| Stage 0 | 前置检查:探测 MSBuild(Community / Professional / Enterprise 三种 edition)、检查 `python` 与 `cmake` 在 PATH 上 |
| Stage 1 | MSBuild 构建 `hid-lib\hid_controller.sln`(Release\|x64,带 `-m`),校验 `.dll` / `.lib` 已产出 |
| Stage 2 | `hid-py\` 下 `python setup.py build_ext --inplace`,校验两个 `.pyd` 与随行 DLL 已落位 |
| Stage 3 | 轻量验证:导入两个扩展模块,只调查询类函数 |

### 参数

| 参数 | 作用 |
| --- | --- |
| 无参数 | 跑完三个阶段 |
| `-SkipLib` | 跳过 Stage 1,复用已有的 `hid-lib\build\Release\` 产物 |
| `-SkipPy` | 跳过 Stage 2,只构建 C++ 库 |
| `-SkipVerify` | 跳过 Stage 3 |
| `-SkipLib -SkipPy` | 只对已构建好的产物跑一次验证 |

## 手工命令(需要单独跑某一段时用)

### 工具路径

```bash
MSBUILD="C:/Program Files/Microsoft Visual Studio/2022/Community/MSBuild/Current/Bin/MSBuild.exe"
```

| 工具 | 实测路径(2026-09-05) |
| --- | --- |
| MSBuild 17.14.51.32402 | `C:\Program Files\Microsoft Visual Studio\2022\Community\MSBuild\Current\Bin\MSBuild.exe` |
| CMake 4.3.4(PATH 上,pip 装) | `C:\Users\Admin\AppData\Local\Programs\Python\Python312\Scripts\cmake.exe` |
| Python 3.12.10 | `C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe` |

`hid-py\setup.py` 走 `shutil.which("cmake")`,因此用的是 PATH 上 pip 装的 4.3.4,**不是** VS 自带的 3.31.6。

### 阶段一:hid-lib

```bash
cd C:/Users/Admin/source/repos/HIDController/hid-lib
"$MSBUILD" hid_controller.sln -p:Configuration=Release -p:Platform=x64 -m
```

### 阶段二:hid-py 扩展模块

```bash
cd C:/Users/Admin/source/repos/HIDController/hid-py
python setup.py build_ext --inplace
```

## 产物落点

| 产物 | 完整路径 |
| --- | --- |
| 核心 DLL | `C:\Users\Admin\source\repos\HIDController\hid-lib\build\Release\hid_controller.dll` |
| 导入库 | `C:\Users\Admin\source\repos\HIDController\hid-lib\build\Release\hid_controller.lib` |
| RAW INPUT 测试 | `C:\Users\Admin\source\repos\HIDController\hid-lib\test_raw_input\build\Release\test_raw_input.exe` |
| 鼠标轨迹测试 | `C:\Users\Admin\source\repos\HIDController\hid-lib\test_mouse_wave\build\Release\test_mouse_wave.exe` |
| 输出 API 测试 | `C:\Users\Admin\source\repos\HIDController\hid-lib\test_hid_controller\build\Release\test_hid_controller.exe` |
| hid_send 扩展 | `C:\Users\Admin\source\repos\HIDController\hid-py\hid_controller\hid_send.cp312-win_amd64.pyd` |
| raw_input 扩展 | `C:\Users\Admin\source\repos\HIDController\hid-py\hid_controller\raw_input.cp312-win_amd64.pyd` |
| 随行 DLL | `C:\Users\Admin\source\repos\HIDController\hid-py\hid_controller\hid_controller.dll` |

`hid-lib` 产物落在 `build\Release\` 是因为 `hid_controller.vcxproj` 显式覆盖了 `OutDir`,不是 MSBuild 默认路径;该目录同时就是 `hid-py\CMakeLists.txt` 第 18 行 `HIDCTL_DLL_DIR` 期望的输入目录,两者天然对齐,**不需要任何中间拷贝步骤**。

## 注意事项

| 事项 | 说明 |
| --- | --- |
| 配置 | 仅 Release\|x64,从不构建 Debug |
| 阶段顺序 | 不可颠倒。`hid-py\CMakeLists.txt` 检测不到 `hid_controller.lib` / `.dll` 会直接 `FATAL_ERROR` 中止 |
| `-m` 并行 | 可安全使用。三个测试工程都有指向 `hid_controller.vcxproj` 的 `<ProjectReference>`,MSBuild 据此推导构建顺序 |
| CMake 只跑一遍 | `setup.py` 覆盖 `build_extensions()` 而非 `build_extension()`:两个扩展模块是同一个 CMake 工程的 target,一次 configure + build 即同时产出两个 `.pyd`;按 extension 逐个构建会把整个工程编译两遍 |
| 随行 DLL 同步 | `setup.py` 额外覆盖 `copy_extensions_to_source()` 把 `hid_controller.dll` 一并拷回包目录;基类只拷 `.pyd`,残留的旧 DLL 会因紧邻 `.pyd` 被优先解析而静默覆盖新构建的那份 |
| 运行测试可执行文件 | `test_hid_controller.exe` 启动即真实移动鼠标、点击、按键,会劫持当前桌面,**不要在自动化流程里运行**;`build_all.ps1` 编译它们但从不执行 |
| 验证边界 | Stage 3 只调 `is_tracking` / `get_mouse_delta` / `get_pressed_keys` / `get_mouse_move_coefficient` 与两个枚举映射函数,**从不**调 `begin_key_intercept`(它装 `WH_KEYBOARD_LL` 钩子吞掉全部物理按键,漏收尾会把用户锁死在键盘外)。无人操作时 `get_mouse_delta()` 恒为 `(0,0)`、`get_pressed_keys()` 恒为 `[]`,故该阶段只能证明「导入成功、调用不崩溃、导出表完整」,**不能证明数值正确** |
| 构建产物绝不入库 | 提交前 `git status` 确认无任何 `.dll` / `.pyd` / `.lib` / `.exp` / `.obj` / `.pdb` |
