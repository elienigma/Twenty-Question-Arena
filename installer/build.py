import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "TwentyQuestionsArena"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("version")
    args = parser.parse_args()
    if not all(part.isdecimal() for part in args.version.split(".")) or len(args.version.split(".")) != 3:
        parser.error("Use a numeric version such as 1.0.0.")
    static = ROOT / "frontend" / ".output" / "public"
    if not (static / "index.html").exists():
        parser.error("Run npm run generate in frontend first.")
    data = [(static, "web"), (ROOT / "twenty" / "arena_static", "twenty/arena_static"),
            (ROOT / "schema.sql", "."), (ROOT / "schema.sqlite.sql", ".")]
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--name", NAME,
               "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build"),
               "--specpath", str(ROOT / "build"),
               "--collect-submodules", "langchain_openai", "--collect-submodules", "uvicorn"]
    for path, dest in data:
        command.extend(["--add-data", f"{path}:{dest}"])
    subprocess.run([*command, str(ROOT / "launcher.py")], cwd=ROOT, check=True)
    if sys.platform == "win32":
        compiler = shutil.which("ISCC.exe") or r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
        subprocess.run([compiler, f"/DAppVersion={args.version}", str(ROOT / "installer" / "arena.iss")], check=True)
    elif sys.platform.startswith("linux"):
        linux_package(args.version)
    else:
        parser.error("Build the package on Windows or Linux.")


def linux_package(version):
    directory = ROOT / "build" / "deb"
    if directory.exists():
        shutil.rmtree(directory)
    (directory / "DEBIAN").mkdir(parents=True)
    (directory / "usr" / "bin").mkdir(parents=True)
    (directory / "usr" / "share" / "applications").mkdir(parents=True)
    shutil.copytree(ROOT / "dist" / NAME, directory / "opt" / "twenty-questions-arena")
    (directory / "DEBIAN" / "control").write_text(
        f"Package: twenty-questions-arena\nVersion: {version}\nArchitecture: amd64\n"
        "Maintainer: Twenty Questions Arena contributors\n"
        "Depends: libc6 (>= 2.35), xdg-utils\n"
        "Description: Local Twenty Questions Arena game\n", encoding="utf-8")
    wrapper = directory / "usr" / "bin" / "twenty-questions-arena"
    wrapper.write_text('#!/bin/sh\nexec /opt/twenty-questions-arena/TwentyQuestionsArena "$@"\n', encoding="utf-8")
    wrapper.chmod(0o755)
    (directory / "usr" / "share" / "applications" / "twenty-questions-arena.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Twenty Questions Arena\n"
        "Exec=twenty-questions-arena\nTerminal=true\nCategories=Game;\n", encoding="utf-8")
    output = ROOT / "dist" / f"Twenty-Questions-Arena-{version}-amd64.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "--build", str(directory), str(output)], check=True)


if __name__ == "__main__":
    main()
