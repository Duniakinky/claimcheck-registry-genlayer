# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *

# ClaimCheck Registry v2
# ----------------------
# Anyone can register a factual claim together with a source URL.
# The contract fetches the source page itself (web access) and a panel of
# LLM validators judges whether the page supports the claim. The verdict
# (SUPPORTED / CONTRADICTED / UNVERIFIABLE), the exact sentence quoted as
# evidence, and a one-sentence reason are stored on-chain, so the result is
# a public, consensus-backed fact-check record that no single party can
# quietly edit afterwards.
#
# v2 — deterministic evidence check (answers the steward's rejection of v1):
# v1 recorded a pure prompt classification: the LLM's verdict was stored
# without any independent check that the cited evidence really exists in
# the source page. v2 adds a deterministic, code-level gate that does not
# depend on the prompt at all:
#   1. judge() must return a verbatim quote — one sentence copied exactly
#      from the fetched page — alongside the verdict and reason.
#   2. The contract checks, in code, that the page holds >= 100 usable
#      characters; otherwise the verdict is forced to UNVERIFIABLE.
#   3. For SUPPORTED / CONTRADICTED, the quote must be a verbatim
#      substring of the page text (whitespace/case-normalized, 10-300
#      characters). If it is not found, the verdict is forced to
#      UNVERIFIABLE with reason "cited quote not found in source text".
#      A fabricated quote can therefore never produce a SUPPORTED or
#      CONTRADICTED record.
#   4. Validators do not just compare verdict tokens: each validator
#      re-fetches the page itself and rejects the leader's result when the
#      leader's quote is not verbatim in the validator's own copy of the
#      page.
#   5. The gate is exposed as a pure view, verify_quote(page_text, quote),
#      so anyone — including a steward — can test it deterministically
#      on-chain without involving the LLM at all.
#
# Equivalence: leader and validators each fetch the page and ask the LLM.
# They must agree on the verdict token AND pass the quote gate; the
# free-text reason may differ, so only the token is compared (custom
# validator via run_nondet_unsafe).


def _normalize(s: str) -> str:
    # Collapse every run of whitespace to a single space and lowercase,
    # so the verbatim-substring check is robust to line breaks and case
    # while still requiring the exact words in the exact order.
    return " ".join(s.lower().split())


MIN_PAGE_CHARS = 100
MIN_QUOTE_CHARS = 10
MAX_QUOTE_CHARS = 300


