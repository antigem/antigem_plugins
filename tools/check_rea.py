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
    with ZipFile(root / "fixture.jar", "w") as jar:
        jar.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\n")
    body = "\n".join(function(n) for n in ("activate_jadx", "migrate_jadx", "step_jadx"))
    pins = "\n".join(line for line in setup.splitlines() if line.startswith("JADX_"))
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
export -f curl
export FIXTURE="$PWD/fixture.jar"
''' + pins + "\n" + body + r'''
printf broken > jadx-headless-mcp-0.7.1-all.jar
cp fixture.jar jadx-headless-mcp-0.8.0-all.jar.part
if migrate_jadx ''' + legacy + r'''; then exit 1; fi
cp fixture.jar jadx-headless-mcp-0.7.1-all.jar
cp fixture.jar jadx-headless-mcp-0.8.0-all.jar
migrate_jadx ''' + legacy + r'''
[[ $(readlink "$JADX_JAR") == jadx-headless-mcp-0.8.0-all.jar ]]
step_jadx
[[ $(readlink "$JADX_JAR") == "$JADX_ASSET" ]]
JADX_ASSET=jadx-headless-mcp-99.0.0-all.jar
export FIXTURE="$PWD/broken"
printf broken > "$FIXTURE"
old=$(readlink "$JADX_JAR")
if (step_jadx); then exit 1; fi
[[ $(readlink "$JADX_JAR") == "$old" && -s "$JADX_JAR" ]]
export FIXTURE="$PWD/fixture.jar"
step_jadx
[[ $(readlink "$JADX_JAR") == "$JADX_ASSET" && -s "$JADX_JAR" ]]
'''], cwd=root, check=True)
print("REA setup checks passed")
