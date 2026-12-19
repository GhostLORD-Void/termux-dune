"""Build a self-contained, inspectable release from a fixed list of files."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build():
    template = (ROOT / "install.sh").read_text()
    before, rest = template.split("    # BEGIN LOCAL SOURCE\n")
    _, after = rest.split("    # END LOCAL SOURCE\n")
    chunks = [before]
    for name in ("studio.py", "dune.bash", "manage.py"):
        data = (ROOT / "src" / name).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        marker = f"DUNE_{digest[:20]}"
        if not data.endswith(b"\n") or marker.encode() in data:
            raise ValueError(f"Unexpected file contents in {name}")
        chunks.extend([
            f"""    cat > "$stage/{name}" <<'{marker}'\n""",
            data.decode(),
            marker + "\n",
            f"""    (cd "$stage" && echo '{digest}  {name}' | sha256sum -c - >/dev/null)\n""",
        ])
    chunks.append(after)
    return "".join(chunks).encode()


if __name__ == "__main__":
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    data = build()
    (dist / "install.sh").write_bytes(data)
    (dist / "install.sh").chmod(0o755)
    digest = hashlib.sha256(data).hexdigest()
    (dist / "SHA256SUMS").write_text(f"{digest}  install.sh\n")
    print(f"Built {len(data)} bytes · {digest}")
