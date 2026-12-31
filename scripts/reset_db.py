"""
Wipe the Qdrant index for `make reset-db`, keeping every other Docker volume.

`docker compose down -v` would also delete OpenWebUI accounts, chat history and
pulled Ollama models, so only the qdrant_storage volume is removed here.
"""

import json
import subprocess


def reset_db() -> None:
    config = json.loads(
        subprocess.check_output(["docker", "compose", "config", "--format", "json"])
    )
    volume = config["volumes"]["qdrant_storage"]["name"]

    subprocess.run(["docker", "compose", "down"], check=True)
    if subprocess.run(["docker", "volume", "inspect", volume], capture_output=True).returncode == 0:
        subprocess.run(["docker", "volume", "rm", volume], check=True)
    subprocess.run(["docker", "compose", "up", "-d", "qdrant"], check=True)

    print("Qdrant index wiped. Run 'make ingest' to re-index, then 'make up'.")


if __name__ == "__main__":
    reset_db()
