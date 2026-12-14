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
   text**: `SUPPORTED`, `CONTRADICTED`, or `UNVERIFIABLE`, with a one-sentence
   reason citing the page.
3. Equivalence uses a custom validator (`gl.vm.run_nondet_unsafe`): leader and
   validators each fetch the page and run the LLM independently, and must agree
   on the **verdict token**. The free-text reason may differ between nodes, so
   only the token is compared — this keeps consensus strict where it matters
   and tolerant where wording naturally varies.
4. Verdict, reason, claim, source, and submitter are appended to on-chain
   storage.

Views: `get_count()`, `get_check(index)`, `get_latest()`.

## Deployed (GenLayer Studio testnet, chain 61999)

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
The deployer key is read from a local file and is never committed.

## Attribution

Built by Abangkrunchy with Muse Spark / Muse as AI assistant.
Contract source: `contracts/claim_check_registry.py`.
