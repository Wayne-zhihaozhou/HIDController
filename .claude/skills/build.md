# Build

编译 HIDController 项目。C++ 库(`hid-lib/`)与 Python 扩展模块(`hid-py/`)分两个阶段构建,顺序不可颠倒;`build_all.ps1` 在两者前后各加一个检查阶段,共四个阶段。

## 一键构建(推荐)

```powershell
cd C:\Users\Admin\source\repos\HIDController
.\build_all.ps1
```

脚本 `C:\Users\Admin\source\repos\HIDController\build_all.ps1` 是**全仓库唯一的构建入口**(曾并存的三个 per-project 脚本已删除),串起四个阶段,任一阶段失败立即停止并返回非零退出码。

| 阶段 | 内容 |
| --- | --- |
| Stage 0 | 前置检查:探测 MSBuild(依次试 `Community` / `Professional` / `Enterprise` / `BuildTools` 四种 edition)、按需检查 `python` 与 `cmake` 在 PATH 上并打印版本 |
| Stage 1 | MSBuild 构建 `hid-lib\hid_controller.sln`(Release\|x64,带 `-m -v:minimal`),校验 `.dll` / `.lib` 已产出;随后把 `hid-lib\include\hid_controller.h` 与 `docs\api-reference.md` 拷进 `build\Release\` 凑成自包含交付目录,并删掉 `hid_controller.exp` / `hid_controller.pdb` 两个链接器残留 |
| Stage 2 | 先复核 `hid_controller.dll` / `.lib` 在位(否则直接报错,不让 CMake 抛裸 `FATAL_ERROR`),再在 `hid-py\` 下跑 `python setup.py build_ext --inplace`,校验两个 `.pyd` 与随行 DLL 已落位 |
| Stage 3 | 两段验证:① 导入两个扩展模块、只调查询类函数的冒烟检查;② 跑 `hid-py\tests\` 下的 pytest 全量套件(`python -m pytest <tests> -q`) |

Stage 1 拷头文件/文档进 `build\Release\` 纯属打包动作——`hid-py\CMakeLists.txt` 直接 include `hid-lib\include`,**不读**这两份拷贝,所以源文件缺失只警告不失败。

### Stage 3 的 pytest 依赖

| 情况 | 行为 |
| --- | --- |
| pytest 已安装 | 跑完整套件;非零退出码即视为构建失败 |
| pytest 未安装 | 用 `importlib.util.find_spec` 静默探测(不 `import`,避免 traceback 触发 PowerShell 5.1 的 `NativeCommandError`),打黄字提示套件**未运行**,结尾 `BUILD OK` 处再复述一次,不算失败 |
| 安装命令 | `python -m pip install -e "hid-py[dev]"`(`pyproject.toml` 的 `[project.optional-dependencies] dev = ["pytest", "mypy"]`) |

2026-09-05 实测:本机 pytest 已装、mypy 未装,套件收集到 **238 个测试**。

### 参数

| 参数 | 作用 |
| --- | --- |
| 无参数 | 跑完四个阶段 |
| `-SkipLib` | 跳过 Stage 1,复用已有的 `hid-lib\build\Release\` 产物;同时跳过 Stage 0 的 MSBuild 探测 |
| `-SkipPy` | 跳过 Stage 2,只构建 C++ 库;同时跳过 Stage 0 的 cmake 检查 |
| `-SkipVerify` | 跳过 Stage 3(冒烟检查与 pytest 都不跑) |
| `-SkipLib -SkipPy` | 只对已构建好的产物跑一次验证 |

`-SkipPy -SkipVerify` 同时给出时才会跳过 Stage 0 的 python 检查(条件是 `-not $SkipPy -or -not $SkipVerify`),因为两个阶段都要用解释器。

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

### 阶段三:pytest 套件

```bash
cd C:/Users/Admin/source/repos/HIDController/hid-py
python -m pytest tests -q
```

`pyproject.toml` 里 `[tool.pytest.ini_options] testpaths = ["tests"]`,所以在 `hid-py\` 下裸跑 `python -m pytest` 也会收到同一批测试;仓库内**没有** `pytest.ini`。想只看会收集到哪些用例而不真跑,用 `--collect-only -q`。

## 产物落点

| 产物 | 完整路径 |
| --- | --- |
| 核心 DLL | `C:\Users\Admin\source\repos\HIDController\hid-lib\build\Release\hid_controller.dll` |
| 导入库 | `C:\Users\Admin\source\repos\HIDController\hid-lib\build\Release\hid_controller.lib` |
| 暂存头文件(Stage 1 拷入) | `C:\Users\Admin\source\repos\HIDController\hid-lib\build\Release\hid_controller.h` |
| 暂存 API 文档(Stage 1 拷入) | `C:\Users\Admin\source\repos\HIDController\hid-lib\build\Release\api-reference.md` |
| RAW INPUT 测试 | `C:\Users\Admin\source\repos\HIDController\hid-lib\test_raw_input\build\Release\test_raw_input.exe` |
| 鼠标轨迹测试 | `C:\Users\Admin\source\repos\HIDController\hid-lib\test_mouse_wave\build\Release\test_mouse_wave.exe` |
| 输出 API 测试 | `C:\Users\Admin\source\repos\HIDController\hid-lib\test_hid_controller\build\Release\test_hid_controller.exe` |
| hid_send 扩展 | `C:\Users\Admin\source\repos\HIDController\hid-py\hid_controller\hid_send.cp312-win_amd64.pyd` |
| raw_input 扩展 | `C:\Users\Admin\source\repos\HIDController\hid-py\hid_controller\raw_input.cp312-win_amd64.pyd` |
| 随行 DLL | `C:\Users\Admin\source\repos\HIDController\hid-py\hid_controller\hid_controller.dll` |
| 扩展模块的 `.lib` / `.exp` 残留 | `C:\Users\Admin\source\repos\HIDController\hid-py\temp\`(CMakeLists 把 `ARCHIVE_OUTPUT_DIRECTORY` 指到这里,免得污染包目录) |

`hid-lib` 产物落在 `build\Release\` 是因为 `hid_controller.vcxproj` 显式覆盖了 `OutDir`,不是 MSBuild 默认路径;该目录同时就是 `hid-py\CMakeLists.txt` 第 18 行 `HIDCTL_DLL_DIR` 期望的输入目录,两者天然对齐,**不需要任何中间拷贝步骤**。

## 注意事项

| 事项 | 说明 |
| --- | --- |
| 配置 | **只有 `Release\|x64` 存在**。2026-09-05 实测 `.sln` 与全部四个 `.vcxproj` 的 `ProjectConfiguration Include` 各自只剩一条 `Release\|x64`(`Debug\|x64` 已从 `.sln` 及 `hid_controller` / `test_raw_input` / `test_hid_controller` 三个工程中删除,`test_mouse_wave` 原本就没有)。`-p:Configuration=Debug` 根本解析不出来,不是「有但别用」 |
| 阶段顺序 | 不可颠倒。`hid-py\CMakeLists.txt` 检测不到 `hid_controller.lib` / `.dll` 会直接 `FATAL_ERROR` 中止 |
| `-m` 并行 | 可安全使用。三个测试工程都有指向 `hid_controller.vcxproj` 的 `<ProjectReference>`,MSBuild 据此推导构建顺序 |
| 唯一构建入口 | 仓库里只有 `build_all.ps1` 一个构建脚本。原先每个工程各带一份的 `build_hid_controller.ps1` / `build_test_mouse_wave.ps1` / `build_test_raw_input.ps1` 已于 2026-09-05 删除:它们各自抄了一份 MSBuild 探测逻辑,而 `.sln` 本就一次构建全部四个工程。原 `build_hid_controller.ps1` 独有的暂存头文件/文档与清理 `.exp`/`.pdb` 三件事已并入 Stage 1 |
| CMake 只跑一遍 | `setup.py` 覆盖 `build_extensions()` 而非 `build_extension()`:两个扩展模块是同一个 CMake 工程的 target,一次 configure + build 即同时产出两个 `.pyd`;按 extension 逐个构建会把整个工程编译两遍 |
| 随行 DLL 同步 | `setup.py` 额外覆盖 `copy_extensions_to_source()` 把 `hid_controller.dll` 一并拷回包目录;基类只拷 `.pyd`,残留的旧 DLL 会因紧邻 `.pyd` 被优先解析而静默覆盖新构建的那份 |
| 运行测试可执行文件 | `test_hid_controller.exe` / `test_mouse_wave.exe` 启动即真实移动鼠标、点击、按键,会劫持当前桌面,**不要在自动化流程里运行**;`build_all.ps1` 编译它们但从不执行 |
| 验证边界 | Stage 3 的冒烟检查只调 `get_version` / `is_tracking` / `get_mouse_delta` / `get_pressed_keys` / `get_mouse_move_coefficient` 与两个枚举映射函数;pytest 套件同样全是查询类与纯函数(`hid-py\tests\conftest.py` 用 `collect_ignore` 把交互式驱动 `test_toggle_hold_left.py` 排除在自动收集之外——它会真按住鼠标左键)。两段都**从不**调 `begin_key_intercept`(它装 `WH_KEYBOARD_LL` 钩子吞掉全部物理按键,漏收尾会把用户锁死在键盘外)。无人操作时 `get_mouse_delta()` 恒为 `(0,0)`、`get_pressed_keys()` 恒为 `[]`,故该阶段只能证明「导入成功、调用不崩溃、导出表与符号名单一致」,**不能证明数值正确** |
| 构建产物绝不入库 | `.gitignore` 已改为按**扩展名全局忽略**(`*.dll` `*.pyd` `*.lib` `*.exp` `*.obj` `*.pdb` `*.ilk` `*.exe`)+ `x64/` + `*.tlog` / `*.log` 等中间物,不再依赖路径前缀规则——历史上路径规则漏掉了包目录里那份陈旧 DLL。提交前仍用 `git status` 复核一次 |
| `hid-py\tests\` 现在必须入库 | 旧 `.gitignore` 整目录排除 `hid-py/tests/`(当时那里只放会真实劫持桌面的手工脚本),该规则已删除,否则自动化测试根本提不上去。新增测试请确保 `git status` 能看到它 |

## pytest 套件锁住了什么

改 API 时最容易漏同步的就是这几处名单,套件会直接失败提醒你(文件位于 `C:\Users\Admin\source\repos\HIDController\hid-py\tests\`)。

| 文件 | 锁住的不变式 |
| --- | --- |
| `test_export_consistency.py` | `.def` 序号连续唯一且与 `hid_controller.h` 声明一一对应;四份符号名单(两个 `.pyd` 的导出、`__getattr__` 转发元组、`__all__`、`__init__.pyi`)完全一致 |
| `test_enum_maps.py` | 两张枚举映射与头文件 `enum class` 逐名对齐、值域在 `uint16_t` 内、重名值仅限 `SHIFT`/`CTRL`/`ALT` 三对文档化别名;枚举类被缓存(避免每次访问返回新类而悄悄破坏 `isinstance` / `pickle`) |
| `test_key_numbering.py` | `vk_to_key_code` / `key_code_to_vk` 双向往返;三个修饰键折叠到通用 VK;`CANCEL` 不可映射时返回 `0`;越界参数报错 |
| `test_query_api.py` | 查询类函数的返回形状与参数校验、系数 set/get 往返(用 fixture 还原原值) |
| `conftest.py` | 把 `hid-py\` 插入 `sys.path` 使内源包可导入,并导出 `HEADER` / `DEF_FILE` 等路径常量供上述测试读源文件 |

新增 C++ 函数走完项目 `CLAUDE.md` 里那 8 处同步后,跑一遍这个套件即可确认没漏步。
