"""Shared configuration bootstrap, executed inside the pinned runtime image."""
import argparse
import base64
import os
from pathlib import Path
import re
import secrets

WEB_KEYS = ("WEB_ENGINE_TOKEN", "WEB_SETUP_CODE", "MERIDIAN_MASTER_KEY")


def secret(key):
    if key == "MERIDIAN_MASTER_KEY":
        return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
    return secrets.token_hex(32)


def write_private(path, value):
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        stream.write(value)


def prepare(root, profile):
    path = root / ".env"
    if not path.exists():
        generated = (*WEB_KEYS, "POSTGRES_PASSWORD", "N8N_DB_PASSWORD", "N8N_ENCRYPTION_KEY",
                     "ENGINE_DB_PASSWORD", "ENGINE_API_TOKEN")
        template = (root / ".env.example").read_text()
        lines = []
        for line in template.splitlines():
            if line.endswith("=") and line[:-1] in generated:
                line += secret(line[:-1])
            if line == "MERIDIAN_PROFILE=server" and profile == "desktop":
                line = "MERIDIAN_PROFILE=desktop"
            if line == "MERIDIAN_RESTART=unless-stopped" and profile == "desktop":
                line = "MERIDIAN_RESTART=no"
            lines.append(line)
        write_private(path, "\n".join(lines) + "\n")
        return
    original = path.read_text()
    updated = original
    for key in WEB_KEYS:
        if not re.search(rf"^{key}=.+", original, re.MULTILINE):
            value = f"{key}={secret(key)}"
            if re.search(rf"^{key}=$", updated, re.MULTILINE):
                updated = re.sub(rf"^{key}=$", value, updated, flags=re.MULTILINE)
            else:
                updated = updated.rstrip("\n") + f"\n{value}\n"
    if updated != original:
        temporary = path.with_suffix(".bootstrap")
        write_private(temporary, updated)
        try:
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="server", choices=("server", "desktop"))
    args = parser.parse_args()
    prepare(Path("/checkout"), args.profile)


if __name__ == "__main__":
    main()
