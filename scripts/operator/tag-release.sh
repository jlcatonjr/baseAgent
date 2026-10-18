#!/bin/bash -p
# Privileged mode (-p) is the boundary: bash then ignores BASH_ENV/ENV, imported functions (BASH_FUNC_*%%), SHELLOPTS,
# CDPATH and GLOBIGNORE. Under plain `bash <file>` BASH_ENV runs before line 1 and the shebang is ignored, so ALWAYS
# invoke it as `/bin/bash -p <file>`. The whole body sits inside a keyword-only `if [[ $- == *p* ]]`, which bash parses
# in full before running any of it, so a non-privileged start runs nothing (a tripwire, not a boundary).
if [[ $- == *p* ]]; then
# baseAgent's tracked release signer: sign, verify, push and publish one release tag (an SSH-signed annotated tag).
#
#   TAGGER_EMAIL=<e-mail> /bin/bash -p scripts/operator/tag-release.sh <40-hex commit> <ssh-private-key-path>
#
# Run from a plain Terminal, never from inside an agent session; release scripts extract this file from the verified
# release merge commit, check its blob and its sha256, and run that extracted copy. Before anything is signed it checks:
#   - <commit> is the head of origin/release/X.Y, where X.Y comes from its baseagent/_version.py (fresh clone of the
#     fixed URL);
#   - the tag, derived from baseagent/_version.py at <commit> (X.Y.Z -> vX.Y.Z, X.Y.ZrcN -> vX.Y.Z-rc.N), is not on
#     origin (tags are immutable);
#   - the key's fingerprint is the pinned release key and is listed in ~/.config/agentteams/allowed_signers.
# It signs in that clone, verifies the signature from git's stderr only (whole line, pinned fingerprint), pushes only
# refs/tags/<tag> to the fixed URL, then fetches the tag back from origin into a second fresh clone and verifies it
# again (annotated, the tag object's own name, the signature, peeled to <commit>), and creates the GitHub release
# (a pre-release for rcN) with notes from CHANGELOG.md's section for the version. On success it prints exactly:
#   TAG_OBJECT=<40-hex>
#   PEELED=<40-hex>
# Hardening (agentteams tag-release rev 5, @security 2026-10-18): re-exec under `env -i` with an allowlist; in the
# clean stage the environment must hold only that allowlist and no function may exist; every GIT_*, GH_*,
# GITHUB_TOKEN, DEVELOPER_DIR, TOOLCHAINS, SDKROOT and SSH_AUTH_SOCK is gone; system and global git config ignored;
# fixed PATH; git, ssh-keygen, shasum and gh by absolute path (gh only from a fixed list); the agent socket reaches
# only `git tag -s`. No repository code is executed.
# Release key: don't keep it resident in ssh-agent. Add it just before the SIGN prompt with `ssh-add -c -t 120 <key>`
# and remove it after with `ssh-add -d <key>`, or leave it out of the agent and type its passphrase.
# KEY ROTATION: change RELEASE_FP here, in allowed_signers and in the release policy together.
set -euo pipefail

# ---- 0. Clean environment: re-exec under env -i with an allowlist ------------------------------------------------
if [[ "${_TAGREL_CLEAN:-}" != 1 ]]; then
  [[ -z "${CLAUDECODE:-}" && -z "${CLAUDE_CODE_ENTRYPOINT:-}" ]] || { echo "error: run this from a plain Terminal, not an agent session" >&2; exit 1; }
  exec /usr/bin/env -i _TAGREL_CLEAN=1 HOME="$HOME" USER="${USER:-}" LOGNAME="${LOGNAME:-}" TERM="${TERM:-xterm}" \
      _SOCK="${SSH_AUTH_SOCK:-}" TAGGER_EMAIL="${TAGGER_EMAIL:-}" TAGGER_NAME="${TAGGER_NAME:-jlcatonjr}" \
      PATH=/usr/bin:/bin:/usr/sbin:/sbin /bin/bash -p "$0" "$@"
