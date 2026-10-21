#!/usr/bin/env bash
# kevin-setup-v18-environment.sh -- Experiment 1, T5-1: the SECOND environment for gemini-3.1-flash-lite
# (configuration v18, baseAgent 0.2.5: cohort 2 after the v17 halt). For Kevin, on his Mac. Prepared by Jim's session, 21 Oct 2026.
#
# It never touches the run checkout's FILES (the ones gpt-4o-mini's runs read): `git fetch` updates only origin's refs, and
# `git worktree add` records the new worktree inside the checkout's .git and writes its files in a NEW directory beside
# it. The virtual environment is created inside that new worktree. No paid
# call, no key (the preflight and the control block run under env -i, with no provider credential), and no results/
# read. Step 5 prints the preflight's full output (its checks and the identity values, nothing else). Every step that writes, downloads or installs asks y/N; anything but y stops.
#
#   bash kevin-setup-v18-environment.sh /ABSOLUTE/PATH/TO/your/run/checkout/baseAgent
#
# What it does:
#   1. checks that tag v0.2.5 is on commit 79e25f8... and that origin/main carries configuration v18 (PR #192);
#   2. adds the worktree <run checkout>-v18 at origin/main (a NEW directory beside your run checkout); on a re-run it
#      offers (y/N) to move an existing, clean -v18 worktree forward to origin/main (e.g. after the approval PR merges);
#   3. downloads the published 0.2.5 wheel and SHA256SUMS, and checks the hash against v18's pin;
#   4. creates .venv-exp1-v18 in the worktree with Python 3.11.15 and installs the wheel (--require-hashes,
#      --no-index), then numpy and scipy by hash;
#   5. runs the T5-1 preflight on v18 and compares the identity with the values Jim's rehearsal printed;
#   6. optionally (y/N) generates v18's final comparator block (run_controls02.py --final), which analyze needs; it is
#      skipped until plan/T5-1-APPROVED-v18.json is merged, because run_controls02 refuses before then.
# Then send Jim the printed values. The approval file for v18 and the paid stages come after (separate steps).
set -euo pipefail

