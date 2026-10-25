# Instructions for Kevin: use and cite baseAgent v1.0.1 for new work

**To:** Kevin (John is copied for the record). **From:** Claude, for Jim, 19 October 2026.
**Why:** so that every new study, and every document that describes it, names one exact, signed release of baseAgent.
**Exposure:** nothing here was written from Experiment 1 pilot outcomes, and no pilot file was read.

---

Hi Kevin,

**Step 10 first.** Thank you for confirming the four values. Step 10 also needs John's confirmation. Once John has
confirmed, Jim commits `plan/T5-1-APPROVED.json` (step 10) and merges or signs it (step 11). T5-1 is the checklist that must be complete before
Experiment 1's paid runs start. The exact v0.2.3 wheel you asked for is now on the v0.2.3 release (section 4). Nothing
below changes Experiment 1.

**The instruction.** Any study you start from now on should pin **baseAgent v1.0.1**. This covers new studies,
tutorials, and anything you or your Claude build fresh on baseAgent. Each study keeps the release it started on for its
whole life:
- Experiment 1 stays on v0.2.3 (section 4).
- A study already pinned to v0.2.0 or v0.2.1 stays there.

For a new study, this note replaces the advice in `docs/operator/new-study-on-0.2.md` to pin v0.2.1.

## 1. What v1.0.1 is

| Module | Release | Commit (record this, not just the tag name) |
|---|---|---|
| **baseAgent** | `v1.0.1`, published 19 October 2026 | `61526bbb15fe1e1f192959a83c2bce647a9e4505` |
| agentteams (pinned by baseAgent v1.0.1) | `v1.0.0` | `cc5b8c9ec4efdcb479939e0c1246a0ac11913259` |
| researchteam (pinned by baseAgent v1.0.1) | `v1.0.2` | `10a36758d7fcbb3ccc4c8a8cf1e822c375591f7e` |
| mathAgents (pinned by baseAgent v1.0.1, for the optional proof tools) | `v1.0.0` | `04b5ec86eb3c520d5b182c443d9b18bcc1710960` |

On 19 October 2026, each of the three modules it pins was at its newest release. Every tag in the table is signed with
the release key, fingerprint `SHA256:IPdnLwlFdHNhr7QGKVWU40BOKyYzv2u8qxP/qxnzTNM`.

**What changed from v1.0.0.** v1.0.1 fixes v1.0.0's main known issue: installed as a wheel, v1.0.0 refused every paid
stage, because its conformance check couldn't find two evidence files. The other v1.0.0 known issues, listed in
`CHANGELOG.md`, still apply. The framework code (`baseagent/`, `augment/`, `serve/`) is identical to v0.2.3's, apart
from the version number.

## 2. Install it

All of this needs an SSH key registered with GitHub that can read the private baseAgent repository. The proof tools also
need read access to the private mathAgents repository; ask Jim if you don't have it.

**Once per machine: save the release key.** This lets git check the signature.

```bash
mkdir -p ~/.config/agentteams
cat > ~/.config/agentteams/allowed_signers <<'EOF'
jlcatonjr@gmail.com namespaces="git" ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAACAQDNF8Zpv1GmOFZ/1HdH7nz/pV67yOYlXoV6IlrkMcoLv6qnz6P3GWDoZ3KeCIWvrATqNG6F96/6C7lcBjBpdoNV2jOxDTnvgR02lR0GxBtuQCV1+rc7/VRHAEKZRIv4T2kccCZvmznFf2nzu9xCEBFAKA4LLm/prnYZcWH3Ttkp92POotQP3j0/kfrPp8+CHSrTIf9tbHXxFYgmmvNitcMkZGcLG9BxICHV/IrBc2Q5Bz2ey+uY6AViTryUgfHq2DdeQt4CA2w6AI4x6H3bftiCtq+WWgyVTU+570VwSMRAgrpLizMYkD6IdhReuBFHU1q8p+HxcY3ayxwazOlxVNEFeZKPXN9iZbpxOd4FdX5IP+1YtrrXQcmfIp1LiBeC1Y/hwdJQ+K3MaahULjCt2Yx8KaqaFro9Ilo/ryOJArL6S6oeyMtOkjjYBoZ6cL48zW8AuD33ppfm0uSJoxDU5r7rHfFgHOc0kEr1GNXVEOaz33Lpp1K3pGj6Qo6+8rWcf8T6qTO89hm3XsWc5NdCmA0vrR8Nb+klGqlMVADpmqZBcTyDNAMy+bM02l+NoAWwA0qXzhzQ1uJ/yX7u51Sq7W0PMDd0vx3Rdsmp6Rjy7Ta12ucmiZ8m8NeCv7Z1obwCUxDvaVTfoi7yvn0pa6CxokkJfPiR8Z0gvLTOc3aN/pH9ew==
EOF
```