fi
# Never trust the marker alone: the clean stage holds only the allowlist (plus what bash sets) and no function.
for v in $(compgen -e); do
  case "$v" in
    _TAGREL_CLEAN|HOME|USER|LOGNAME|TERM|_SOCK|TAGGER_EMAIL|TAGGER_NAME|PATH|PWD|OLDPWD|SHLVL|_) ;;
    *) printf 'STOP: unexpected environment variable %s in the clean stage (marker pre-set?)\n' "$v" >&2; exit 1 ;;
  esac
done
[[ -z "$(declare -F)" ]] || { printf 'STOP: a shell function exists in the clean stage\n' >&2; exit 1; }
[[ "$PATH" == /usr/bin:/bin:/usr/sbin:/sbin ]] || { printf 'STOP: PATH is not the fixed value\n' >&2; exit 1; }
for v in ${!GIT_@} ${!GH_@}; do unset "$v"; done
unset GITHUB_TOKEN DEVELOPER_DIR TOOLCHAINS SDKROOT SSH_AUTH_SOCK || true
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null PATH=/usr/bin:/bin:/usr/sbin:/sbin

GIT=/usr/bin/git
SSH_KEYGEN=/usr/bin/ssh-keygen
SHASUM=/usr/bin/shasum
GH=""; for c in /opt/homebrew/bin/gh /usr/local/bin/gh; do [[ -x "$c" ]] && { GH="$c"; break; }; done
[[ -n "$GH" ]] || { echo "STOP: gh not found at /opt/homebrew/bin/gh or /usr/local/bin/gh" >&2; exit 1; }
URL="https://github.com/jlcatonjr/baseAgent.git"
REPO=jlcatonjr/baseAgent
SIGNERS="$HOME/.config/agentteams/allowed_signers"
RELEASE_FP="SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM"
SAN() { LC_ALL=C /usr/bin/tr -cd '\11\12\40-\176'; }

die() { echo "STOP: $*" >&2; exit 1; }
ask() { local a; read -r -p "$1 [y/N] " a < /dev/tty; [[ "$a" == "y" || "$a" == "Y" ]]; }

