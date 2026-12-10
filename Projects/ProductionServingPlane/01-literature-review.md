# 01 — Literature Review

**Project:** `Projects/ProductionServingPlane/` (baseAgent P2) · **Author:** Claude (Opus 4.8,
ResearchTeam roles) · **Created:** 2026-09-07
**Citation style:** Chicago author-date. Every source is verified — copied from a baseAgent
verified-pool bibliography, or resolved this session (2026-09-07) via a search resolver and
labelled METADATA-ONLY in `references/bibliography.bib`. No source is invented (Constitutional
Rule 5; C-4).

Producing deliverable; emitted in full.

## 1. Scope of the review

The serve plane sits at the intersection of four established literatures: **multi-tenant
isolation**, **egress and data-exfiltration governance**, **tamper-evident audit logging and
transcript custody**, and **confidential/secure deployment of agentic systems**. This review
surveys each to establish the vocabulary and the honest ceilings against which components 02–06
measure baseAgent's implementation. It does not re-derive the object-capability and agentic-threat
foundations, which are the subject of `Projects/SecurityPOLA/`; it draws on them where they bear on
operations.

A single discipline governs the whole review: **well-formed is not resolved.** A resolving DOI
establishes that a source exists and roughly matches its title; it never establishes that the
source supports the specific claim attached to it. Three sources here are METADATA-ONLY (record
confirmed, body not read this session) and are used only for the framing claims their titles and
abstracts directly support.

## 2. Multi-tenant isolation

The classical result is Lampson's (1973) statement of the **confinement problem** — keeping a
program from leaking information beyond its intended bounds — and its enduring lesson that
confinement is never perfect because of **covert channels**. Every multi-tenant isolation scheme is
an attempt to bound, not eliminate, that leakage, and every honest one names its residual channel.
Saltzer and Schroeder's (1975) protection principles — **least privilege**, **complete mediation**,
**fail-safe defaults** — are the design canon against which an isolation layer is judged: does every
access get checked, does the system default to denial, does each principal hold only the authority
it needs?

The mechanisms that realize isolation at the OS level form a coherent family. Watson et al. (2010)
show with **Capsicum** that a process can drop its global-namespace access (`cap_enter()`) and
operate only on attenuated file descriptors — "the fd is the capability" — the cleanest native
expression of outside-in confinement. On Linux the equivalent is assembled from **Landlock**
(unprivileged filesystem scoping, inherited by children) and **seccomp-BPF** (cutting the syscall
surface) (The Linux Kernel Developers 2021). At the language-runtime level, the **WASI** design
principle is that "a Wasm module or component starts with no ambient authority and can only do what
the host explicitly grants," with filesystem access only through preopened directories (WebAssembly
WASI Subgroup 2019). This family is exactly what baseAgent names as its real per-tenant boundary
(components 02, 05): one `wasmtime` instance per tenant under a netns + cgroup + bwrap sandbox. The
serve plane's own app-tier tenancy is deliberately weaker — "isolation-by-structure, not isolation"
— and the literature explains why that distinction is not pedantry: structural separation is a
least-common-mechanism convenience, not a mediated boundary, and an in-process adversary defeats it.

## 3. Egress and data-exfiltration governance

The agentic-threat literature reframes egress control as the central security problem for a
tool-using LLM. The **OWASP Top 10 for LLM Applications** (OWASP GenAI Security Project 2025)
enumerates *sensitive information disclosure* (data exfiltration / DLP) and *excessive agency*
(over-granted operational autonomy) alongside *prompt injection* as top risks. Greshake et al.
(2023) give the empirical case that closes the loop: **indirect prompt injection**, where
adversarial text in content an agent merely reads redirects its tool use — the confused deputy
(Hardy 1988) instantiated in an LLM. The operational conclusion baseAgent draws is that "the agent
complies" is not a control, so the serve plane assumes an actively hostile in-process occupant
(component 03).

