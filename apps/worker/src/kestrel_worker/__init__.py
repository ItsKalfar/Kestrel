"""kestrel-worker: background jobs. For now, indexing one event from a local folder."""

import os
from pathlib import Path
from typing import Annotated

import boto3
import typer
from kestrel_core.events import event_prefix, index_event
from kestrel_core.models import SFace, YuNet, align

app = typer.Typer(no_args_is_help=True)

YUNET_FILE = "face_detection_yunet_2026may.onnx"
SFACE_FILE = "face_recognition_sface_2021dec.onnx"
MODEL = "yunet-2026may+sface-2021dec"


@app.callback()
def worker() -> None:
    """Kestrel background jobs."""


@app.command("index-event")
def index_event_command(
    folder: Annotated[Path, typer.Argument(exists=True, file_okay=False, help="Folder of the event's JPEG and PNG photos.")],
    event: Annotated[str, typer.Option(help="Event ID: letters, digits, '-' or '_'.")],
    models: Annotated[Path, typer.Option(help="Folder with the weights from models/download.py.")] = Path("models"),
    long_edge: Annotated[int, typer.Option(help="Shrink photos to this long edge before detecting faces.")] = 640,
) -> None:
    """Find every face in FOLDER and store the event's photos, vectors and face list.

    Storage settings come from the environment (see .env.example), for example:
    uv run --env-file .env --package kestrel-worker kestrel-worker index-event --event demo ./photos
    """
    try:
        event_prefix(event)
    except ValueError as error:
        raise typer.BadParameter(str(error), param_hint="--event") from None
    bucket = os.environ.get("R2_BUCKET")
    if not bucket:
        raise typer.BadParameter("R2_BUCKET is not set; load .env (see .env.example)", param_hint="environment")
    summary = index_event(
        event,
        folder,
        boto3.client("s3"),
        bucket,
        YuNet(models / YUNET_FILE),
        SFace(models / SFACE_FILE),
        align,
        MODEL,
        long_edge,
    )
    typer.echo(f"event {event}: {summary.photos} photos, {summary.faces} faces, "
               f"{summary.photos_without_face} photos with no face, {summary.seconds:.1f} s")
    if summary.failed:
        typer.echo(f"could not read {len(summary.failed)} file(s): {', '.join(summary.failed)}", err=True)


def main() -> None:
    app()