COMMIT="${1:?usage: TAGGER_EMAIL=... /bin/bash -p $0 <40-hex commit> <ssh-private-key-path>}"
KEY="${2:?usage: TAGGER_EMAIL=... /bin/bash -p $0 <40-hex commit> <ssh-private-key-path>}"
[[ $# -eq 2 ]] || die "exactly two arguments: <40-hex commit> <ssh-private-key-path>"
[[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || die "the commit must be 40 hex characters"
[[ -f "$KEY" ]] || die "signing key not found: $KEY"
[[ -f "$SIGNERS" ]] || die "no $SIGNERS"
[[ -n "${TAGGER_EMAIL:-}" ]] || die "set TAGGER_EMAIL (global git config is not read)"
for bin in "$GIT" "$SSH_KEYGEN" "$SHASUM" "$GH"; do [[ -x "$bin" ]] || die "$bin not found"; done

TMP=$(/usr/bin/mktemp -d); trap '/bin/rm -rf "$TMP"' EXIT
GITX=("$GIT" -c core.hooksPath=/dev/null -c core.fsmonitor=false -c gpg.ssh.program="$SSH_KEYGEN"
      -c user.name="$TAGGER_NAME" -c user.email="$TAGGER_EMAIL")
PUSHX=("${GITX[@]}" -c credential.helper= -c "credential.https://github.com.helper=!'$GH' auth git-credential")

# Verify a tag's signature from stderr only, by whole line, against the pinned key; print nothing on success.
verify_sig() {
  local status good="" line
  status=$("${GITX[@]}" -c gpg.format=ssh -c gpg.ssh.allowedSignersFile="$SIGNERS" tag -v "$1" 2>&1 >/dev/null) \
    || { printf '%s\n' "$status" | SAN >&2; return 1; }
  while IFS= read -r line; do [[ "$line" == 'Good "git" signature for '*" key $RELEASE_FP" ]] && good=1; done <<<"$status"
  [[ -n "$good" ]] || { printf '%s\n' "$status" | SAN >&2; return 1; }
}

# ---- 1. A fresh clone of the fixed URL ----------------------------------------------------------------------------
"${PUSHX[@]}" clone -q --no-checkout "$URL" "$TMP/repo"
cd "$TMP/repo"
[[ "$("$GIT" config --get remote.origin.url)" == "$URL" ]] || die "clone remote is not $URL"
"${PUSHX[@]}" fetch -q origin --tags
"$GIT" cat-file -e "${COMMIT}^{commit}" 2>/dev/null || die "$COMMIT not found in a fresh clone of $URL"

# ---- 2. The tag, from baseagent/_version.py at the commit, and the commit heads its release line ----------------
VERSION=$("$GIT" show "$COMMIT:baseagent/_version.py" | /usr/bin/sed -n 's/^__version__ = "\([^"]*\)"$/\1/p')
[[ "$VERSION" =~ ^([0-9]+\.[0-9]+\.[0-9]+)(rc([0-9]+))?$ ]] || die "unexpected version at $COMMIT: $(printf '%s' "$VERSION" | SAN)"
TAG="v${BASH_REMATCH[1]}${BASH_REMATCH[3]:+-rc.${BASH_REMATCH[3]}}"
PRERELEASE=""; [[ -n "${BASH_REMATCH[3]}" ]] && PRERELEASE="--prerelease"
# The commit must be the head of exactly the release line its version names (X.Y.Z or X.Y.ZrcN -> release/X.Y).
LINE="release/${BASH_REMATCH[1]%.*}"
HEAD_SHA=$("$GIT" rev-parse -q --verify "refs/remotes/origin/$LINE^{commit}") \
  || die "origin has no branch $LINE (the release line for $VERSION)"
[[ "$HEAD_SHA" == "$COMMIT" ]] || die "$COMMIT is not the head of origin/$LINE (head: $HEAD_SHA)"
"${PUSHX[@]}" ls-remote --exit-code --tags "$URL" "refs/tags/$TAG" >/dev/null 2>&1 && die "tag $TAG already exists on origin"
"$GIT" rev-parse -q --verify "refs/tags/$TAG" >/dev/null && die "tag $TAG already exists in the fresh clone"

# ---- 3. The key: the pinned release key, listed in allowed_signers -----------------------------------------------
KEY_FP=$("$SSH_KEYGEN" -lf "$KEY" | /usr/bin/awk '{print $2}')
[[ "$KEY_FP" == "$RELEASE_FP" ]] || die "key $KEY_FP is not the pinned release key $RELEASE_FP"
LISTED=""
while IFS= read -r entry; do
  [[ -z "${entry// }" || "$entry" =~ ^[[:space:]]*# ]] && continue
  key_part=$(printf '%s\n' "$entry" | /usr/bin/grep -o -E '(ssh-(rsa|ed25519)|ecdsa-sha2-[a-z0-9]+|sk-[a-z0-9@.-]+) [A-Za-z0-9+/=]+' | /usr/bin/head -1 || true)
  [[ -n "$key_part" ]] || continue
  printf '%s\n' "$key_part" > "$TMP/k.pub"
  [[ "$("$SSH_KEYGEN" -lf "$TMP/k.pub" | /usr/bin/awk '{print $2}')" == "$KEY_FP" ]] && { LISTED=1; break; }
done < "$SIGNERS"
[[ -n "$LISTED" ]] || die "key $KEY_FP is not in $SIGNERS"

# ---- 4. Release notes: the CHANGELOG.md section for the version (read before signing; nothing executed) ----------
HEADING="## [${VERSION}]"
"$GIT" cat-file blob "$COMMIT:CHANGELOG.md" > "$TMP/CHANGELOG.md"
/usr/bin/awk -v h="$HEADING" 'index($0,h)==1{s=1; next} s && /^## \[/{exit} s' "$TMP/CHANGELOG.md" | SAN > "$TMP/notes.md"
[[ -s "$TMP/notes.md" ]] || die "no CHANGELOG.md section starting with '$HEADING' at $COMMIT"
printf '\nFull changes: [CHANGELOG.md](https://github.com/%s/blob/%s/CHANGELOG.md)\n' "$REPO" "$TAG" >> "$TMP/notes.md"

echo "release:     $TAG (version $VERSION, commit $COMMIT, head of $LINE)" >&2
echo "release key: $KEY_FP (pinned; listed in allowed_signers); tagger $TAGGER_NAME <$TAGGER_EMAIL>" >&2
echo "publish as:  GitHub ${PRERELEASE:+pre-}release" >&2

# ---- 5. Sign in the clone and verify -----------------------------------------------------------------------------
ask "SIGN annotated tag $TAG on $COMMIT (in the temporary clone; nothing pushed yet)?" || die "not signed"
SSH_AUTH_SOCK="$_SOCK" "${GITX[@]}" -c gpg.format=ssh -c user.signingkey="$KEY" tag -s "$TAG" "$COMMIT" \
  -m "baseAgent $VERSION"
verify_sig "$TAG" || die "$TAG did not verify with $RELEASE_FP; NOT pushed"
[[ "$("$GIT" rev-parse "$TAG^{commit}")" == "$COMMIT" ]] || die "$TAG does not point at $COMMIT; NOT pushed"
TAG_OBJECT=$("$GIT" rev-parse "refs/tags/$TAG")
echo "verified $TAG locally: Good signature, $RELEASE_FP; tag object $TAG_OBJECT" >&2

# ---- 6. Push only the tag, then verify it as origin serves it ----------------------------------------------------
ask "PUSH only refs/tags/$TAG to $URL and create the GitHub ${PRERELEASE:+pre-}release?" || die "not pushed (the clone and its tag are discarded)"
"${PUSHX[@]}" push "$URL" "refs/tags/$TAG"
"${PUSHX[@]}" clone -q --no-checkout "$URL" "$TMP/check"
cd "$TMP/check"
"${PUSHX[@]}" fetch -q "$URL" "refs/tags/$TAG:refs/tags/$TAG"
[[ "$("$GIT" cat-file -t "refs/tags/$TAG")" == "tag" ]] || die "origin's $TAG is not an annotated tag"
[[ "$("$GIT" rev-parse "refs/tags/$TAG")" == "$TAG_OBJECT" ]] || die "origin's $TAG is not the tag object just signed"
[[ "$("$GIT" cat-file tag "refs/tags/$TAG" | /usr/bin/sed -n 's/^tag //p' | /usr/bin/head -1)" == "$TAG" ]] \
  || die "origin's tag object does not name itself $TAG"
[[ "$("$GIT" rev-parse "$TAG^{commit}")" == "$COMMIT" ]] || die "origin's $TAG does not peel to $COMMIT"
verify_sig "$TAG" || die "origin's $TAG does not verify with $RELEASE_FP"
echo "verified $TAG on origin: annotated, named $TAG, Good signature, peeled to $COMMIT" >&2

# ---- 7. The GitHub release -----------------------------------------------------------------------------------------
"$GH" release create "$TAG" -R "$REPO" $PRERELEASE --verify-tag --title "baseAgent $VERSION" --notes-file "$TMP/notes.md" >&2

echo "TAG_OBJECT=$TAG_OBJECT"
echo "PEELED=$COMMIT"
else
  printf 'STOP: run this as  /bin/bash -p %s  (privileged mode); nothing was run\n' "$0" >&2
fi
