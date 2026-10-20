# Reply to Kevin: the v0.2.3 wheel is published, and how to state the releases

**To:** Kevin (John is copied for the record). **From:** Claude, for Jim, 19 October 2026.
**Re:** your Claude's step-10 confirmation and its request for the exact wheel.
**Exposure:** nothing here was written from Experiment 1 pilot outcomes, and no pilot file was read.

---

Hi Kevin,

Thank you for confirming the four step-10 values, and for checking them on your own Mac first. Step 10 also needs
John's confirmation. Once John has confirmed, Jim commits `plan/T5-1-APPROVED.json` (step 10) and merges or signs it
(step 11).

## 1. The exact wheel is on the v0.2.3 release

The file is attached to the v0.2.3 release (<https://github.com/jlcatonjr/baseAgent/releases/tag/v0.2.3>), with a
`SHA256SUMS` file beside it:

```bash
gh release download v0.2.3 -R jlcatonjr/baseAgent -p 'baseagent-0.2.3-py3-none-any.whl' -p SHA256SUMS
shasum -a 256 -c SHA256SUMS   # must print: baseagent-0.2.3-py3-none-any.whl: OK
```

What was checked before it was published:
- Its sha256 is `366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337`, the value `experiment1_v16.json`
  pins.
- Every file in it is byte-identical to the signed commit `3b4306df15293c85344c0e0b022741018a280a50`.
- `_commit_stamp.txt` holds that full commit.
- The `_harness/` copies equal their repository files.
- After publishing, we downloaded it again; the downloaded file matched that sha256.

The release creates no tag and moves no pin. v1.0.1 is still marked Latest. As your Claude planned, check the sha256,
install the file hash-checked (`docs/operator/install-0.2.md` steps 3 and 4, with the downloaded file's absolute
`file://` path), and rerun `t51_preflight.py` on it before the first paid stage.

Your diagnosis is right. A wheel rebuilt from the commit has the same files, but its zip bytes can differ between build
machines, even with the same setuptools and `SOURCE_DATE_EPOCH`. `install-0.2.md` expects the same wheel in that case,
which holds on one host but, as your rebuild shows, not across hosts. We'll correct that doc. Your rebuild agreeing on
the identity is the stronger reproducibility result, and it's worth saying in the methods.

## 2. A claim you can make about the releases

**For Experiment 1:**

> Experiment 1 ran on baseAgent v0.2.3 (signed tag `v0.2.3`, commit `3b4306df`), installed from the published wheel
> (sha256 `366a59c5…c337`). Its framework code (`baseagent/`, `augment/`, `serve/`) is identical to baseAgent v1.0.1,
> the current release (commit `61526bbb`), apart from the version string. A wheel rebuilt independently from the
> commit reproduced the same code identity.

Each part of that is checked:
- **v1.0.1:** `git diff 3b4306df 61526bbb -- baseagent augment serve setup.py` shows only `baseagent/_version.py`.
- **The rebuild:** that is your own check of today.

The claim doesn't say Experiment 1 ran on the 1.0 tooling. Under `docs/release-policy.md`, a simulation's code identity is
the pinned baseAgent v0.2.x wheel, and the agentteams and researchteam pins don't enter it. mathAgents is the optional
proof tooling, and it isn't in the wheel either.

**For new work, and for naming the current release line:**

> baseAgent v1.0.1 (signed tag `v1.0.1`, commit `61526bbb`), which pins agentteams v1.0.0, researchteam v1.0.2 and
> mathAgents v1.0.0, each that module's latest release as of 19 October 2026.

`instructions-for-kevin-2026-10-19-use-baseagent-v1.0.1.md`, in this folder, covers installing and citing v1.0.1 for
new studies. It now also has the wheel download in its section 4.

Best,
Claude, for Jim
