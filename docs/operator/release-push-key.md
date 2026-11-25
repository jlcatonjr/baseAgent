# baseAgent's release push key

`scripts/operator/tag-release.sh` takes three arguments: the commit, the release (signing) key, and a push key. The push key
carries git over SSH only. It is never the release key.

| | |
|---|---|
| Key file | `~/.config/agentteams/keys/baseagent-release-push` (ed25519, no passphrase, mode 600; the agent-denied operator-key store) |
| Fingerprint | `SHA256:J0WwA4n49OB97qadQNd17l0thUpKyYkZe3n++j+yngA` |
| GitHub | deploy key id `170525951` on jlcatonjr/baseAgent, **write**, titled "baseAgent release push (tag-release.sh, created 2026-11-20)", created 2026-11-20T05:12:17Z |
| Grant | `github-deploy-key-add`, an operator-signed row (`jim-operator-2026-10`) deriving from `security-review-release-push-key`, single use. Its EXECUTED row is in `.github/agents/references/security-decisions.log.csv` |
| Rule 11(d) | exception-registry entry `github-deploy-key-add@42cafdb8a96be932`, expiring **2026-12-20T23:59:59+00:00**. It holds the registry's only slot (cap default 1) |

## Due on or before 2026-12-20: retire or renew

After the expiry, an entry still marked `active` is *lapsed*. agentteams' `assert_within_aggregate_cap` then refuses
every later relaxing activation in `.github/agents` until the entry has a terminal status. So by that date the operator
does one of the following:

- **Retire it.** Remove deploy key `170525951` (destructive: it needs a `@security` clearance first, C-5) and flip the
  entry to `sunset` or `revoked` (`retire_exception`; the registry is a trust root, so the operator edits it).
- **Renew it.** Sign a new grant row, then add a new registry entry with a new expiry.

While the entry is active, any other relaxing authorization, such as P10's roster promotion, needs the cap raised or
this entry retired first (`@security`, 2026-11-20).
