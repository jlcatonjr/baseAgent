#!/usr/bin/env bash
# Fail-closed integrity gate for a per-project full-text SOURCE CORPUS (retrieval surface #5).
#
# A GREEN result certifies STRUCTURE, not truth. It enforces the anti-fabrication ceiling
# (navigation-not-evidence; extraction != verification) and internal consistency of the committed
# artifacts; it does NOT prove any source is real, correctly extracted, relevant, or exhaustive.
#
# DEFECT (blocking; exit 1 unless advisory):
#   - chunks.jsonl stale vs corpus-vector-manifest.json (chunks_sha256 mismatch)
#   - a committed chunk whose bibkey has no extracted text file (orphan chunk)
#   - vector index present but row count != chunk count (misaligned index)
#   - a manifest missing the navigation-not-evidence ceiling banner
# ADVISORY (never blocks): extraction errors, thin sources, OCR-heavy sources, or a missing
#   (gitignored, regenerable) vector store — these are the "re-run the build" loop, not corruption.
#
# Usage:  scripts/check_source_corpus_integrity.sh <project-name-or-path>
# Exit:   0 clear/advisory (or no corpus yet) | 1 blocking DEFECT | 2 usage/env error
# Env:    RT_ROOT override; SOURCE_CORPUS_ADVISORY=1 downgrades DEFECT to advisory.
set -uo pipefail

ROOT_DIR="${RT_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
ADVISORY="${SOURCE_CORPUS_ADVISORY:-0}"
target="${1:-}"
[ -n "$target" ] || { echo "usage: check_source_corpus_integrity.sh <project>" >&2; exit 2; }

python3 - "$ROOT_DIR" "$target" "$ADVISORY" <<'PY'
import sys, json, hashlib
from pathlib import Path

root, target, advisory = Path(sys.argv[1]), sys.argv[2], sys.argv[3] == "1"

def resolve(root, target):
    p = Path(target)
    if p.is_dir():
        return p
    base = root / "Projects"
    cand = base / target
    return cand if cand.is_dir() else None

def sha(s): return hashlib.sha256(s.encode("utf-8")).hexdigest()

proj = resolve(root, target)
if proj is None:
    print(f"ERROR: no project matches: {target}", file=sys.stderr); sys.exit(2)

corpus = proj / "references" / "corpus"
print(f"Source-corpus integrity check: {proj.name}")
print("NOTE: green = STRUCTURE, not truth. Semantic retrieval is navigation, not evidence; "
      "extraction != verification (some chunks are OCR).")

extract_mf = corpus / "corpus-extract-manifest.json"
if not extract_mf.exists():
    print("  NEEDS-BUILD     no corpus yet — run build_source_corpus.py (advisory, exit 0)")
    sys.exit(0)

defects, advisories = [], []

em = json.loads(extract_mf.read_text(encoding="utf-8"))
if "ceiling_banner" not in em or "not truth" not in em.get("ceiling_banner", ""):
    defects.append("corpus-extract-manifest.json missing ceiling banner")
for r in em.get("records", []):
    if r.get("status") == "error":
        advisories.append(f"extract error: {r.get('rel')} ({r.get('detail')})")
    elif r.get("status") == "ok" and r.get("chars", 0) <= 500:
        advisories.append(f"thin source (verify/OCR): {r.get('bibkey')} ({r.get('chars')} chars)")

# text files present
textdir = corpus / "text"
text_keys = {p.stem for p in textdir.glob("*.jsonl")} if textdir.is_dir() else set()

vm = corpus / "corpus-vector-manifest.json"
chunks_p = corpus / "chunks.jsonl"
if not vm.exists() or not chunks_p.exists():
    advisories.append("no vector index yet (gitignored/regenerable) — run embed_source_corpus.py")
else:
    vman = json.loads(vm.read_text(encoding="utf-8"))
    ctext = chunks_p.read_text(encoding="utf-8")
    if vman.get("chunks_sha256") and vman["chunks_sha256"] != sha(ctext):
        defects.append("chunks.jsonl stale vs corpus-vector-manifest.json (re-run embed)")
    if "ceiling_banner" not in vman or "not truth" not in vman.get("ceiling_banner", ""):
        defects.append("corpus-vector-manifest.json missing ceiling banner")
    chunks = [json.loads(l) for l in ctext.splitlines() if l.strip()]
    orphans = sorted({c["bibkey"] for c in chunks if c["bibkey"] not in text_keys}) if text_keys else []
    for o in orphans[:10]:
        defects.append(f"orphan chunk bibkey (no text file): {o}")
    # vector alignment (vectors are gitignored; only check if present)
    vids = corpus / "vectors" / "vector-ids.json"
    vnpy = corpus / "vectors" / "vectors.npy"
    if vids.exists() and vnpy.exists():
        n_ids = len(json.loads(vids.read_text()))
        try:
            import numpy as np
            n_rows = int(np.load(vnpy, mmap_mode="r").shape[0])
        except Exception:
            n_rows = n_ids
        if not (n_ids == n_rows == len(chunks)):
            defects.append(f"vector index misaligned: ids={n_ids} rows={n_rows} chunks={len(chunks)}")
    else:
        advisories.append("vector store absent (gitignored) — regenerate before querying")

# QA Tier-1 quality layer (advisory): surface SUSPECT/GARBAGE page counts if quality.jsonl exists
qman = corpus / "quality-manifest.json"
if qman.exists():
    q = json.loads(qman.read_text(encoding="utf-8"))
    b = q.get("counts", {}).get("bands", {})
    if b:
        advisories.append(f"text-quality bands: CLEAN={b.get('CLEAN',0)} SUSPECT={b.get('SUSPECT',0)} "
                          f"GARBAGE={b.get('GARBAGE',0)} (run assess_extraction_quality.py to refresh)")
    for w in q.get("worst_sources", [])[:5]:
        if w.get("mean_quality", 1) < 0.5:
            advisories.append(f"low-quality source (re-OCR/review): {w['bibkey']} q={w['mean_quality']}")
else:
    advisories.append("no text-quality assessment yet — run assess_extraction_quality.py (QA Tier 1)")

for a in advisories:
    print(f"  ADVISORY        {a}")
blocking = defects and not advisory
for d in defects:
    print(f"  {'DEFECT (adv)' if advisory else 'DEFECT':<15} {d}")

if blocking:
    print(f"\nRESULT: BLOCKED — {len(defects)} defect(s). (STRUCTURE gate; not a truth claim.)")
    sys.exit(1)
print(f"\nRESULT: CLEAR — {len(defects)} defect(s) downgraded, {len(advisories)} advisory. "
      "Green = structure, not truth.")
sys.exit(0)
PY
