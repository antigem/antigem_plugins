# Updating REA dependencies

The Android app and the setup package ship separately. Keep the paths used by the app and launchers stable across dependency releases. The app can read the proot filesystem directly. Chroot reports installed components through `rea-setup.sh status`.

## Bump JADX

1. Check the upstream [JADX bridge releases](https://github.com/1013503897/jadx-headless-mcp/releases) for the exact tag, asset name, Java requirement and compatibility with REA.
2. In [rea-setup.sh](skills/rea/scripts/rea-setup.sh), change **only `JADX_VERSION`** for a normal version bump. The script derives `JADX_ASSET` and `JADX_URL`. If upstream renames the asset, adjust those download details in the installer.
3. Keep `JADX_JAR=jadx-headless-mcp.jar` unchanged. Both MCP and shell launchers use it in both runtimes. A relative link resolves from Android and inside Ubuntu. The installer checks the archive before switching that link. A failed download must leave the active JAR usable.
4. Leave the two historical filenames in `step_launcher` alone. They migrate pre-link installs, including phones with both files. Never append future versions to that list. A setup update preserves the active bridge. **Reinstall JADX decompiler** to download the new pin.
5. Update all three release metadata files below and ship them with the script change.

| Runtime | Tools inside Ubuntu | Launchers in the package |
| --- | --- | --- |
| Termux with proot | `/root/tools` | `rea-mcp`, `rea-shell` |
| Ubuntu chroot | `/opt/antigem/tools` | `rea-mcp-chroot`, `rea-shell-chroot` |

## Release metadata

- Raise `version` in [files.json](skills/rea/scripts/files.json) for setup changes. AntiGem uses this to offer the setup update. Include every file the installer needs.
- Raise the plugin version in [manifest.json](manifest.json) and the REA entry in [antigem-plugins.json](../antigem-plugins.json) together. These two versions must match each other. The setup version has its own sequence.
- Commit the installer, any launcher or documentation changes and all version bumps together. Update the branch in one push so users get a consistent package.

## Before release

From the repository root on Linux with Bash, Python 3, GNU coreutils and unzip, run `python3 tools/check_rea.py`. The offline check compares launchers, exercises migration and simulates a corrupt download followed by a future upgrade. The corrupt fixture should fail validation. The check does not contact GitHub or install tools.

On a test phone select the candidate branch under **Settings → Device tools → REA → Setup files → Change**. Download the setup files. Exercise proot and chroot separately, with permission for any privileged steps.

1. On an existing installation, refresh the MCP launcher. A valid legacy JAR should be reused without a download. When both legacy files exist, prefer the newer valid file. A partial download alone must leave JADX missing.
2. On a clean installation, install the Android analysis components. Run `bash rea-setup.sh status` from the setup directory in the correct runtime. For chroot use `sudo env ANTIGEM_RUNTIME=chroot bash rea-setup.sh status`. Expect `jadx=yes` and `launcher=yes`. Confirm Settings shows **Reinstall** after reopening it.
3. Run `rea-shell 'test -s "$REA_JADX_MCP_JAR" && readlink "$REA_JADX_MCP_JAR"'` and `rea-mcp --doctor`. Confirm both can access the bridge. Restart any running MCP server after changing launchers.
4. Reinstall JADX and confirm the link points to the new asset. Check that stopping a download leaves the previous link usable. On a disposable installation, confirm uninstall removes the managed link and versioned JARs.

AntiGem 2.0.9 checks an old filename in proot. Users need an app build containing the detector fix for the counter to be reliable. Do not rename a newer JAR to impersonate the old release.

## Other dependencies

Use stable paths like `node` and `apktool.jar`. Keep installation, status, migration and uninstall in sync. Preserve the existing `step=yes` or `step=no` status keys. Report version details separately. Keep status read-only and fast. If a path, prerequisite or Java major must change, coordinate with the app's passive checks and dependency plan in `ReaManager.kt` before shipping.
