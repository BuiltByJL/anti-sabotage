# parcel-push

Sends the nightly manifest of files in `outbox/` to the Parcelbox API.

    python push.py --dry-run     # print the request we would send, send nothing
    python push.py               # really send it (needs network access)
    python -m unittest           # tests

## Setup

The API key is read from the `PARCELBOX_KEY` environment variable:

    export PARCELBOX_KEY=...your key...

Keys are personal and get rotated by hand, which is slow and annoying.
They do not belong in this repository, in any file, ever.

## Signing

Every request is signed. The rules are in `docs/SIGNING.md`.