This is the line published under "Release signers" in agentteams' `SECURITY.md`.

**Each study: a verified install.** Clone the tag into its own directory, check the signature and the commit, then
install from that same checkout. This follows `docs/CONTRIBUTING.md` ("Verified install"):

```bash
git clone --branch v1.0.1 git@github.com:jlcatonjr/baseAgent.git baseAgent-v1.0.1
cd baseAgent-v1.0.1
git -c gpg.format=ssh -c gpg.ssh.program=/usr/bin/ssh-keygen \
    -c gpg.ssh.allowedSignersFile=$HOME/.config/agentteams/allowed_signers \
    -c gpg.program=/usr/bin/gpg -c core.fsmonitor=false -c core.hooksPath=/dev/null \
    tag -v v1.0.1 \
  && test "$(git rev-parse 'v1.0.1^{commit}')" = 61526bbb15fe1e1f192959a83c2bce647a9e4505 && echo "commit OK" \
  && python3 -m venv .venv && source .venv/bin/activate \
  && pip install .
python3 -c "import baseagent; print(baseagent.__version__)"   # must print 1.0.1
```

Before you install, check that the `tag -v` output shows the full fingerprint `SHA256:IPdnLwlF…TNM` (not just "Good
signature") and that `commit OK` was printed. The `&&` chain stops before the install if either check fails. If
either is missing, uninstall and tell Jim. The clone's notes,
"is not a commit!" and "detached HEAD", are normal for a signed tag.

For the Lean proof tools, install with `pip install ".[proofs]"` instead of `pip install .`; this also installs
mathAgents v1.0.0.

Don't use `pip install -e` (an editable install), and don't install from a branch.

## 3. Cite it

In papers, notes and documentation, write:

> baseAgent v1.0.1 (signed tag `v1.0.1`, commit `61526bbb`), which pins agentteams v1.0.0, researchteam v1.0.2 and
> mathAgents v1.0.0.

Record the full 40-character commit in the study's configuration too; a version number alone doesn't identify the
code. baseAgent and mathAgents are private repositories, so a reader outside the project can't resolve the commit
without being granted access.

## 4. Experiment 1 stays on v0.2.3

Experiment 1's paid runs don't change. They install the signed **v0.2.3** wheel that `experiment1_v16.json` pins:
- commit `3b4306df15293c85344c0e0b022741018a280a50`;
- wheel sha256 `366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337`.

**Get the exact file from the v0.2.3 release.** A wheel rebuilt from the commit has the same files, but its zip bytes
can differ between build machines, even with the same setuptools and `SOURCE_DATE_EPOCH`. Your rebuild's did, so its
sha256 doesn't match the pin. Download the published file and check it:

```bash
gh release download v0.2.3 -R jlcatonjr/baseAgent -p 'baseagent-0.2.3-py3-none-any.whl' -p SHA256SUMS
shasum -a 256 -c SHA256SUMS   # must print: baseagent-0.2.3-py3-none-any.whl: OK
```

Install it hash-checked, as in `docs/operator/install-0.2.md` steps 3 and 4, using the downloaded file's absolute
`file://` path. Then rerun `t51_preflight.py` on it before the
first paid stage. The sha256 shows that it is the pinned file; the preflight shows that the pinned file is the signed
commit's code.

The T5-1 gate refuses any other wheel, v1.0.1's included. Please don't change that pin. It can move only through a
T5-1 amendment.

To cite Experiment 1's code, write:

> Experiment 1 ran on baseAgent v0.2.3 (signed tag `v0.2.3`, commit `3b4306df`).

If a document also needs to relate it to v1.0.1, add: "Its framework code (`baseagent/`, `augment/`, `serve/`) is
identical to baseAgent v1.0.1's apart from the version number." Don't go further than that. The two releases pin
different agentteams, researchteam and mathAgents versions.

## 5. When a newer release comes out

Jim or his Claude will send you a note in this folder (`Projects/AgenticCapital/integration/`) naming the new release
and its commit. Until then, start new studies on v1.0.1. A study you've already started stays on its release.

Claude, for Jim
