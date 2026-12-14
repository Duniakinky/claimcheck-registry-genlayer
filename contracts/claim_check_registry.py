# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *

# ClaimCheck Registry
# -------------------
# Anyone can register a factual claim together with a source URL.
# The contract fetches the source page itself (web access) and a panel of
# LLM validators judges whether the page supports the claim. The verdict
# (SUPPORTED / CONTRADICTED / UNVERIFIABLE) plus a one-sentence reason is
# stored on-chain, so the result is a public, consensus-backed fact-check
# record that no single party can quietly edit afterwards.
#
# Equivalence: leader and validators each fetch the page and ask the LLM.
# They must agree on the verdict token; the free-text reason may differ,
# so only the token is compared (custom validator via run_nondet_unsafe).


class ClaimCheckRegistry(gl.Contract):
    claims: DynArray[str]
    sources: DynArray[str]
    verdicts: DynArray[str]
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

Reply with JSON only: {{"verdict": "SUPPORTED" | "CONTRADICTED" | "UNVERIFIABLE", "reason": "<one short sentence citing the page>"}}"""
            result = gl.nondet.exec_prompt(prompt, response_format="json")
            verdict = str(result.get("verdict", "UNVERIFIABLE")).strip().upper()
            if verdict not in ("SUPPORTED", "CONTRADICTED", "UNVERIFIABLE"):
                verdict = "UNVERIFIABLE"
            reason = str(result.get("reason", ""))[:280]
            return verdict + "|" + reason

        def validator(leader_result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False
            leader_verdict = str(leader_result.calldata).split("|")[0]
            own_verdict = judge().split("|")[0]
            return leader_verdict == own_verdict

        outcome = gl.vm.run_nondet_unsafe(judge, validator)
        verdict, _, reason = outcome.partition("|")

        self.claims.append(claim)
        self.sources.append(source_url)
        self.verdicts.append(verdict)
        self.reasons.append(reason)
        self.submitters.append(gl.message.sender_address)
        return u256(len(self.claims) - 1)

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
            + " | reason: "
            + self.reasons[i]
        )

    @gl.public.view
    def get_latest(self) -> str:
        if len(self.claims) == 0:
            return "no checks yet"
        return self.get_check(u256(len(self.claims) - 1))
