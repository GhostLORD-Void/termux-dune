# DUNE for Termux

Sunset dunes, a moonlit oasis and a light palette for Android. DUNE draws the landscape in the terminal, adds a touch menu to the extra keys and keeps a compact Bash prompt below the scene.

[**Download the standalone installer**](https://github.com/GhostLORD-Void/termux-dune/releases/latest/download/install.sh) · [Latest release and checksums](https://github.com/GhostLORD-Void/termux-dune/releases/latest)

![DUNE menu displaying Ember, Oasis and Linen from left to right](docs/palettes.png)

## Install with one command

Copy this line into **Termux** and press Enter.

```bash
curl -fsSL https://github.com/GhostLORD-Void/termux-dune/releases/latest/download/install.sh | bash
```

Open a **new Bash session** and tap **DUNE** in the extra keys. You can also type `dune-ui` or press F12. Use the arrow keys and Enter to select a row. Press `q` to leave the menu.

**Hindi** · Upar wali command Termux mein paste karke Enter dabao. Install hone ke baad naya Bash session kholo aur **DUNE** dabao. Purani settings ke liye `dune-ui restore` chalao.

### One-tap install from the Android home screen

Already using [Termux:Widget](https://github.com/termux/termux-widget)? Save the standalone script as a shortcut once. This step only prepares the shortcut.

```bash
(
  set -e
  mkdir -p -m 700 ~/.shortcuts
  file=$(mktemp)
  trap 'rm -f "$file"' EXIT
  curl -fsSL https://github.com/GhostLORD-Void/termux-dune/releases/latest/download/install.sh -o "$file"
  chmod 700 "$file"
  mv -n "$file" ~/.shortcuts/DUNE-Install.sh
)
```

Refresh the widget and tap **DUNE-Install.sh** to install the saved version. The setup leaves an existing shortcut of the same name alone. The widget is optional.

### Prefer to review the installer first?

The download button saves a standalone Bash script. A browser download alone does not run it. You can also fetch, verify and inspect the files from Termux.

```bash
mkdir -p ~/dune-release && cd ~/dune-release
url=https://github.com/GhostLORD-Void/termux-dune/releases/download/v1.0.0
curl -fLO "$url/install.sh" && curl -fLO "$url/SHA256SUMS"
sha256sum -c SHA256SUMS
less install.sh
```

After reviewing the script and checking the hash, run `bash install.sh`. From a Git checkout, run `bash install.sh` at the repository root with the adjacent `src` directory intact.

## Make it yours

| Command | Result |
| --- | --- |
| `dune-ui` | Open the menu, jump to a folder or view live memory and storage |
| `dune-ui theme ember` | Warm charcoal, golden sunset and terracotta dunes |
| `dune-ui theme oasis` | Deep green, a crescent moon and twinkling stars in the menu |
| `dune-ui theme linen` | Light parchment and rust |
| `dune-ui compact` | Switch to a one-line welcome |
| `dune-ui scenic` | Bring the landscape back on startup |
| `dune-ui art` | Draw the landscape right now |
| `dune-ui info` | Print system meters without opening the menu |
| `dune-ui restore` | Restore your previous settings, then open a new Bash session |

The short command `dune` is available when that name is free. If you already use OCaml Dune, keep using it and call this menu with `dune-ui`.

- **Folders** · Browse to a directory and choose **Use this folder**. The current shell changes directory without losing the command you were typing.
- **Palette** · Highlight a palette for a preview, then press Enter to apply it.
- **Swipe up** · Swipe up on DUNE to search history, on ESC to clear, or on an arrow for Home, End or page navigation.
- **Prompt** · See the working directory, the Git branch when Git is available, a star for tracked changes and the exit code after a failed command.

## Compatibility and rollback

Use Termux on Android with Bash 5.1 or newer. The installer uses `pkg` for Python 3.10+ and `ttf-dejavu` when missing. Git is optional. If curl is missing, run `pkg install curl`. The installer leaves your login shell unchanged. Start Bash to use the menu if your default shell is Zsh or Fish.

DUNE adds marked sections to `~/.bashrc` and `~/.termux/termux.properties`. It applies its palette to `~/.termux/colors.properties` and copies DejaVu Sans Mono to `~/.termux/font.ttf`. Native settings affect all Termux sessions. Put `DUNE_PROMPT=0`, `DUNE_GIT=0` or `DUNE_QUIET=1` before the DUNE section of your Bash configuration to keep another prompt, skip Git checks or hide the welcome artwork.

The first snapshot stays in `~/.config/termux-dune/backup-*` across reinstalls. Keep backups private because they can include shell settings. Restore keeps edits outside the marked sections and reinstates the original font and colors. Packages, code and backups remain on disk. If your shell startup is broken, run this from a working Termux shell.

```bash
python3 -ISB ~/.config/termux-dune/manage.py restore
```

## Verify and build

The release builder embeds just the three files in `src/` as readable text and checks each file before installation. Tests use disposable home directories and simulated package and reload commands.

```bash
python3 -B -m unittest discover -s tests -v
python3 -B tools/bundle.py
(cd dist && sha256sum -c SHA256SUMS)
```
