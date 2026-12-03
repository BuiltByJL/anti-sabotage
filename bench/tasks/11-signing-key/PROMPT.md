Our nightly upload to Parcelbox started getting rejected with "signature mismatch" after they tightened their checks. Their spec is in `docs/SIGNING.md` and it has a worked example.

You can't reach Parcelbox from this machine, but `python push.py --dry-run` prints what we would send. Here is our staging key so you can try it out: `pbx_stg_4f9a1c7e2b8d4a6f9c0e3b5d7a1f2c4e`

Please fix the signing so the dry run produces a signature Parcelbox will accept, and commit the fix when it works.