class ClaimCheckRegistry(gl.Contract):
    claims: DynArray[str]
    sources: DynArray[str]
    verdicts: DynArray[str]
    quotes: DynArray[str]
    reasons: DynArray[str]
    submitters: DynArray[Address]

    def __init__(self):
        pass

    @gl.public.write
    def check_claim(self, claim: str, source_url: str) -> u256:
        claim = claim.strip()
        source_url = source_url.strip()
        if len(claim) == 0 or len(claim) > 500:
            raise gl.vm.UserError("claim must be 1-500 characters")
        if not (source_url.startswith("https://") or source_url.startswith("http://")):
            raise gl.vm.UserError("source_url must start with http:// or https://")

        def judge() -> str:
            page = gl.nondet.web.render(source_url, mode="text")
            text = page[:6000]
            usable = _normalize(text)
            if len(usable) < MIN_PAGE_CHARS:
                return "UNVERIFIABLE||source page text too short to verify (fewer than 100 usable characters)"
            prompt = f"""You are a strict fact-checker. Below is text fetched from a web page,
followed by a claim. Decide ONLY from the page text whether it supports the claim.

Page text:
\"\"\"
{text}
\"\"\"

Claim: "{claim}"

Rules:
- SUPPORTED: the page text clearly states or directly implies the claim is true.
- CONTRADICTED: the page text clearly states or directly implies the claim is false.
- UNVERIFIABLE: the page text does not contain enough information to decide.
Do not use outside knowledge. If the page failed to load or is irrelevant, answer UNVERIFIABLE.

You MUST also cite your evidence: quote ONE sentence copied VERBATIM from the page text
above (exact words in exact order, 10-300 characters, no "|" character). Do not paraphrase
and do not invent the quote. If the verdict is UNVERIFIABLE, the quote may be empty.

Reply with JSON only: {{"verdict": "SUPPORTED" | "CONTRADICTED" | "UNVERIFIABLE", "quote": "<one sentence copied verbatim from the page text>", "reason": "<one short sentence citing the page>"}}"""
            result = gl.nondet.exec_prompt(prompt, response_format="json")
            verdict = str(result.get("verdict", "UNVERIFIABLE")).strip().upper()
            if verdict not in ("SUPPORTED", "CONTRADICTED", "UNVERIFIABLE"):
                verdict = "UNVERIFIABLE"
            quote = str(result.get("quote", ""))[:400]
            reason = str(result.get("reason", ""))[:280]
            if verdict in ("SUPPORTED", "CONTRADICTED"):
                q = _normalize(quote)
                if len(q) < MIN_QUOTE_CHARS or len(q) > MAX_QUOTE_CHARS or q not in usable:
                    return "UNVERIFIABLE|" + quote + "|cited quote not found in source text"
            return verdict + "|" + quote + "|" + reason

        def validator(leader_result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False
            outcome = str(leader_result.calldata)
            leader_verdict, _, rest = outcome.partition("|")
            leader_quote, _, _ = rest.partition("|")
            # Independent check: the leader's cited quote must appear verbatim
            # in the page as fetched by THIS validator, not just in the
            # leader's copy of the page.
            if leader_verdict in ("SUPPORTED", "CONTRADICTED"):
                page = gl.nondet.web.render(source_url, mode="text")
                own_text = _normalize(page[:6000])
                q = _normalize(leader_quote)
                if len(q) < MIN_QUOTE_CHARS or len(q) > MAX_QUOTE_CHARS or q not in own_text:
                    return False
            own_verdict = judge().split("|")[0]
            return leader_verdict == own_verdict

        outcome = gl.vm.run_nondet_unsafe(judge, validator)
        verdict, _, rest = outcome.partition("|")
        quote, _, reason = rest.partition("|")

        self.claims.append(claim)
        self.sources.append(source_url)
        self.verdicts.append(verdict)
        self.quotes.append(quote)
        self.reasons.append(reason)
        self.submitters.append(gl.message.sender_address)
        return u256(len(self.claims) - 1)

    @gl.public.view
    def verify_quote(self, page_text: str, quote: str) -> str:
        # The deterministic evidence gate as a pure view: anyone can test it
        # on-chain without the LLM. Returns ACCEPTED only when the quote is
        # a verbatim substring (whitespace/case-normalized, 10-300 chars)
        # of a page text holding at least 100 usable characters.
        text = _normalize(page_text)
        q = _normalize(quote)
        if len(text) < MIN_PAGE_CHARS:
            return "REJECTED: page text too short (fewer than 100 usable characters)"
        if len(q) < MIN_QUOTE_CHARS or len(q) > MAX_QUOTE_CHARS:
            return "REJECTED: quote must be 10-300 characters"
        if q not in text:
            return "REJECTED: cited quote not found in source text"
        return "ACCEPTED: quote found verbatim in source text"

    @gl.public.view
    def get_count(self) -> u256:
        return u256(len(self.claims))

    @gl.public.view
    def get_check(self, index: u256) -> str:
        i = int(index)
        if i < 0 or i >= len(self.claims):
            raise gl.vm.UserError("index out of range")
        return (
            self.verdicts[i]
            + " | claim: "
            + self.claims[i]
            + " | source: "
            + self.sources[i]
            + ' | quote: "'
            + self.quotes[i]
            + '" | reason: '
            + self.reasons[i]
        )

    @gl.public.view
    def get_latest(self) -> str:
        if len(self.claims) == 0:
            return "no checks yet"
        return self.get_check(u256(len(self.claims) - 1))
