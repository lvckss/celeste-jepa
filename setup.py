import os
from pathlib import Path
import shutil
import subprocess

from setuptools import Extension, setup
from setuptools.command.build_ext import build_ext

ROOT = Path(__file__).resolve().parent


class BuildCppleste(build_ext):
    def build_extensions(self):
        source = Path(os.environ.get("CPPLESTE_DIR", ROOT / ".deps/Cppleste")).resolve()
        target = Path(self.build_temp).resolve() / "Cppleste"
        files = ("PICO8.h", "Carts/Celeste.h", "Carts/Celeste.cpp", "CelesteUtils.h")
        for name in files:
            if not (source / name).is_file():
                raise RuntimeError("Falta Cppleste. Consulta la instalación en README.md.")
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, dest)
        subprocess.run(["patch", "--batch", "--fuzz=0", "-p1", "-i",
                        str(ROOT / "native/cppleste.patch")], cwd=target, check=True)
        pybind_include = os.environ.get("PYBIND11_INCLUDE_DIR")
        if not pybind_include:
            import pybind11
            pybind_include = pybind11.get_include()
        for extension in self.extensions:
            extension.include_dirs.extend((str(target), pybind_include))
        self.force = True
        super().build_extensions()


setup(
    ext_modules=[Extension("celeste_lab._native", ["native/bindings.cpp"],
                           language="c++",
                           extra_compile_args=["-std=c++20", "-O3", "-fno-fast-math",
                                               "-ffp-contract=off", "-Wno-reorder"])],
    cmdclass={"build_ext": BuildCppleste},
)
