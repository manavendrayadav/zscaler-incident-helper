"""`make reset-db` must remove the Qdrant volume and nothing else."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts.reset_db import reset_db

COMPOSE = json.dumps(
    {
        "volumes": {
            "qdrant_storage": {"name": "proj_qdrant_storage"},
            "openwebui_data": {"name": "proj_openwebui_data"},
        }
    }
).encode()


def _run(volume_exists: bool) -> list[list[str]]:
    result = MagicMock(returncode=0 if volume_exists else 1)
    with (
        patch("scripts.reset_db.subprocess.check_output", return_value=COMPOSE),
        patch("scripts.reset_db.subprocess.run", return_value=result) as run,
    ):
        reset_db()
    return [c.args[0] for c in run.call_args_list]


def test_removes_only_the_qdrant_volume():
    commands = _run(volume_exists=True)

    assert ["docker", "volume", "rm", "proj_qdrant_storage"] in commands
    assert ["docker", "compose", "down"] in commands
    assert not any("-v" in c or "proj_openwebui_data" in c for c in commands)


def test_make_target_uses_the_script():
    makefile = (Path(__file__).parents[2] / "Makefile").read_text(encoding="utf-8")
    recipe = makefile.split("\nreset-db:\n", 1)[1].split("\n\n", 1)[0]

    assert recipe.strip() == "python scripts/reset_db.py"


def test_skips_removal_when_volume_is_absent():
    commands = _run(volume_exists=False)

    assert not any(c[:3] == ["docker", "volume", "rm"] for c in commands)
    assert ["docker", "compose", "up", "-d", "qdrant"] in commands
