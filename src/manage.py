"""DUNE installer. Keep configuration snapshots private and reversible."""
import fcntl
import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
from studio import active, config

HOME = Path.home()
ROOT = HOME / ".config/termux-dune"
PREFIX = Path(os.environ["PREFIX"])
FONT = PREFIX / "share/fonts/TTF/DejaVuSansMono.ttf"
FILES = {
    "bashrc": HOME / ".bashrc",
    "properties": HOME / ".termux/termux.properties",
    "colors": HOME / ".termux/colors.properties",
    "font": HOME / ".termux/font.ttf",
}
CODE = ("studio.py", "dune.bash", "manage.py")
START = b"# >>> termux-dune >>>"
END = b"# <<< termux-dune <<<"
HOOK = '[[ ! -r "$HOME/.config/termux-dune/dune.bash" ]] || source "$HOME/.config/termux-dune/dune.bash"'
KEYS = [
    [
        {"key": "F12", "display": "DUNE", "popup": {"macro": "CTRL r", "display": "FIND"}},
        {"key": "ESC", "popup": {"macro": "CTRL l", "display": "CLR"}},
        {"key": "TAB", "popup": "="},
        {"key": "/", "popup": "~"},
        {"key": "-", "popup": "_"},
        {"key": "UP", "popup": "PGUP"},
        "KEYBOARD",
    ],
    [
        "CTRL", "ALT",
        {"key": "|", "popup": "&"},
        {"key": ".", "popup": ".."},
        {"key": "LEFT", "popup": "HOME"},
        {"key": "DOWN", "popup": "PGDN"},
        {"key": "RIGHT", "popup": "END"},
    ],
]
OPTIONS = {
    "terminal-cursor-style": "block",
    "terminal-cursor-blink-rate": "0",
    "terminal-margin-horizontal": "8",
    "terminal-margin-vertical": "6",
    "extra-keys-style": "default",
    "extra-keys-text-all-caps": "true",
    "extra-keys": json.dumps(KEYS, separators=(",", ":")),
}
PROPS = "\n".join(f"{k} = {v}" for k, v in OPTIONS.items())


def check_path(p):
    if p.is_symlink() or (p.exists() and not p.is_file()):
        raise ValueError(f"Expected a regular file at {p}")


def read(p):
    check_path(p)
    if not p.exists():
        return None
    return p.read_bytes(), stat.S_IMODE(p.stat().st_mode)


def write(p, entry):
    check_path(p)
    if entry is None:
        p.unlink(missing_ok=True)
        return
    data, mode = entry
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), mode & 0o777)
            os.fsync(f.fileno())
            os.replace(tmp, p)
        finally:
            tmp.unlink(missing_ok=True)


def save_snapshot(values):
    directory = Path(tempfile.mkdtemp(prefix="backup-", dir=ROOT))
    manifest = {}
    for name, entry in values.items():
        if entry is None:
            manifest[name] = None
        else:
            data, mode = entry
            write(directory / name, (data, 0o600))
            manifest[name] = [hashlib.sha256(data).hexdigest(), mode]
    write(directory / "manifest.json", (json.dumps(manifest).encode(), 0o600))
    return directory


def load_snapshot(directory):
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Original backup missing")
    meta = json.loads((directory / "manifest.json").read_bytes())
    result = {}
    for name in FILES:
        if meta[name] is None:
            result[name] = None
        else:
            data = (directory / name).read_bytes()
            digest, mode = meta[name]
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Backup integrity check failed for {name}")
            result[name] = data, mode
    return result


def remove_block(data):
    if START not in data and END not in data:
        return data
    if data.count(START) != 1 or data.count(END) != 1:
        raise ValueError("Ambiguous DUNE markers. Check your configuration.")
    before, _, rest = data.partition(START)
    if END not in rest:
        raise ValueError("Damaged DUNE markers")
    _, _, after = rest.partition(END)
    left = before.removesuffix(b"\n\n")
    right = after.removeprefix(b"\n")
    join = b"\n" if left and right and not left.endswith(b"\n") else b""
    return left + join + right


