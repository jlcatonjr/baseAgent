# Handoff → researchteam: the autosync scaffold's fixed PR-body delimiter

**From:** baseAgent (operator Jim; prepared by a Claude Code session in the `@orchestrator` role) · **Date:** 2026-11-16
**To:** the researchteam maintainers, who own `researchteam/scaffold/agentteams-sync-derived.yml`.
**Channel:** mediated, through the operator. baseAgent writes nothing to researchteam (cross-repository rule, 2026-10-07).
**Found by:** baseAgent `@security`, reviewing the v1.1.6 pin move (baseAgent PR #362; row `2026-11-16T15:38:37Z`).

## The issue

v1.1.6's scaffold, step "Read PR body" (line 193):

```bash
{ echo "text<<PRBODY_EOF"; cat "${{ runner.temp }}/autosync-pr-body.md"; echo "PRBODY_EOF"; } >> "$GITHUB_OUTPUT"
```

1. **Fixed delimiter.** The body is written by the gate from the integrated update. A body line reading `PRBODY_EOF`
   ends the value early, and every following `name=value` line becomes another step output. GitHub's own guidance for
   multiline outputs is a random delimiter.
2. **No final newline.** If the body file lacks a trailing newline, the closing delimiter lands on the body's last line
   and the output is malformed.
3. **`${{ }}` inside `run:`.** `runner.temp` is safe today, but expression interpolation into a script is the pattern
   that template-injection advice warns against; an `env:` value avoids it.

## baseAgent's fix (PR into baseAgent `main`, branch `ci/autosync-f5-delimiter-2026-11-16`)

```yaml
      - name: Read PR body
        if: steps.gate.outputs.changed == 'true'
        id: prbody
        env:
          BODY_FILE: ${{ runner.temp }}/autosync-pr-body.md
        run: |
          delim="PRBODY_$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')"
          if grep -qF "$delim" "$BODY_FILE"; then echo "::error::the PR body contains the output delimiter; refusing" >&2; exit 1; fi
          { echo "text<<$delim"; cat "$BODY_FILE"; echo; echo "$delim"; } >> "$GITHUB_OUTPUT"
```

Tested locally: a body holding a `PRBODY_EOF` line and no final newline parses as four body lines with one closing
delimiter; a body holding the (forced) delimiter is refused with exit 1 and nothing written.

## Request

Carry the same change into the scaffold, so derived repositories that copy it byte-for-byte get it, and say in the
release notes that hand-ported workflows should take it too.
