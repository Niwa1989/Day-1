"""Build the native C++ library using an available compiler."""
import argparse
import importlib.util
from pathlib import Path
import shlex
import shutil
import subprocess
import sys


def build(compiler=None):
    root = Path(__file__).resolve().parent
    output = root / "bin"
    output.mkdir(exist_ok=True)
    suffix = ".dll" if sys.platform == "win32" else ".dylib" if sys.platform == "darwin" else ".so"
    target = output / ("typing_engine" + suffix)
    if compiler:
        command = [str(Path(compiler).resolve()) if Path(compiler).exists() else compiler]
        if Path(compiler).stem.lower() in ("zig", "python-zig"):
            command.append("c++")
    elif shutil.which("g++"):
        command = [shutil.which("g++")]
    elif shutil.which("clang++"):
        command = [shutil.which("clang++")]
    elif importlib.util.find_spec("ziglang"):
        command = [sys.executable, "-m", "ziglang", "c++"]
    elif shutil.which("cl"):
        command = [shutil.which("cl")]
    else:
        raise RuntimeError("Компилятор не найден. Установите C++17-компилятор либо выполните: python -m pip install ziglang==0.13.0")
    source = str(root / "cpp" / "typing_engine.cpp")
    if Path(command[0]).stem.lower() == "cl":
        args = ["/nologo", "/std:c++17", "/O2", "/EHsc", "/LD", source, "/link", "/OUT:" + str(target)]
    else:
        args = ["-std=c++17", "-O2", "-Wall", "-Wextra", "-pedantic", "-shared", source, "-o", str(target)]
        if sys.platform != "win32":
            args.insert(0, "-fPIC")
        elif "g++" in Path(command[0]).name:
            args += ["-static-libgcc", "-static-libstdc++"]
    print("Сборка:", shlex.join(command + args), flush=True)
    subprocess.run(command + args, cwd=output, check=True)
    print("Готово:", target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", help="Путь к g++, clang++, cl или zig")
    args = parser.parse_args()
    try:
        build(args.compiler)
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print("Ошибка сборки:", error, file=sys.stderr)
        sys.exit(1)