def with_block(entry, body):
    data, mode = entry or (b"", 0o600)
    block = b"\n\n" + START + b"\n" + body.encode() + b"\n" + END + b"\n"
    return remove_block(data) + block, mode


def restored_text(entry, original, body):
    # Exact first-launch state when unchanged. Retain edits made outside the block.
    if entry is None:
        return original
    if entry[0] == with_block(original, body)[0]:
        return original
    plain = remove_block(entry[0])
    if not plain and original is None:
        return None
    return plain, entry[1]


def verify_shell(entry):
    if entry is not None:
        subprocess.run(["bash", "-n"], input=entry[0], check=True)


def reload_style():
    subprocess.run([str(PREFIX / "bin/termux-reload-settings")], timeout=15, check=True)


def apply(action):
    state = ROOT / "active"
    record = read(state)
    current = {k: read(p) for k, p in FILES.items()}
    if record:
        name = record[0].decode()
        if not name.startswith("backup-") or Path(name).name != name:
            raise ValueError("Invalid backup pointer")
        original = load_snapshot(ROOT / name)
    elif action == "restore":
        print("DUNE is already inactive.")
        return
    else:
        original = current
    paths = dict(FILES)
    changes = {}
    if action == "restore":
        new = dict(original)
        new["bashrc"] = restored_text(current["bashrc"], original["bashrc"], HOOK)
        new["properties"] = restored_text(current["properties"], original["properties"], PROPS)
    else:
        if not FONT.is_file():
            raise ValueError("DejaVu Sans Mono is missing. Install ttf-dejavu.")
        for name in CODE:
            src = (SOURCE / name).read_bytes()
            if name.endswith(".py"):
                compile(src, name, "exec")
            else:
                verify_shell((src, 0o600))
            path = ROOT / name
            check_path(path)
            changes[path] = (src, 0o600)
        palette = active() if record else "ember"
        new = {
            "bashrc": with_block(current["bashrc"], HOOK),
            "properties": with_block(current["properties"], PROPS),
            "colors": (config(palette).encode(), 0o600),
            "font": (FONT.read_bytes(), 0o600),
        }
    verify_shell(new["bashrc"])
    if record and action == "install" and current == new and all(
        read(p) == data for p, data in changes.items()
    ):
        print("DUNE is already installed. Open a new Bash session and run dune-ui.")
        return
    backup = save_snapshot(current)
    changes.update({p: new[k] for k, p in paths.items() if new[k] != current[k]})
    changes[state] = None if action == "restore" else record or (backup.name.encode(), 0o600)
    undo = {p: read(p) for p in changes}
    if any(read(p) != current[n] for n, p in paths.items()):
        raise ValueError("Configuration changed during installation. Please retry.")
    written = []
    try:
        for p, entry in changes.items():
            write(p, entry)
            written.append(p)
        reload_style()
    except BaseException:
        for p in reversed(written):
            write(p, undo[p])
        try:
            reload_style()
        except (OSError, subprocess.SubprocessError):
            pass
        raise
    print("Backup saved in", backup)
    if action == "install":
        print("DUNE installed. Open a new Bash session and press DUNE or run dune-ui.")
    else:
        print("Original settings restored. Open a new Bash session.")


def main(action):
    if action not in ("install", "restore"):
        raise ValueError("Expected install or restore")
    os.umask(0o077)
    if ROOT.is_symlink() or (HOME / ".termux").is_symlink():
        raise ValueError("DUNE cannot safely change a linked settings directory.")
    if ROOT.exists() and not (ROOT / ".lock").is_file() and any(ROOT.iterdir()):
        raise ValueError(f"Existing directory is not managed by DUNE: {ROOT}")
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    (HOME / ".termux").mkdir(mode=0o700, exist_ok=True)
    check_path(ROOT / ".lock")
    with (ROOT / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        apply(action)


if __name__ == "__main__":
    try:
        main(sys.argv[1] if len(sys.argv) == 2 else "")
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"DUNE · {error}")
