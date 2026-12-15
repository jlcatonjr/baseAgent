<!-- AGENTTEAMS:BEGIN content v=1 -->
# SETUP-REQUIRED.md

The following **11 placeholder(s)** could not be automatically resolved
for project **baseAgent** and require manual attention.

---

## 1. `{TOOL_API_SURFACE}`

**Found in:** `../skills/tool-nodejs/SKILL.md`
**Context:** The skill document for 'Node.js' is missing a project-relevant API surface summary. Add it to the tools[] entry in the project brief or extend the built-in tool metadata catalog.

**Action required:** Search for `{MANUAL:TOOL_API_SURFACE}` across all generated
agent files and replace with the correct value.

---

## 2. `{TOOL_API_SURFACE}`

**Found in:** `../skills/tool-c-toolchain-clang-llvm/SKILL.md`
**Context:** The skill document for 'C toolchain (clang/LLVM)' is missing a project-relevant API surface summary. Add it to the tools[] entry in the project brief or extend the built-in tool metadata catalog.

**Action required:** Search for `{MANUAL:TOOL_API_SURFACE}` across all generated
agent files and replace with the correct value.

---

## 3. `{TOOL_DOCS_URL}`

**Found in:** `references/ref-bibtex-reference.md`
**Context:** The reference file for 'BibTeX' is missing a official documentation URL. Add it to the tools[] entry in the project brief or extend the built-in tool metadata catalog.

**Action required:** Search for `{MANUAL:TOOL_DOCS_URL}` across all generated
agent files and replace with the correct value.

---

## 4. `{TOOL_API_SURFACE}`

**Found in:** `references/ref-bibtex-reference.md`
**Context:** The reference file for 'BibTeX' is missing a project-relevant API surface summary. Add it to the tools[] entry in the project brief or extend the built-in tool metadata catalog.

**Action required:** Search for `{MANUAL:TOOL_API_SURFACE}` across all generated
agent files and replace with the correct value.

---

## 5. `{TOOL_COMMON_PATTERNS}`

**Found in:** `references/ref-bibtex-reference.md`
**Context:** The reference file for 'BibTeX' is missing a tool-specific usage patterns and pitfalls. Add it to the tools[] entry in the project brief or extend the built-in tool metadata catalog.

**Action required:** Search for `{MANUAL:TOOL_COMMON_PATTERNS}` across all generated
agent files and replace with the correct value.

---

## 6. `{TOOL_DOCS_URL}`

**Found in:** `references/ref-wit-bindgen-rt-reference.md`
**Context:** The reference file for 'wit-bindgen-rt' is missing a official documentation URL. Add it to the tools[] entry in the project brief or extend the built-in tool metadata catalog.

**Action required:** Search for `{MANUAL:TOOL_DOCS_URL}` across all generated
agent files and replace with the correct value.

---

## 7. `{TOOL_API_SURFACE}`

**Found in:** `references/ref-wit-bindgen-rt-reference.md`
**Context:** The reference file for 'wit-bindgen-rt' is missing a project-relevant API surface summary. Add it to the tools[] entry in the project brief or extend the built-in tool metadata catalog.

**Action required:** Search for `{MANUAL:TOOL_API_SURFACE}` across all generated
agent files and replace with the correct value.

---

## 8. `{TOOL_COMMON_PATTERNS}`

**Found in:** `references/ref-wit-bindgen-rt-reference.md`
**Context:** The reference file for 'wit-bindgen-rt' is missing a tool-specific usage patterns and pitfalls. Add it to the tools[] entry in the project brief or extend the built-in tool metadata catalog.

**Action required:** Search for `{MANUAL:TOOL_COMMON_PATTERNS}` across all generated
agent files and replace with the correct value.

---

## 9. `{TOOL_DOCS_URL}`

**Found in:** `references/ref-baseagent-reference.md`
**Context:** The reference file for 'baseagent' is missing a official documentation URL. Add it to the tools[] entry in the project brief or extend the built-in tool metadata catalog.

**Action required:** Search for `{MANUAL:TOOL_DOCS_URL}` across all generated
agent files and replace with the correct value.

---

## 10. `{TOOL_API_SURFACE}`

**Found in:** `references/ref-baseagent-reference.md`
**Context:** The reference file for 'baseagent' is missing a project-relevant API surface summary. Add it to the tools[] entry in the project brief or extend the built-in tool metadata catalog.

**Action required:** Search for `{MANUAL:TOOL_API_SURFACE}` across all generated
agent files and replace with the correct value.

---

## 11. `{TOOL_COMMON_PATTERNS}`

**Found in:** `references/ref-baseagent-reference.md`
**Context:** The reference file for 'baseagent' is missing a tool-specific usage patterns and pitfalls. Add it to the tools[] entry in the project brief or extend the built-in tool metadata catalog.

**Action required:** Search for `{MANUAL:TOOL_COMMON_PATTERNS}` across all generated
agent files and replace with the correct value.

---


Once all items above are resolved, invoke `@conflict-auditor` to verify consistency.

## Recommended `.gitignore` entries

Your generated team writes two machine-local caches that should **not** be committed. Add these
to this repository's `.gitignore`:

```gitignore
# agentteams retrieval validation-cache sidecars — machine-local, rebuilt on demand
**/references/memory-index.vcache
**/references/code-index/
```

Already committed one by mistake? `.gitignore` does not untrack an existing file — use
`git rm --cached <path>` first, then confirm with `git ls-files | grep vcache`.
<!-- AGENTTEAMS:END content -->
