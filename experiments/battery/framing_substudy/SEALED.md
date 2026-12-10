# Sealed results of the recommendation-4 sub-study

**RELEASED 2026-10-02, about 19:30 EDT.**
- **Why:** llama's Experiment 1 screens are recorded (`ab360a5`), Kevin asked, and Jim approved.
- **Where:** the files are tracked in `released/`, byte-identical to the sealed ones. `(cd released && shasum -a 256 -c
  ../SEALED.sha256)` reads OK on every line.
- **The report:** `Projects/LLMWorkflowReliabilityABM/18-framing-answer-cap-substudy.md`.
- **What follows below:** how the seal worked, kept as the record.


The results (raw replies, classification, analysis, the post-hoc audit and report #18) are sealed until llama's
Experiment 1 screens are recorded, or sooner at Kevin's request (reply to Kevin, 2 October 2026). Two things are
committed:

- `SEALED.sha256`: the SHA-256 of each sealed file, fixed when the results were written.
- `sealed-rec4.tar.gz.gpg`: the `sealed/` folder, including `addendum1/` since 2 October, as a gzipped tar, encrypted with gpg symmetric AES-256
  (sha256 `38e345d4812395a811a7c029237ea359d2032d4e3a8f2b605d7275130b397abd`). It is a backup that travels with the repository and cannot be read without the passphrase.

**The passphrase** is in `~/.config/baseagent/sealed-rec4.passphrase` (mode 600) on Jim's machine, and in his
password manager. It is never committed or printed.

**Release** (from this folder):

    gpg --batch --decrypt --pinentry-mode loopback --passphrase-file ~/.config/baseagent/sealed-rec4.passphrase \
        sealed-rec4.tar.gz.gpg | tar -xzf -
    (cd sealed && shasum -a 256 -c ../SEALED.sha256)

Every line must read OK. The check confirms that the released files are the ones sealed on 2 October.
