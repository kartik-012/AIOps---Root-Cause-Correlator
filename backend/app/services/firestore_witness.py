"""A single Firestore document stores a version stamp, never application data."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
from uuid import UUID

import httpx
from sqlalchemy.exc import SQLAlchemyError


def document_path(url):
    match = re.fullmatch(r"firestore://([a-z][a-z0-9-]{4,28}[a-z0-9])/([a-z][a-z0-9_-]{1,62})", url)
    if not match:
        raise ValueError("Invalid Firestore witness path")
    project, group = match.groups()
    return f"projects/{project}/databases/(default)/documents/aiops_witness/{group}"


def mounted_token():
    # A credential sidecar can rotate the token without restarting the app.
    try:
        token = Path(os.environ["WITNESS_TOKEN_FILE"]).read_text(encoding="utf-8").strip()
    except (KeyError, OSError, UnicodeError):
        raise SQLAlchemyError("Witness credential unavailable") from None
    if not token or not token.isascii() or not token.isprintable() or " " in token:
        raise SQLAlchemyError("Invalid witness credential")
    return token


def values(epoch, generation):
    if (type(epoch) is not int or not 0 < epoch < 2**63 or not isinstance(generation, str)
            or str(UUID(generation)) != generation):
        raise ValueError("Invalid witness version")
    return {"epoch": {"integerValue": str(epoch)}, "generation": {"stringValue": generation}}


class FirestoreWitness:
    def __init__(self, url, token=mounted_token, transport=None):
        self.endpoint = "https://firestore.googleapis.com/v1/" + document_path(url)
        self.token = token
        self.transport = transport

    def request(self, method, **kwargs):
        try:
            with httpx.Client(timeout=6, trust_env=False, follow_redirects=False,
                              transport=self.transport) as client:
                credential = self.token()
                response = client.request(method, self.endpoint,
                                          headers={"Authorization": "Bearer " + credential}, **kwargs)
                # A mounted token may have rotated during the request. Never retry a vote.
                if method == "GET" and response.status_code == 401:
                    fresh = self.token()
                    if credential != fresh:
                        response = client.request(method, self.endpoint,
                                                  headers={"Authorization": "Bearer " + fresh}, **kwargs)
                if response.status_code != 200:
                    raise SQLAlchemyError(f"Witness refused operation ({response.status_code})")
                return response.json()
        except (httpx.HTTPError, ValueError, TypeError, OSError):
            raise SQLAlchemyError("Witness unavailable or invalid response") from None

    def read(self):
        from app.services.failback import Version
        doc = self.request("GET")
        try:
            fields = doc["fields"]
            epoch = int(fields["epoch"]["integerValue"])
            generation = fields["generation"]["stringValue"]
            revision = doc["updateTime"]
            if fields != values(epoch, generation) or not isinstance(revision, str) or not revision:
                raise ValueError
            return Version(epoch, generation, True), revision
        except (KeyError, ValueError, TypeError, AttributeError):
            raise SQLAlchemyError("Invalid witness document") from None

    def create(self, stamp):
        """Explicit provisioning only. A missing document must stop runtime transactions."""
        self.request("PATCH", params={"currentDocument.exists": "false"},
                     json={"fields": values(*stamp)})

    def compare_and_set(self, revision, stamp):
        if not revision:
            raise SQLAlchemyError("Missing witness revision")
        self.request("PATCH", params={"currentDocument.updateTime": revision},
                     json={"fields": values(*stamp)})


@dataclass
class PendingVote:
    witness: FirestoreWitness
    original: tuple
    revision: str
    pending: tuple | None = None

    def stage(self, stamp):
        if stamp[0] <= self.original[0] or self.pending is not None:
            raise SQLAlchemyError("Refusing a repeated or stale witness update")
        self.pending = stamp

    def commit(self):
        if self.pending is not None:
            self.witness.compare_and_set(self.revision, self.pending)
