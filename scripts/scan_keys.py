"""Fails if any secret value from backend/.env (or deploy.env) appears in a file git would commit.
  python3 scripts/scan_keys.py      (run before every push; prints file names only, never the values)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_NAMES = ("URL", "MODEL", "MODE", "ORIGINS", "FROM", "DOMAIN", "REGION", "PORT", "VOICE", "TZ", "LANG")


def secrets() -> dict[str, str]:
    out = {}
    for env in (ROOT / "backend/.env", ROOT / "deploy.env"):
        if not env.exists():
            continue
        for line in env.read_text().splitlines():
            if "=" not in line or line.lstrip().startswith("#"):
                continue
            k, v = line.split("=", 1)
            v = v.strip().strip('"').strip("'")
            if len(v) >= 12 and not any(s in k for s in SKIP_NAMES) and v.lower() not in ("true", "false"):
                out[k.strip()] = v
    return out


def main() -> None:
    files = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                           capture_output=True, check=True).stdout.decode().split("\0")
    found = []
    vals = secrets()
    for f in filter(None, files):
        p = ROOT / f
        if not p.is_file() or p.stat().st_size > 20_000_000:
            continue
        data = p.read_bytes()
        for k, v in vals.items():
            if v.encode() in data:
                found.append((f, k))
    for f, k in found:
        print(f"SECRET {k} found in {f}")
    print(f"scanned {len([f for f in files if f])} files for {len(vals)} secret values: {'FOUND' if found else 'clean'}")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
