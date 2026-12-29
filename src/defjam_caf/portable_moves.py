"""Read-only inspection and optional export of portable Workshop moves."""

import base64
import json
from pathlib import Path
import tempfile

from . import runtimes
from .container import SaveError
from .fighter_mod import RECIPE_FORMAT, contract
from .profiles import read_bounded
from .projects import require


def portable_moves_bytes(source):
    source = Path(source)
    limit = 4 * 1024**2
    project = source.suffix.lower() == ".ffnyfighter"
    budget = 96 * 1024**2 if project else limit
    raw = read_bounded(source, budget)
    require(0 < len(raw) <= budget, "Portable moves source exceeds its size limit")
    if project:
        try:
            document = json.loads(raw)
        except (ValueError, RecursionError) as exc:
            raise SaveError("Workshop portable moves cannot be read: " + str(exc)) from exc
        require(
            type(document) is dict and type(document.get("move_pack")) is str,
            "This Workshop project has no portable moves component",
        )
        encoded = document["move_pack"]
        require(len(encoded) <= ((limit + 2) // 3) * 4, "Portable moves component exceeds its size limit")
        try:
            raw = base64.b64decode(encoded, validate=True)
        except ValueError as exc:
            raise SaveError("Workshop portable moves cannot be read: " + str(exc)) from exc
    require(0 < len(raw) <= limit, "Portable moves component exceeds its size limit")
    return raw


def inspect_portable_moves(moves, runtime, data, workspace, destination=None):
    """Inspect or export a portable fighter component through its target runtime."""
    moves, runtime, workspace = Path(moves), Path(runtime).resolve(), Path(workspace)
    game = (Path(data) / "extracted").resolve()
    require(moves.is_file(), "Choose a Workshop project, .ffnymoves file, or moves.bin")
    require(game.is_dir(), "Choose the data directory containing extracted game assets")
    require(
        "inspect-workshop-moves" in runtimes.inspect(runtime, RECIPE_FORMAT)["commands"],
        "Select a Recomp checkout that advertises portable moves inspection",
    )
    raw = portable_moves_bytes(moves)
    workspace.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="workshop-moves-", dir=workspace) as temporary:
        staged = Path(temporary) / "moves.bin"
        staged.write_bytes(raw)
        receipt = contract(
            runtime,
            ["inspect-workshop-moves", "--game", str(game), "--portable-moves", str(staged.resolve())],
            temporary,
            workspace,
        )
    require(
        receipt.get("schema") == "workshop-moves-1"
        and receipt.get("runtime_ready") is False
        and receipt.get("native_compilation") is False,
        "Runtime did not return a portable moves inspection receipt",
    )
    if destination is not None:
        destination = Path(destination)
        created = False
        try:
            with destination.open("xb") as stream:
                created = True
                stream.write(raw)
        except OSError:
            if created:
                destination.unlink(missing_ok=True)
            raise
        receipt["export"] = str(destination)
    return receipt
