"""Offline checks for the REA setup package. Run with Python 3 on Linux."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "rea/skills/rea/scripts"
setup = (SCRIPTS / "rea-setup.sh").read_text()
files = json.loads((SCRIPTS / "files.json").read_text())["files"]
catalog = json.loads((ROOT / "antigem-plugins.json").read_text())["plugins"]
plugin = next(entry for entry in catalog if entry["id"] == "rea")
assert plugin["version"] == json.loads((ROOT / "rea/manifest.json").read_text())["version"]
for name in files:
    assert (SCRIPTS / name).is_file(), name

stable = "jadx-headless-mcp.jar"
assert f"JADX_JAR={stable}" in setup.splitlines()
for name in ("rea-mcp", "rea-shell", "rea-mcp-chroot", "rea-shell-chroot"):
    assert name in files
    launcher = (SCRIPTS / name).read_text()
    tools = "$T" if name.endswith("-chroot") else "/root/tools"
    if tools == "$T":
        assert "T=/opt/antigem/tools" in launcher.splitlines()
    assert re.findall(r"REA_JADX_MCP_JAR=(\S+)", launcher) == [f"{tools}/{stable}"], name
    subprocess.run(["bash", "-n", SCRIPTS / name], check=True)
subprocess.run(["bash", "-n", SCRIPTS / "rea-setup.sh"], check=True)

# Exercise the real installer functions in a temporary directory. Never run host detection,
# package managers, real curl, proot or the privileged launcher installation.
def function(name):
    return re.search(rf"^{name}\(\) \{{.*?^\}}", setup, re.M | re.S).group()


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for name in ("fixture.jar", "older.jar"):
        with ZipFile(root / name, "w") as jar:
            jar.writestr("META-INF/MANIFEST.MF", f"Manifest-Version: 1.0\nName: {name}\n")
    body = "\n".join(function(n) for n in ("activate_jadx", "migrate_jadx", "step_jadx"))
    pins = re.search(r"^JADX_VERSION=.*?^declare -A JADX_SHA256=\(.*?^\)", setup, re.M | re.S).group()
    legacy = re.search(r"^ +migrate_jadx (jadx-headless-mcp-.*) \|\| :", setup, re.M).group(1)
    subprocess.run(["bash", "-c", r'''
set -euo pipefail
ROOTFS="" T="$PWD" JAVA_BIN=/dev/null
ok() { :; }
say() { :; }
die() { echo "$*" >&2; exit 1; }
need_in() { :; }
inside() { bash -c "$1"; }
curl() { cp "$FIXTURE" "$5"; }
unzip() { return 12; }  # Info-ZIP rejects both official JARs (#503).
export -f curl unzip
export FIXTURE="$PWD/fixture.jar"
''' + pins + "\n" + body + r'''
legacy=(''' + legacy + r''')
for asset in "$JADX_ASSET" "${legacy[@]}"; do
    [[ ${JADX_SHA256[$asset]} =~ ^[0-9a-f]{64}$ ]]
done
older=jadx-headless-mcp-0.7.1-all.jar
newer=jadx-headless-mcp-0.8.0-all.jar
JADX_SHA256[$older]=$(sha256sum older.jar | cut -d' ' -f1)
JADX_SHA256[$newer]=$(sha256sum fixture.jar | cut -d' ' -f1)
JADX_SHA256[$JADX_ASSET]=${JADX_SHA256[$newer]}

# Ignore partial files and JARs with a valid ZIP structure but the wrong digest.
cp fixture.jar "$older"
cp fixture.jar "$newer.part"
if migrate_jadx "${legacy[@]}"; then exit 1; fi
cp older.jar "$older"
cp older.jar "$newer"
migrate_jadx "${legacy[@]}"
[[ $(readlink "$JADX_JAR") == "$older" ]]
mv "$newer.part" "$newer"
migrate_jadx "${legacy[@]}"
[[ $(readlink "$JADX_JAR") == "$newer" ]]

# Fresh install, then a failed reinstall of the same version must preserve its bytes.
rm "$JADX_JAR" "$newer"
step_jadx
[[ $(readlink "$JADX_JAR") == "$JADX_ASSET" ]]
cmp fixture.jar "$JADX_JAR"
export FIXTURE="$PWD/older.jar"
if (step_jadx) 2>error.log; then exit 1; fi
grep -q 'SHA-256 verification failed' error.log
cmp fixture.jar "$JADX_JAR"
if compgen -G "$JADX_ASSET.*"; then exit 1; fi

old=$(readlink "$JADX_JAR")
JADX_ASSET=jadx-headless-mcp-99.0.0-all.jar
if (step_jadx) 2>error.log; then exit 1; fi
grep -q 'No SHA-256 pinned' error.log
JADX_SHA256[$JADX_ASSET]=${JADX_SHA256[$newer]}
export FIXTURE="$PWD/broken"
printf broken > "$FIXTURE"
if (step_jadx) 2>error.log; then exit 1; fi
grep -q 'SHA-256 verification failed' error.log
[[ $(readlink "$JADX_JAR") == "$old" && ! -e "$JADX_ASSET" ]]
cmp fixture.jar "$JADX_JAR"
export FIXTURE="$PWD/fixture.jar"
step_jadx
[[ $(readlink "$JADX_JAR") == "$JADX_ASSET" && -s "$JADX_JAR" ]]
'''], cwd=root, check=True)
print("REA setup checks passed")
