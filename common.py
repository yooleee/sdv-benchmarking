# =============================================================================
# common.py
# -----------------------------------------------------------------------------
# Responsible for: Small helpers and constants that several modules share: the
#                  project error type, the project root, evidence-file helpers,
#                  save fingerprints and the preserved Spring 1 save location.
# Role in project: Imported by the play loop, the run harness and the offline
#                  analysis code. It exists so those modules do not have to
#                  import a whole experiment script to reach a five-line helper.
# Assumptions: Standard library only. It must never import StarDojo or any
#              other project module, so offline analysis works without the
#              game client being importable.
# =============================================================================

from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree

PROJECT = Path(__file__).resolve().parent
# The preserved Year 1 Spring 1 save that every comparison starts from. The copy under
# runs/ is local evidence (gitignored), so these paths only resolve on the original machine.
SLOT = "Run2_454153681"
START = PROJECT / "runs" / "20261114-one-day-retry" / "pair" / "starting-save" / SLOT / SLOT


class TrialError(Exception):
    """The trial could not establish one of its required conditions."""


def point(value):
    """
    Decode a mod tile position into integer tile coordinates.

    Args:
        value: Either a player Point as a dict with "X" and "Y" keys, or a furniture/warp
            Vector2 serialized by the mod as the string "x,y".

    Returns:
        A tuple (x, y) of ints.

    Why:
        The mod reports positions in two shapes depending on the game type behind them.
        Decoding in one place keeps every caller comparing plain integer tuples.
    """
    if isinstance(value, str):
        x, y = value.split(",")
        return int(x), int(y)
    return value["X"], value["Y"]


def file_hash(path):
    """
    Return the SHA-256 hex digest of a file's bytes.

    Args:
        path: pathlib.Path of the file to hash.

    Returns:
        The 64-character hex digest as a str.

    Why:
        Runs record the hashes of their inputs (save, config, DLL, source) so a later
        process can verify it is using the same inputs before spending anything.
    """
    return sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    """
    Write one readable JSON evidence file, refusing to overwrite an existing one.

    Args:
        path: pathlib.Path of the file to create.
        value: Any JSON-serializable value.

    Returns:
        None. Raises FileExistsError if the path already exists.

    Why:
        Evidence files are written once and never revised. Opening with mode "x" turns an
        accidental reuse of an output directory into an error instead of silent data loss.
    """
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def save_identity(path):
    """
    Return the identity and content hash of an on-disk Year 1 Spring 1 Stardew save.

    Args:
        path: pathlib.Path of the main save file inside its matching save folder.

    Returns:
        A dict with "slot" (the load-slot name), "save_id" and "sha256".
        Raises ValueError if the file is not a Year 1 Spring 1 main save.

    Why:
        The actual save file supplies both its named load slot and repeatable bytes. A
        run which sleeps may advance this file, so it must be verified again before reuse.
    """
    data = path.read_bytes()
    root = ElementTree.fromstring(data)
    save_id = root.findtext("uniqueIDForThisGame")
    if (root.findtext("year"), root.findtext("currentSeason"), root.findtext("dayOfMonth")) != ("1", "spring", "1"):
        raise ValueError("Select a Year 1 Spring 1 save file.")
    if not save_id or path.name != path.parent.name or not path.name.endswith("_" + save_id):
        raise ValueError("Select the main file inside its matching Stardew save folder.")
    return {"slot": path.name, "save_id": save_id, "sha256": sha256(data).hexdigest()}


def save_fingerprint(path):
    """
    Identify a main save by its contents together with its companion SaveGameInfo file.

    Args:
        path: pathlib.Path of the main save file. SaveGameInfo must sit beside it.

    Returns:
        The save_identity dict plus "info_sha256" for the companion file.

    Why:
        The game loads both files, so two runs only share a starting state when both match.
    """
    return {**save_identity(path), "info_sha256": file_hash(path.with_name("SaveGameInfo"))}
