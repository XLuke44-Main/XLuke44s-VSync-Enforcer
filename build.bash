#!/bin/bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
INPUT_DIR="$ROOT/inputs"
SRC_DIR="$ROOT/src"
BUILD_DIR="${BUILD_DIR:-$ROOT/build}"
BASE_JAR="${BASE_JAR:-$INPUT_DIR/minecraft-a1.1.2_01-client.jar}"
MODLOADER_ZIP="${MODLOADER_ZIP:-$INPUT_DIR/Modloader-1.1-a1.1.2_01.zip}"
OUT_JAR="${OUT_JAR:-$BUILD_DIR/XLuke44s-VSync-1.0-Alpha-1.1.2_01.jar}"

fail() { printf '%s\n' "$*" >&2; exit 1; }
info() { printf '\n==> %s\n' "$*"; }

for tool in javac jar unzip python3; do
    command -v "$tool" >/dev/null 2>&1 || fail "A required tool is missing. Please install Java, unzip and Python 3, then try again."
done
[[ -f "$BASE_JAR" ]] || fail $'Minecraft Alpha 1.1.2_01 client JAR is missing from the inputs folder.\n\nIf you own Minecraft, use a launcher to download the Alpha 1.1.2_01 client JAR. Place it in the inputs folder and name it minecraft-a1.1.2_01-client.jar.'
[[ -f "$MODLOADER_ZIP" ]] || fail "The ModLoader file is missing from the inputs folder. Please add Modloader-1.1-a1.1.2_01.zip and try again."
[[ -f "$SRC_DIR/mod_VSync.java" ]] || fail 'A required project file is missing. Please make sure the project files are complete.'
[[ -f "$SRC_DIR/net/minecraft/client/VSyncHelper.java" ]] || fail 'A required project file is missing. Please make sure the project files are complete.'
[[ -f "$ROOT/tools/patch_minecraft.py" ]] || fail 'A required project file is missing. Please make sure the project files are complete.'

jar tf "$BASE_JAR" >/dev/null 2>&1 || fail "The Minecraft client JAR in the inputs folder could not be read. Please check that you downloaded the correct Alpha 1.1.2_01 client JAR."
jar tf "$BASE_JAR" | grep -qx 'net/minecraft/client/Minecraft.class' || \
    fail 'The Minecraft client JAR in the inputs folder does not appear to be the correct Alpha 1.1.2_01 version.'
if jar tf "$BASE_JAR" | grep -qx 'VSyncRenderWrapper.class'; then
    fail 'The Minecraft client JAR still contains an older VSync mod. Remove the old VSync mod and prepare a fresh Minecraft client JAR before compiling.'
fi
unzip -Z1 "$MODLOADER_ZIP" | grep -qx 'BaseMod.class' || \
    fail 'The ModLoader file in the inputs folder does not appear to be the correct version.'

WORK="$(mktemp -d "${TMPDIR:-/tmp}/xluke-vsync.XXXXXX")"
cleanup() { rm -rf "$WORK"; }
trap cleanup EXIT
mkdir -p "$WORK/classes" "$WORK/stub-src/org/lwjgl/opengl" "$WORK/stub-classes" \
         "$WORK/input/net/minecraft/client" "$BUILD_DIR"

info 'Preparing Minecraft files'
unzip -p "$BASE_JAR" net/minecraft/client/Minecraft.class > \
    "$WORK/input/net/minecraft/client/Minecraft.class"
[[ -s "$WORK/input/net/minecraft/client/Minecraft.class" ]] || fail 'Could not prepare the Minecraft files. Please check your client JAR and try again.'

cat > "$WORK/stub-src/org/lwjgl/opengl/Display.java" <<'STUB'
package org.lwjgl.opengl;
public final class Display {
    private Display() { }
    public static void setVSyncEnabled(boolean enabled) { }
    public static void create() { }
    public static void update() { }
}
STUB

info 'Building the VSync mod'
javac -proc:none -g:none -d "$WORK/stub-classes" \
    "$WORK/stub-src/org/lwjgl/opengl/Display.java"

if javac -help 2>&1 | grep -q -- '--release'; then
    javac --release 8 -Xlint:-options -proc:none -g:none \
        -classpath "$WORK/stub-classes" -d "$WORK/classes" \
        "$SRC_DIR/net/minecraft/client/VSyncHelper.java"
    javac --release 8 -Xlint:-options -proc:none -g:none \
        -classpath "$MODLOADER_ZIP" -d "$WORK/classes" \
        "$SRC_DIR/mod_VSync.java"
else
    javac -source 1.6 -target 1.6 -Xlint:-options -proc:none -g:none \
        -classpath "$WORK/stub-classes" -d "$WORK/classes" \
        "$SRC_DIR/net/minecraft/client/VSyncHelper.java"
    javac -source 1.6 -target 1.6 -Xlint:-options -proc:none -g:none \
        -classpath "$MODLOADER_ZIP" -d "$WORK/classes" \
        "$SRC_DIR/mod_VSync.java"
fi

python3 - "$WORK/classes" <<'PY'
from pathlib import Path
import sys
root = Path(sys.argv[1])
for p in root.rglob('*.class'):
    b = bytearray(p.read_bytes())
    if b[:4] != b'\xca\xfe\xba\xbe':
        raise SystemExit('The mod could not be prepared. Please check the project files and try again.')
    major = int.from_bytes(b[6:8], 'big')
    if major not in (50, 52):
        raise SystemExit('The mod could not be prepared. Please try compiling again.')
    b[6:8] = (50).to_bytes(2, 'big')
    p.write_bytes(b)
PY

info 'Updating Minecraft files'
python3 "$ROOT/tools/patch_minecraft.py" \
    "$WORK/input/net/minecraft/client/Minecraft.class" \
    "$WORK/classes/net/minecraft/client/Minecraft.class"

for cls in "$WORK/classes/mod_VSync.class" \
           "$WORK/classes/net/minecraft/client/VSyncHelper.class" \
           "$WORK/classes/net/minecraft/client/Minecraft.class"; do
    [[ -s "$cls" ]] || fail "The mod could not be built. Please check that all required files are present and try again."
done

info 'Creating the mod file'
mkdir -p "$(dirname -- "$OUT_JAR")"
rm -f "$OUT_JAR"
jar cMf "$OUT_JAR" \
    -C "$WORK/classes" mod_VSync.class \
    -C "$WORK/classes" net/minecraft/client/VSyncHelper.class \
    -C "$WORK/classes" net/minecraft/client/Minecraft.class

mapfile -t entries < <(jar tf "$OUT_JAR" | sort)
expected=$'mod_VSync.class\nnet/minecraft/client/Minecraft.class\nnet/minecraft/client/VSyncHelper.class'
actual="$(printf '%s\n' "${entries[@]}")"
[[ "$actual" == "$expected" ]] || {
    fail 'The mod file could not be checked. Please try compiling again.'
}

if jar tf "$OUT_JAR" | grep -Eiq '(^|/)META-INF/.*\.(SF|RSA|DSA|EC)$|^org/lwjgl/|^BaseMod\.class$|^ModLoader\.class$'; then
    fail 'The mod file contains files that should not be included. Please check the project files and try again.'
fi

info 'Build complete'
printf 'Mod file: %s\n' "$OUT_JAR"
printf 'Add it in Prism using the "Add to Minecraft.jar" option, and keep it last in the JAR mod order.\n'
printf 'Remove any previous version of the VSync mod before installing this one.\n'