The governance response in the literature is **contextual attenuation of authority**. Birgisson et
al. (2014) introduce **macaroons** — chained bearer credentials carrying *caveats* that attenuate
and contextually confine authority (this endpoint, this time window, this size). The **Biscuit**
specification (Eclipse Biscuit Project 2021) is the public-key-signed, offline-attenuable successor
with a Datalog authorizer. These are the closest formal analogues to the serve plane's egress guard:
a per-request check that a call is to the one allow-listed endpoint, within a size cap, without a
credential fingerprint in the payload, and within rate (component 03). The honest gap the literature
also supplies: a caveat is cryptographically self-enforcing, whereas baseAgent's guard enforces only
once the OS layer funnels all traffic through it — and a bearer/symmetric credential "defends a
keyless actor, not a key-holder." Notably, baseAgent's closeout marks a Biscuit/Datalog policy
engine a HARD STOP ("do not build"), so the successor design is cited here as the road deliberately
not taken, not as an aspiration.

The residual that no egress scheme closes is the **sanctioned channel** itself. An agent must reach
its model; that endpoint is bidirectional; monitoring bounds detection latency but never proves
non-exfiltration. This is Lampson's covert channel in modern dress, and it is baseAgent's permanent
T6 residual (components 03, 06).

## 4. Tamper-evident audit logging and transcript custody

The custody literature separates two properties baseAgent keeps separate. The first is
**cryptographic timestamping**: Haber and Stornetta (1991) show how to bind a document's hash to a
moment such that it cannot be back- or forward-dated. This is exactly the guarantee a signed
acceptance transcript provides — *this capture happened and was not altered since* — and exactly the
limit: it says nothing about the present state of the system (baseAgent's "signing ≠
re-verification," component 04). The signature primitive baseAgent uses, **Ed25519** (Bernstein et
al. 2012), is asymmetric, which is the load-bearing choice: the in-repo verifier holds only a public
key, so verification requires no secret and a repo-holder cannot forge a green transcript.

The second property is **tamper-evident logging** proper. Crosby and Wallach (2009) give efficient
data structures — a Merkle **history tree** — that let an append-only log prove *membership* (an
event is present) and *consistency* (the log now is consistent with the log then) in O(log n) size,
keeping an untrusted logger honest against auditors. This is the ideal against which baseAgent's
off-box ledger is honestly measured and found wanting: the reference ledger is append-only and
fail-closed but has **no hash-chain and no MAC**, so it achieves tamper-*resistance* through
at-least-once shipping to a separate process, not tamper-*evidence* in Crosby and Wallach's sense
(component 04). Production is expected to point the sink at a real SIEM. The value of surveying this
literature is precisely that it names the property the reference implementation does *not* yet have,
which is the kind of honesty the whole project is built on.

## 5. Confidential and secure deployment of agentic systems

Vendor-engineering practice converges on the same architecture baseAgent targets. Block's Goose
documents that it "runs with full user privileges by default," with permission modes that are
in-process approval gates (not OS boundaries) and only an optional, off-by-default, macOS-only
Seatbelt sandbox and no native Linux sandbox (Block, Inc.). Anthropic's engineering account of the
Claude Code sandbox reaches OS-level enforcement through macOS Seatbelt / Linux bubblewrap and
motivates a bounded egress proxy with an SSH-key-exfiltration scenario (Anthropic 2026). Both
confirm the shape of baseAgent's contribution: the agent runtime confines little by default, so a
deployment must supply outside-in OS confinement (Layer C) plus a sole-egress proxy holding the
credential — and must do so on Linux, because the macOS path is inert or fails closed for the
network and syscall controls that matter (components 03, 05).

The deployment literature also underwrites two of baseAgent's procedural commitments: build and test
every confinement gate in a disposable non-prod environment before trusting it, and treat the host
itself as the irreducible trust root (host-as-TCB) whose mis-wiring is a first-class failure mode.
The second is the permanent residual that no deployment sophistication removes — a mis-wired or
compromised host "defeats everything" (component 06).

## 6. Synthesis and gaps

The four literatures converge on a single template: assume a hostile in-process agent; supply a
mediated, default-deny boundary at the OS level; bound (never close) the sanctioned egress channel;
sign captures asymmetrically for custody; and treat the host as the trust root. baseAgent
implements this template with unusual candor about where it falls short of each literature's ideal —
structural tenancy short of mediated isolation, an append-only ledger short of a history tree,
macOS blueprints short of Linux enforcement.

