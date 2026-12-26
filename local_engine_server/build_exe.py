"""Build ChessEngineStudio.exe as a single standalone Windows executable."""

import os
import shutil
import struct
import subprocess
import sys


SERVER_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SERVER_DIR)
PNG_ICON = os.path.join(ROOT_DIR, "browser_extension", "icons", "icon128.png")
TEMP_ICO = os.path.join(SERVER_DIR, "_app_icon.ico")
BUILD_DIR = os.path.join(ROOT_DIR, "build")
DIST_DIR = os.path.join(ROOT_DIR, "dist")
SPEC_FILE = os.path.join(ROOT_DIR, "ChessEngineStudio.spec")
FINAL_EXE = os.path.join(ROOT_DIR, "ChessEngineStudio.exe")


def png_to_ico(png_path: str, ico_path: str) -> bool:
    """Wrap a PNG image (<=256px) directly in a Vista+ ICO container (no Pillow required)."""
    if not os.path.isfile(png_path):
        return False
    with open(png_path, "rb") as f:
        png_bytes = f.read()
    # Validate PNG signature and read dimensions from IHDR
    if png_bytes[:8] != b"\x89PNG\r\n\x1a\n" or len(png_bytes) < 24:
        return False
    width, height = struct.unpack(">II", png_bytes[16:24])
    w_byte = 0 if width >= 256 else width
    h_byte = 0 if height >= 256 else height

    # ICONDIR header (6 bytes) + ICONDIRENTRY (16 bytes) + raw PNG bytes
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", w_byte, h_byte, 0, 0, 1, 32, len(png_bytes), 22)
    with open(ico_path, "wb") as f:
        f.write(header + entry + png_bytes)
    return True


def main():
    os.chdir(ROOT_DIR)
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onefile",
        "--windowed",
        "--noconfirm",
        "--clean",
        "--name",
        "ChessEngineStudio",
        "--paths",
        SERVER_DIR,
        "--hidden-import",
        "engine_manager",
        "--hidden-import",
        "hotkey_manager",
        "--hidden-import",
        "session_scheduler",
        "--collect-submodules",
        "websockets",
    ]

    has_icon = png_to_ico(PNG_ICON, TEMP_ICO)
    if has_icon:
        cmd.extend(["--icon", TEMP_ICO])

    cmd.append(os.path.join(SERVER_DIR, "server.py"))

    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)

    built_exe = os.path.join(DIST_DIR, "ChessEngineStudio.exe")
    if not os.path.isfile(built_exe):
        raise FileNotFoundError(f"Expected output not found: {built_exe}")

    if os.path.isfile(FINAL_EXE):
        os.remove(FINAL_EXE)
    shutil.move(built_exe, FINAL_EXE)

    # Clean up temporary build outputs
    for path in (TEMP_ICO, SPEC_FILE):
        if os.path.isfile(path):
            os.remove(path)
    for folder in (BUILD_DIR, DIST_DIR):
        if os.path.isdir(folder):
            shutil.rmtree(folder, ignore_errors=True)

    size_mb = os.path.getsize(FINAL_EXE) / (1024 * 1024)
    print(f"SUCCESS: Built {FINAL_EXE} ({size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
