# ClaimCheck Registry — GenLayer Intelligent Contract

A consensus-backed fact-check registry built as a [GenLayer](https://genlayer.com)
Intelligent Contract. Anyone can register a factual claim together with a source
URL; the contract fetches the source page itself, a panel of LLM validators judges
whether the page supports the claim, and the verdict is stored on-chain as a public
record that no single party can quietly edit afterwards.

## How it works

1. `check_claim(claim, source_url)` — registers a claim (1–500 chars) and an
   http(s) source URL.
2. Inside the contract, `gl.nondet.web.render` fetches the source page and
   `gl.nondet.exec_prompt` asks an LLM to judge the claim **only from the page
   text**: `SUPPORTED`, `CONTRADICTED`, or `UNVERIFIABLE`, with a verbatim quote
   from the page as evidence plus a one-sentence reason.
3. Equivalence uses a custom validator (`gl.vm.run_nondet_unsafe`): leader and
   validators each fetch the page and run the LLM independently, and must agree
   on the **verdict token**. The free-text reason may differ between nodes, so
   only the token is compared — this keeps consensus strict where it matters
   and tolerant where wording naturally varies.
4. Verdict, quoted evidence, reason, claim, source, and submitter are appended
   to on-chain storage.

Views: `get_count()`, `get_check(index)`, `get_latest()`,
`verify_quote(page_text, quote)`.

## v2 — deterministic evidence check (Dec 17, 2026)

v1 was rejected by the Builder steward: *"The registry records a prompt
classification without independently checking the cited evidence or applying
domain rules beyond the prompt."* That was correct — v1 stored the LLM's
verdict with no code-level check that the cited evidence really exists in the
source page. v2 answers it with a deterministic gate that does not depend on
the prompt at all:

1. `judge()` must return a **verbatim quote** — one sentence copied exactly
   from the fetched page — alongside the verdict and reason. The quote is
   stored on-chain with the verdict, so the cited evidence is auditable.
2. The contract checks, **in code**: the page must hold ≥ 100 usable
   characters, otherwise the verdict is forced to `UNVERIFIABLE`.
3. For `SUPPORTED` / `CONTRADICTED`, the quote must be a **verbatim
   substring** of the page text (whitespace/case-normalized, 10–300
   characters). If it is not found, the verdict is forced to `UNVERIFIABLE`
   with reason `cited quote not found in source text`. A fabricated quote can
   therefore never produce a `SUPPORTED` or `CONTRADICTED` record.
4. Validators do not just compare verdict tokens: each validator **re-fetches
   the page itself** and rejects the leader's result when the leader's quote
   is not verbatim in the validator's own copy of the page.
5. The gate is exposed as a pure view, `verify_quote(page_text, quote)`, so
   anyone — including a steward — can test it deterministically on-chain
   without involving the LLM at all.

### v2 live demos (GenLayer Studio testnet, chain 61999 — all verified Dec 17, 2026)

**Deterministic gate — `verify_quote` (no LLM involved):**

| Test | Result |
| --- | --- |
| Real quote from example.com | `ACCEPTED: quote found verbatim in source text` |
| Fabricated quote ("founded in 1999 by the IETF") | `REJECTED: cited quote not found in source text` |
| Page text < 100 usable chars | `REJECTED: page text too short (fewer than 100 usable characters)` |
| Quote < 10 chars | `REJECTED: quote must be 10-300 characters` |

**On-chain `check_claim` demos (contract `0xc9A8EF54c1041e346e3B16FE637143D4bb1Aa9Eb`):**

| # | Claim / source | Stored verdict |
| --- | --- | --- |
| 0 | "Example Domain is a domain for use in documentation examples without needing permission." — example.com | **SUPPORTED**, quote: *"This domain is for use in documentation examples without needing permission."* (tx `0x6476921fa466da16805e82d5ff30d31c4ed513a8483943cf3abfc0f86aafd30c`) |
| 1 | "This robots file disallows all crawling." — httpbin.org/robots.txt | **UNVERIFIABLE** — `source page text too short to verify (fewer than 100 usable characters)`; the short-page gate fired on-chain (tx `0x064d4eef51c9b015e50f2df363875b74ec6128f0eba16a269e108979dafec9ac`) |
| 2 | "Example Domain is operated by Google." — example.com | **UNVERIFIABLE** — the page does not mention who operates the domain (tx `0x30b1a1ecb8e83c3660355f95907730eed1460bb2a20216e2d7e5517f597a16f5`) |
| 3 | Same claim as #0 but with "permission" changed to "approval" | **SUPPORTED** with the *verbatim* page quote ("...without needing permission.") — the LLM judged the wording equivalent but still had to cite the real sentence (tx `0x1dbbe671259a3c5e8d42db7db35760848bd5255abd0da7d5036b30480f9a77ad`) |

Honest limit: in the live checks the LLM quoted verbatim every time, so the
substring gate never had to fire inside `check_claim` itself — it stands as the
backstop, and its correctness is proven deterministically by the
`verify_quote` demos above (same code path) plus demo #1, where the
short-page gate did fire on-chain.

## Deployed (GenLayer Studio testnet, chain 61999)

### v2 (current)

- Contract: `0xc9A8EF54c1041e346e3B16FE637143D4bb1Aa9Eb`
- Deploy tx: `0xab30d7a084239fa462231a73b0eecb66a770ed4e3792b31bbbd5dbdaef0e9d61`
- Deployer: `0xB4587232Ea73dEeb3634a4b4BE5A4Dc3760A33b9` (agent wallet)
- Explorer: https://explorer-studio.genlayer.com/address/0xc9A8EF54c1041e346e3B16FE637143D4bb1Aa9Eb

### v1 (superseded, REJECTED by steward — kept for reference)

- Contract: `0xE22C379b2701c8047F96aa30875128ECD3D55379`
- Deploy tx: `0x5507b633a03681cdbbcfefa1c65b2d69231b21bce32c471203d0b2cd7ad01964`
- First check tx: `0x670cf80b868101bec7f30dcb06f3ca641c6c611de2cfc4b5fe11ba67c9432a89`
  - Claim: "Example Domain is a domain for use in documentation examples
    without needing permission." — source `https://example.com`
  - Verdict stored on-chain: **SUPPORTED** — reason: *The page states, "This
    domain is for use in documentation examples without needing permission."*
- Explorer: https://explorer-studio.genlayer.com/address/0xE22C379b2701c8047F96aa30875128ECD3D55379

## Usage

Deploy / interact with the official `genlayer-js` SDK against Studio testnet
(`studionet` chain). See `deploy.mjs` and `test.mjs` for the exact scripts used
(fee estimation included, since Studio charges fees under Consensus v0.6).
`test-v2.mjs` / `test-v2b.mjs` run the v2 demos above against a deployed
address. The deployer key is read from a local file and is never committed.

## Attribution

Built by Abangkrunchy with Muse Spark / Muse as AI assistant.
Contract source: `contracts/claim_check_registry.py`.
