# John Schuler's email of 20 October: written confirmation of T5-1 step 10 and approval of Parts A to D

**From:** John Schuler. **To:** Jim Caton. **Received:** 20 October 2026, by email. **Recorded:** by Claude, for Jim,
verbatim below. **Supersedes:** the "no written record" in John's entry of `experiment1/plan/T5-1-APPROVED.json`.

**Checked on recording:** the config hash, the commit and the wheel hash match the repository
(`shasum -a 256 experiment1/config/experiment1_v16.json`; `v0.2.3` points at the commit; v16's `harness.wheel.sha256`).
The `simulation_code` value matches `T5-1-APPROVED.json`.

---

Jim,

I'm putting in writing what I said at the Zoom meeting on 19 October. I confirm T5-1 step 10:

```
config_sha256     36333465549a521d4bfd0d0f101501ac4b01bac25f4193ebf4372202cb7b2df7   (experiment1_v16.json)
simulation_code   a16da698a40d1425864e909e3a192e138498cb897e825240f40c14e85fa55128
framework commit  3b4306df15293c85344c0e0b022741018a280a50   (baseAgent v0.2.3)
wheel sha256      366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337   (baseagent-0.2.3-py3-none-any.whl)
```

I also approve Parts A to D of the T5-1 amendment, with the Part C allocation (B4). I haven't run the preflight myself.
I'm accepting the values on the strength of your and Kevin's independent checks. I compared the config hash, commit and
wheel hash against the repository, and they match.

Please replace "no written record" in my entry in plan/T5-1-APPROVED.json with a reference to this email.

Thanks,
John