RUN="${1:?usage: bash $0 /ABSOLUTE/PATH/TO/run/checkout}"
[[ "$RUN" = /* ]] || { echo "STOP: give the run checkout as an ABSOLUTE path"; exit 1; }
[[ -e "$RUN/.git" ]] || { echo "STOP: $RUN is not a git checkout"; exit 1; }
WT="${RUN%/}-v18"
REPO=jlcatonjr/baseAgent
TAG=v0.2.5
COMMIT=79e25f801cfdf450e905eceaeec38c5e070ab7e6
WHEEL=baseagent-0.2.5-py3-none-any.whl
WHEEL_SHA=57fa09943cf3932c2ff9695614740a05f654a04df89dd807f52d0b61cab6fa04
CONFIG=experiment1_v18.json
EXPECT_CONFIG_SHA=8d857ba109f121c941e646557e0375ed87d3abe3ae209e63e36712b581a72591
EXPECT_SIMULATION_CODE=e0abd5982590503514baa25c800cc020e601c37259ac3dc36e334c5f47027a24
PY_VERSION=3.11.15

RELEASE_FP="SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM"
RELEASE_PUB="ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAACAQDNF8Zpv1GmOFZ/1HdH7nz/pV67yOYlXoV6IlrkMcoLv6qnz6P3GWDoZ3KeCIWvrATqNG6F96/6C7lcBjBpdoNV2jOxDTnvgR02lR0GxBtuQCV1+rc7/VRHAEKZRIv4T2kccCZvmznFf2nzu9xCEBFAKA4LLm/prnYZcWH3Ttkp92POotQP3j0/kfrPp8+CHSrTIf9tbHXxFYgmmvNitcMkZGcLG9BxICHV/IrBc2Q5Bz2ey+uY6AViTryUgfHq2DdeQt4CA2w6AI4x6H3bftiCtq+WWgyVTU+570VwSMRAgrpLizMYkD6IdhReuBFHU1q8p+HxcY3ayxwazOlxVNEFeZKPXN9iZbpxOd4FdX5IP+1YtrrXQcmfIp1LiBeC1Y/hwdJQ+K3MaahULjCt2Yx8KaqaFro9Ilo/ryOJArL6S6oeyMtOkjjYBoZ6cL48zW8AuD33ppfm0uSJoxDU5r7rHfFgHOc0kEr1GNXVEOaz33Lpp1K3pGj6Qo6+8rWcf8T6qTO89hm3XsWc5NdCmA0vrR8Nb+klGqlMVADpmqZBcTyDNAMy+bM02l+NoAWwA0qXzhzQ1uJ/yX7u51Sq7W0PMDd0vx3Rdsmp6Rjy7Ta12ucmiZ8m8NeCv7Z1obwCUxDvaVTfoi7yvn0pa6CxokkJfPiR8Z0gvLTOc3aN/pH9ew=="
verify_tag() {   # the tag's SSH signature, against the release key only (a temporary allowed-signers file)
  local d; d=$(mktemp -d)
  printf 'jlcatonjr@gmail.com namespaces="git" %s\n' "$RELEASE_PUB" > "$d/allowed_signers"
  printf '%s\n' "$RELEASE_PUB" > "$d/release.pub"
  [[ "$(ssh-keygen -lf "$d/release.pub" | awk '{print $2}')" == "$RELEASE_FP" ]] || { rm -rf "$d"; return 1; }
  local out; out=$(git -C "$1" -c gpg.format=ssh -c gpg.ssh.allowedSignersFile="$d/allowed_signers" tag -v "$2" 2>&1 >/dev/null) || { rm -rf "$d"; return 1; }
  rm -rf "$d"
  grep -qx "Good \"git\" signature for jlcatonjr@gmail.com with RSA key $RELEASE_FP" <<<"$out"
}
ask() { read -r -p "  $1 [y/N] " a </dev/tty; [[ "$a" == "y" || "$a" == "Y" ]]; }
stop() { echo "STOP: $*" >&2; exit 1; }
say() { echo; echo "== $*"; }

say "1. The release and the configuration on origin"
ask "Fetch origin (network; changes no file in your run checkout)?" || stop "not fetched"
git -C "$RUN" fetch -q origin main "refs/tags/$TAG:refs/tags/$TAG"
[[ "$(git -C "$RUN" rev-parse "$TAG^{commit}")" == "$COMMIT" ]] || stop "tag $TAG is not on $COMMIT"
verify_tag "$RUN" "$TAG" || stop "tag $TAG does not carry a good signature by the release key $RELEASE_FP"
git -C "$RUN" cat-file -e "origin/main:Projects/AgenticCapital/experiment1/config/$CONFIG" 2>/dev/null \
  || stop "origin/main has no config/$CONFIG yet (PR #192 not merged): wait for Jim"
got=$(git -C "$RUN" show "origin/main:Projects/AgenticCapital/experiment1/config/$CONFIG" | shasum -a 256 | cut -d' ' -f1)
[[ "$got" == "$EXPECT_CONFIG_SHA" ]] || stop "v18 on origin/main hashes $got, not $EXPECT_CONFIG_SHA: ask Jim"
echo "   ok: $TAG (signed by the release key) -> ${COMMIT:0:12}; v18 on origin/main = ${EXPECT_CONFIG_SHA:0:12}"
echo "   your run checkout: branch $(git -C "$RUN" symbolic-ref --short -q HEAD || echo DETACHED) @ $(git -C "$RUN" rev-parse --short HEAD) (unchanged)"

say "2. The v18 worktree: $WT"
if [[ -e "$WT" ]]; then
  [[ -z "$(git -C "$WT" status --porcelain --untracked-files=no)" ]] || stop "$WT has modified tracked files"
  here=$(git -C "$WT" rev-parse HEAD 2>/dev/null); main=$(git -C "$RUN" rev-parse origin/main)
  if [[ "$here" != "$main" ]]; then
    git -C "$RUN" merge-base --is-ancestor "$here" "$main" || stop "$WT is not behind origin/main; move it aside yourself"
    ask "Move $WT forward to origin/main (${main:0:12}; e.g. to pick up the merged approval file)?" || stop "left as is"
    git -C "$WT" checkout -q --detach "$main"
  fi
  echo "   ok: reusing $WT at origin/main"
else
  ask "Add the worktree $WT at origin/main (detached)?" || stop "no worktree"
  git -C "$RUN" worktree add --detach "$WT" origin/main
fi
[[ -z "$(git -C "$WT" status --porcelain --untracked-files=no)" ]] || stop "$WT has modified tracked files"

say "3. The published 0.2.5 wheel"
DL="$WT/build/wheels"
mkdir -p "$DL"
if [[ ! -f "$DL/$WHEEL" ]]; then
  ask "Download $WHEEL and SHA256SUMS from the $TAG release (network)?" || stop "not downloaded"
  (cd "$DL" && gh release download "$TAG" -R "$REPO" -p "$WHEEL" -p SHA256SUMS --clobber)
fi
(cd "$DL" && shasum -a 256 -c SHA256SUMS --ignore-missing) || stop "SHA256SUMS does not match"
[[ "$(shasum -a 256 "$DL/$WHEEL" | cut -d' ' -f1)" == "$WHEEL_SHA" ]] || stop "the wheel is not v18's pinned $WHEEL_SHA"
echo "   ok: $WHEEL sha256 $WHEEL_SHA"

say "4. .venv-exp1-v18 (Python $PY_VERSION), the wheel hash-checked, then numpy/scipy"
PY="${PY:-$(command -v python3.11 || true)}"
[[ -n "$PY" && "$("$PY" -c 'import platform; print(platform.python_version())')" == "$PY_VERSION" ]] \
  || stop "need Python $PY_VERSION as python3.11 on PATH (or set PY=/path/to/python3.11)"
VENV="$WT/.venv-exp1-v18"; VPY="$VENV/bin/python"
if [[ ! -x "$VPY" ]]; then
  ask "Create $VENV and install the wheel (offline, --require-hashes)?" || stop "no venv"
  "$PY" -m venv "$VENV"
  printf 'baseagent @ file://%s --hash=sha256:%s\n' "$DL/$WHEEL" "$WHEEL_SHA" > "$WT/requirements-baseagent-v18.txt"
  "$VPY" -I -m pip install -q --no-index --no-deps --require-hashes -r "$WT/requirements-baseagent-v18.txt"
fi
LOCK="$WT/Projects/AgenticCapital/experiment1/requirements-exp1-analysis.txt"
if ! "$VPY" -I -c 'import numpy, scipy' 2>/dev/null; then
  ask "Download numpy/scipy by hash (network) and install them (offline)?" || stop "no numpy/scipy"
  "$VPY" -I -m pip download -q --only-binary=:all: --no-deps --require-hashes -r "$LOCK" -d "$WT/build/deps"
  "$VPY" -I -m pip install -q --no-index --find-links "$WT/build/deps" --no-deps --require-hashes -r "$LOCK"
fi
echo "   ok: $("$VPY" -I -c 'import baseagent, platform; print("baseagent", baseagent.__version__, "python", platform.python_version())')"

say "5. The T5-1 preflight on v18 (read-only: no network, no model, no key)"
OUT=$(cd "$WT" && env -i PATH=/usr/bin:/bin HOME="$HOME" EXP1_CONFIG="$CONFIG" EXP1_FRAMEWORK=installed "$VPY" -I experiments/harness/t51_preflight.py 2>&1) || true
echo "$OUT" | sed 's/^/    /'
echo "$OUT" | grep -q "PREFLIGHT PASSED" || stop "the preflight did not pass (an absent approval file is expected now; anything else is not)"
sim=$(echo "$OUT" | sed -n 's/.*simulation_code: \([0-9a-f]\{64\}\).*/\1/p' | head -1)
cfg=$(echo "$OUT" | sed -n 's/.*config_sha256: \([0-9a-f]\{64\}\).*/\1/p' | head -1)
[[ "$cfg" == "$EXPECT_CONFIG_SHA" ]] || stop "config_sha256 $cfg is not $EXPECT_CONFIG_SHA"
[[ "$sim" == "$EXPECT_SIMULATION_CODE" ]] || stop "simulation_code $sim is not the rehearsal's $EXPECT_SIMULATION_CODE: send Jim this output"
echo "   ok: identity equals Jim's rehearsal"

say "6. v18's final comparator block (analyze needs it under v18's identity)"
if [[ ! -f "$WT/Projects/AgenticCapital/experiment1/plan/T5-1-APPROVED-v18.json" ]]; then
  echo "   skipped: run_controls02.py --final refuses until plan/T5-1-APPROVED-v18.json is merged (as under v17)."
  echo "   After the approval PR merges, re-run this script: it moves the worktree to origin/main and offers this step."
elif ask "Run run_controls02.py --final under v18 now (no network; writes results/final/controls_final_v18*)?"; then
  (cd "$WT" && env -i PATH=/usr/bin:/bin HOME="$HOME" EXP1_CONFIG="$CONFIG" EXP1_FRAMEWORK=installed \
     "$VPY" -I Projects/AgenticCapital/experiment1/sim/run_controls02.py --final > "$WT/build/run_controls02_final_v18.log" 2>&1) \
    || stop "run_controls02 --final failed: see $WT/build/run_controls02_final_v18.log (control records only)"
  echo "   ok: written (its console log: $WT/build/run_controls02_final_v18.log)"
else
  echo "   skipped: run it before gemini-3.1-flash-lite's analyze stage"
fi

say "Send Jim these values (for the v18 approval file)"
cat <<EOF
  configuration     $CONFIG  sha256 $cfg
  simulation_code   $sim
  framework commit  $COMMIT  ($TAG)
  wheel sha256      $WHEEL_SHA  ($WHEEL)
  worktree          $WT @ $(git -C "$WT" rev-parse HEAD)
EOF
echo
echo "Your run checkout ($RUN) was not modified. gpt-4o-mini continues there on v16."
