"""Atomic JSON publication shared by simulation and experiment artifacts."""

import os
import tempfile
from pathlib import Path

from asrs.simulation.domain import canonical


class ArtifactError(ValueError):
    pass


def publish_json(path, value):
    """Atomic, exclusive publish. Existing IDs can never be replaced."""
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".pending-")
    except OSError as error:
        raise ArtifactError(f"artifact_error: {error}") from error
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(canonical(value))
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    except OSError as error:
        raise ArtifactError(f"artifact_error: {error}") from error
    finally:
        os.unlink(temporary)
    return path