**Named gaps in the available literature coverage.** Three sources (Crosby and Wallach 2009; Haber
and Stornetta 1991; Bernstein et al. 2012) are METADATA-ONLY: their records are verified but their
bodies were not read this session, so they are used only for framing claims their titles and
abstracts directly support, and any deeper mechanism attribution should be confirmed against the
source before load-bearing use. No dedicated peer-reviewed source on *confidential computing / TEE*
deployment was drawn into the verified pool; the confidential-deployment thread here rests on
vendor-engineering accounts (Goose, Claude Code) and should be strengthened with a primary TEE
source in a future pass (flagged in STATUS).

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Anthropic. 2026. "How We Built the Sandbox for Claude Code (Engineering)." https://www.anthropic.com/engineering/claude-code-sandboxing

Bernstein, Daniel J., Niels Duif, Tanja Lange, Peter Schwabe, and Bo-Yin Yang. 2012. "High-Speed High-Security Signatures." *Journal of Cryptographic Engineering* 2 (2): 77–89. https://doi.org/10.1007/s13389-012-0027-1

Birgisson, Arnar, Joe Gibbs Politz, Úlfar Erlingsson, Ankur Taly, Michael Vrable, and Mark Lentczner. 2014. "Macaroons: Cookies with Contextual Caveats for Decentralized Authorization in the Cloud." *NDSS 2014.* https://www.ndss-symposium.org/ndss2014/ndss-2014-programme/macaroons-cookies-contextual-caveats-decentralized-authorization-cloud/

Block, Inc. "Goose SECURITY.md; Permission Modes; macOS Sandbox." https://github.com/block/goose/blob/main/SECURITY.md

Crosby, Scott A., and Dan S. Wallach. 2009. "Efficient Data Structures for Tamper-Evident Logging." *18th USENIX Security Symposium*, 317–334. https://www.usenix.org/conference/usenixsecurity09/technical-sessions/presentation/efficient-data-structures-tamper-evident

Eclipse Biscuit Project. 2021. "Biscuit Specifications: Public-Key-Signed Authorization Tokens with Offline Attenuation and Datalog Checks." https://doc.biscuitsec.org/reference/specifications.html

Greshake, Kai, Sahar Abdelnabi, Shailesh Mishra, Christoph Endres, Thorsten Holz, and Mario Fritz. 2023. "Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection." *AISec '23.* https://doi.org/10.1145/3605764.3623985

Haber, Stuart, and W. Scott Stornetta. 1991. "How to Time-Stamp a Digital Document." *Journal of Cryptology* 3 (2): 99–111. https://doi.org/10.1007/BF00196791

Hardy, Norm. 1988. "The Confused Deputy." *ACM SIGOPS Operating Systems Review* 22 (4): 36–38. https://doi.org/10.1145/54289.871709

Lampson, Butler W. 1973. "A Note on the Confinement Problem." *Communications of the ACM* 16 (10): 613–615. https://doi.org/10.1145/362375.362389

OWASP GenAI Security Project. 2025. "OWASP Top 10 for LLM Applications 2025." https://genai.owasp.org/llm-top-10/

Saltzer, Jerome H., and Michael D. Schroeder. 1975. "The Protection of Information in Computer Systems." *Proceedings of the IEEE* 63 (9): 1278–1308. https://doi.org/10.1109/PROC.1975.9939

The Linux Kernel Developers. 2021. "Landlock: Unprivileged Access Control." https://docs.kernel.org/userspace-api/landlock.html

Watson, Robert N. M., Jonathan Anderson, Ben Laurie, and Kris Kennaway. 2010. "Capsicum: Practical Capabilities for UNIX." *19th USENIX Security Symposium.* https://www.usenix.org/conference/usenixsecurity10/capsicum-practical-capabilities-unix

WebAssembly WASI Subgroup. 2019. "WASI Design Principles." https://github.com/WebAssembly/WASI/blob/main/docs/DesignPrinciples.md
