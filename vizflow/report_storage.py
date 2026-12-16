"""Immutable downloaded report snapshots, partitioned by source database.

Call only after checking access to the requested prediction. The cache itself
is never publicly served; all downloads go through the authorized API route.
"""
import hashlib
import os
import tempfile
from pathlib import Path
from .config import get_settings


def saved_report(database_key: str, prediction_id: str, build, root: Path | None = None) -> bytes:
    root = Path(root) if root is not None else get_settings().vizflow_reports_dir
    source = hashlib.sha256(database_key.encode()).hexdigest()
    name = hashlib.sha256(prediction_id.encode()).hexdigest() + '.pdf'
    directory = root / source
    target = directory / name
    if target.is_file():
        return target.read_bytes()
    pdf = build()
    if not pdf.startswith(b'%PDF-'):
        raise ValueError('Report generation did not produce a PDF.')
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Publish only a complete PDF. Concurrent downloads keep the first snapshot.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=directory, suffix='.tmp', delete=False) as file:
            temporary = Path(file.name)
            file.write(pdf)
            file.flush()
            os.fsync(file.fileno())
        try:
            os.link(temporary, target)
        except FileExistsError:
            pass
        return target.read_bytes()
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
