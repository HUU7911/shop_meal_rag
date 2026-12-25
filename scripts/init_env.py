"""Generate local credentials without printing them or overwriting an existing .env."""

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    path = ROOT / ".env"
    template = (ROOT / ".env.example").read_text(encoding="utf-8")
    lines = []
    for line in template.splitlines():
        key, _, value = line.partition("=")
        if value.startswith("change_"):
            line = f"{key}={secrets.token_hex(48)}"
        lines.append(line)
    try:
        with path.open("x", encoding="utf-8") as output:
            output.write("\n".join(lines) + "\n")
    except FileExistsError:
        print("Existing .env preserved.")
    else:
        print("Created local .env. Keep this file private.")


if __name__ == "__main__":
    main()
