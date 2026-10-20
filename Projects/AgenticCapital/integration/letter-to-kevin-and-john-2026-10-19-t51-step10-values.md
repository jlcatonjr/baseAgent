**Subject: Experiment 1, T5-1: four values to confirm**

Kevin, John,

The T5-1 checklist has run on my machine. Everything passed:
- the v0.2.3 wheel was installed hash-checked, and the preflight passed;
- the replay oracle matched all 44,000 control runs and all 132 saved streams, with 0 mismatches;
- the development control block matches v15 exactly (largest cell-mean difference 0);
- the analysis is re-frozen on v16, with John's plan and R code bound beside it (PR #170).

Please reply confirming each value:

```
config_sha256     36333465549a521d4bfd0d0f101501ac4b01bac25f4193ebf4372202cb7b2df7   (experiment1_v16.json)
simulation_code   a16da698a40d1425864e909e3a192e138498cb897e825240f40c14e85fa55128
framework commit  3b4306df15293c85344c0e0b022741018a280a50   (baseAgent v0.2.3, harness_head of the installed wheel)
wheel sha256      366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337   (baseagent-0.2.3-py3-none-any.whl)
```

The preflight printed these on Python 3.11.15, from the installed wheel, with the repository at commit `10f0e4b176219056bec63018eaaf1bf6293313bf`. Once both of you confirm, I write and commit `plan/T5-1-APPROVED.json` naming the three of us. After that comes a final security review, and then the paid runs.

Jim
