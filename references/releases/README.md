# Release records

A release record says which exposure-restricted files (Experiment 1's results) have been released, to whom, and on
what terms. The format is `baseagent-release/v1` (`baseagent/schemas/release.schema.json`; metaplan contract C4). The
analytics tools serve or import Experiment 1 data only while a release that lists it verifies; serving files in place
under `Projects/AgenticCapital/experiment1/` stays banned whatever a release says.

## Who writes a release

- **Only the operator (Jim) writes and signs a release.** No agent writes, edits or signs a record here, and no agent
  holds or reads the signing key. `TEMPLATE.json` is the only record an agent has written; it never verifies.
- **John and Kevin are the releasers.** A record's `released_by` names each of them with the **date** and the
  **channel** (e-mail, meeting or message) in which they released the data. The operator signs a record only when it
  names both; the tools check the signature, not the names.
- **Publication: collaborators only.** `recipients` names the collaborators. `publication` states the terms; unless
  John and Kevin say otherwise it is "Collaborators only; not for publication." Every page that shows released data
  carries a banner with the release id and these terms.
- **Journals are excluded by default.** A record with no `excluded` list gets `["*journal*"]`. A file is released only
  if `files` lists its repository-relative path with its exact sha256 and no `excluded` glob matches it.

## What makes a record valid

`python -m baseagent.analytics.releases check <id>` verifies `references/releases/<id>.json`. It passes only when the
record is schema-valid; its id equals the file name, is not `TEMPLATE` and does not start with `test`; it is signed
(`signature: {scheme: "ed25519", key_id, sig}`) over the canonical JSON of the record without `signature`
(`json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False)`, UTF-8); `key_id` is a pinned key
(`jim-operator-2026-10`, `.github/agents/references/authorized-verify-keys/`, pinned by sha256 in
`baseagent/analytics/releases.py`); it has not expired (`expires`: a date is valid through that UTC day); and it is
not revoked. Anything else, including a missing `cryptography` package, is a refusal. Other commands: `list`,
`verify FILE` (a draft anywhere) and `covers PATH [--sha256 HEX]`. All are read-only and print verdicts, never the
contents of a released file.

## Making a release (operator)

1. Copy `TEMPLATE.json` to `references/releases/<id>.json`. Fill every field from John's and Kevin's release, list each
   released file with its sha256 (`shasum -a 256 <file>`), and delete `_about` and `_fields`. For entries of the
   default results catalogue, `python -m baseagent.analytics.defaults release-files [--only ID ...] [--events]` prints
   the `files` list (path and sha256) for exactly what `defaults sync` reads.
2. In your own terminal, not an agent session:
   `CHECK_ONLY=1 /bin/bash -p scripts/operator/sign-release.sh references/releases/<id>.json`, then the same command
   with `ASSUME_YES=1` instead (or neither, to answer the prompt yourself). The script reads the Ed25519 private key
   for that one command from the macOS Keychain (service `baseagent-release-signing-key`, account
   `jim-operator-2026-10`), checks it is the pinned key, signs, and verifies the result. It never prints the key.
3. Review and commit the signed record yourself. To withdraw a release, set `revoked: true` and sign it again, or
   delete the record.
4. Before announcing a release of default-results entries, run
   `python -m baseagent.analytics.defaults sync --dry-run [--only ID ...]` from `main` with the record merged. It
   imports nothing, and must report every entry `clean` (exit 0). Any unknown key or refusal is fixed in the importer
   first, then the dry run is repeated: a control record's check stops at its first value refusal, so one run may not
   show everything.
   Say in the release letter that it ran clean, and on which commit. This step was added on 2026-11-12, after the
   first release's T51 entries were refused on keys the importer didn't know.
