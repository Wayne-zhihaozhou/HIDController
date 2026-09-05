"""setup.py for HIDController Python package."""
import os
import shutil
import subprocess
from pathlib import Path

from setuptools import setup, Extension
from setuptools.command.build_ext import build_ext


class CMakeExtension(Extension):
    def __init__(self, name: str, sourcedir: str = "") -> None:
        super().__init__(name, sources=[])
        self.sourcedir = os.fspath(Path(sourcedir).resolve())


class CMakeBuild(build_ext):
    def build_extensions(self) -> None:
        # Both extension modules are targets of the SAME CMake project and land in
        # the same package directory, so one configure + build run produces both.
        # The default build_extensions() calls build_extension() once per extension,
        # which would configure and compile the whole CMake project twice.
        self.check_extensions_list(self.extensions)

        ext = self.extensions[0]
        extdir = Path(self.get_ext_fullpath(ext.name)).parent.resolve()
        extdir.mkdir(parents=True, exist_ok=True)

        cmake_path = shutil.which("cmake")
        if not cmake_path:
            raise RuntimeError("cmake not found")

        build_dir = Path(self.build_temp) / "cmake"
        build_dir.mkdir(parents=True, exist_ok=True)

        # This project ships release64 only.
        config = "Release"

        subprocess.run(
            [
                cmake_path,
                str(Path(ext.sourcedir).resolve()),
                "-G", "Visual Studio 17 2022",
                "-A", "x64",
                f"-DCMAKE_LIBRARY_OUTPUT_DIRECTORY={extdir}",
                f"-DCMAKE_BUILD_TYPE={config}",
            ],
            cwd=str(build_dir),
            check=True,
        )

        subprocess.run(
            [cmake_path, "--build", ".", "--config", config, "--parallel"],
            cwd=str(build_dir),
            check=True,
        )

    def copy_extensions_to_source(self) -> None:
        # CMake's POST_BUILD step drops hid_controller.dll beside the .pyd inside
        # build_lib, but the base implementation copies only the .pyd files back to
        # the source tree. CPython resolves the DLL sitting next to the .pyd
        # (LOAD_WITH_ALTERED_SEARCH_PATH), so a stale copy left in the package would
        # silently shadow the freshly built one — carry it across explicitly.
        super().copy_extensions_to_source()

        build_py = self.get_finalized_command("build_py")
        package_dir = Path(build_py.get_package_dir("hid_controller"))
        source_dll = Path(self.build_lib) / "hid_controller" / "hid_controller.dll"
        if source_dll.is_file():
            self.copy_file(
                str(source_dll),
                str(package_dir / source_dll.name),
                level=self.verbose,
            )


setup(
    ext_modules=[
        CMakeExtension("hid_controller.hid_send"),
        CMakeExtension("hid_controller.raw_input"),
    ],
    cmdclass={"build_ext": CMakeBuild},
)
