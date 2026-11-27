"""Kestrel HTTP API.

    uv run --env-file .env --package kestrel-api uvicorn kestrel_api.main:app

Selfies are read into memory with a size cap and parsed there; they are never written to
disk or storage, and never logged. (Starlette's own form parser spools uploads over 1 MB to
a temporary file, so it is not used for selfies.)
"""

import email.parser
import email.policy
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Protocol

import boto3
import pyvips
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from kestrel_core.events import event_prefix
from kestrel_core.models import MODEL, SFACE_FILE, YUNET_FILE, SFace, YuNet, align
from kestrel_core.search import EventNotFound, EventSearch, Match, NoFaceFound
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

# Limits and settings, in one place.
MAX_SELFIE_BYTES = 10 * 1024 * 1024
MAX_SELFIES = 3
MAX_REQUEST_BYTES = MAX_SELFIES * MAX_SELFIE_BYTES + 64 * 1024  # room for multipart headers
PHOTO_URL_SECONDS = 15 * 60
CORS_ORIGINS = os.environ.get("KESTREL_CORS_ORIGINS", "http://localhost:3000").split(",")
MODELS_DIR = Path(os.environ.get("KESTREL_MODELS_DIR", "models"))


class Searcher(Protocol):
    def search(self, event_id: str, selfies: list[bytes]) -> list[Match]: ...
    def photo_url(self, key: str) -> str: ...


class StorageSearcher:
    """EventSearch plus presigned photo URLs, built once at startup."""

    def __init__(self) -> None:
        bucket = os.environ.get("R2_BUCKET")
        if not bucket:
            raise RuntimeError("R2_BUCKET is not set; start with --env-file .env (see .env.example)")
        self.s3, self.bucket = boto3.client("s3"), bucket
        self.events = EventSearch(
            self.s3, bucket, YuNet(MODELS_DIR / YUNET_FILE), SFace(MODELS_DIR / SFACE_FILE), align, MODEL
        )

    def search(self, event_id: str, selfies: list[bytes]) -> list[Match]:
        return self.events.search(event_id, selfies)

    def photo_url(self, key: str) -> str:
        return self.s3.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=PHOTO_URL_SECONDS
        )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.searcher = StorageSearcher()  # loads the models once
    yield


app = FastAPI(title="Kestrel API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["GET", "POST"], allow_headers=["*"])


def get_searcher(request: Request) -> Searcher:
    return request.app.state.searcher


class PhotoMatch(BaseModel):
    photo: str  # file name within the event
    score: float
    url: str  # presigned, valid for PHOTO_URL_SECONDS


class SearchResponse(BaseModel):
    matches: list[PhotoMatch]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/events/{event_id}/search",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["selfies"],
                        "properties": {"selfies": {"type": "array", "items": {"type": "string", "format": "binary"}}},
                    }
                }
            },
        }
    },
)
async def search_event(
    event_id: str, request: Request, searcher: Annotated[Searcher, Depends(get_searcher)]
) -> SearchResponse:
    """Photos in the event that show the person in the selfies (field `selfies`, up to 3 images), best first."""
    try:
        prefix = event_prefix(event_id)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    selfies = parse_selfies(request.headers.get("content-type", ""), await read_body(request))
    try:
        matches = await run_in_threadpool(searcher.search, event_id, selfies)
    except EventNotFound:
        raise HTTPException(404, "event not found") from None
    except NoFaceFound:
        raise HTTPException(422, "no face found in the selfie") from None
    except pyvips.Error:
        raise HTTPException(422, "could not read the selfie as an image") from None
    return SearchResponse(
        matches=[
            PhotoMatch(photo=m.photo.removeprefix(f"{prefix}photos/"), score=round(m.score, 4), url=searcher.photo_url(m.photo))
            for m in matches
        ]
    )


async def read_body(request: Request) -> bytes:
    """The request body, in memory, refusing anything over MAX_REQUEST_BYTES."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_REQUEST_BYTES:
        raise HTTPException(413, "upload too large")
    body = bytearray()
    async for chunk in request.stream():  # also caps bodies sent without a Content-Length
        body += chunk
        if len(body) > MAX_REQUEST_BYTES:
            raise HTTPException(413, "upload too large")
    return bytes(body)


def parse_selfies(content_type: str, body: bytes) -> list[bytes]:
    """The `selfies` parts of a multipart/form-data body, parsed in memory."""
    if not content_type.startswith("multipart/form-data"):
        raise HTTPException(422, "send the selfies as multipart/form-data in the field 'selfies'")
    message = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
        b"Content-Type: " + content_type.encode("latin-1") + b"\r\n\r\n" + body
    )
    selfies = []
    for part in message.iter_parts():
        if part.get_param("name", header="content-disposition") != "selfies":
            continue
        data = part.get_payload(decode=True)
        if not isinstance(data, bytes) or not data:
            raise HTTPException(422, "empty selfie")
        if len(data) > MAX_SELFIE_BYTES:
            raise HTTPException(413, f"each selfie must be at most {MAX_SELFIE_BYTES // (1024 * 1024)} MB")
        selfies.append(data)
    if not selfies:
        raise HTTPException(422, "send at least one image in the field 'selfies'")
    if len(selfies) > MAX_SELFIES:
        raise HTTPException(422, f"send at most {MAX_SELFIES} selfies")
    return selfies
