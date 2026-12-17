// ClaimCheck Registry v2 — part 2 (demo A already done, tx 0x6476921f...,
// SUPPORTED with verbatim quote stored). Runs:
//  (1) verify_quote view demos — deterministic gate, no LLM:
//      real quote -> ACCEPTED, fabricated quote -> REJECTED,
//      too-short page -> REJECTED, too-short quote -> REJECTED.
//  (2) check_claim demo B — source page with <100 usable chars
//      (https://httpbin.org/robots.txt): expect UNVERIFIABLE, reason
//      "source page text too short to verify".
//  (3) check_claim demo C — false claim about example.com:
//      expect UNVERIFIABLE (no fabricated quote can produce SUPPORTED).
// Usage: node test-v2b.mjs <V2_CONTRACT_ADDRESS>
import { readFileSync } from 'node:fs';
import { createAccount, createClient, isSuccessful } from 'genlayer-js';
import { studionet } from 'genlayer-js/chains';

const ADDRESS = process.argv[2];
if (!ADDRESS || !ADDRESS.startsWith('0x')) {
  console.error('usage: node test-v2b.mjs <V2_CONTRACT_ADDRESS>');
  process.exit(2);
}
const key = readFileSync(process.env.HOME + '/workspace/genlayer-portal/agent_wallet_key', 'utf8').trim();
const account = createAccount(key.startsWith('0x') ? key : '0x' + key);
const client = createClient({ chain: studionet, account });
console.log('caller:', account.address);
console.log('contract:', ADDRESS);

async function callCheck(claim, source, label) {
  const estimate = await client.estimateTransactionFeesForWrite({
    address: ADDRESS, functionName: 'check_claim', args: [claim, source],
  });
  console.log(`[${label}] write feeValue:`, String(estimate.feeValue));
  const txId = await client.writeContract({
    address: ADDRESS, functionName: 'check_claim', args: [claim, source],
    fees: { distribution: estimate.distribution, feeValue: estimate.feeValue },
  });
  console.log(`[${label}] check_claim tx:`, txId);
  // waitForFinalization times out on slow consensus; poll instead.
  for (let i = 0; i < 48; i++) {
    const tx = await client.getTransaction({ hash: txId });
    console.log(`[${label}] poll ${i}:`, tx.statusName ?? tx.status, tx.txExecutionResultName ?? '');
    if (tx.txExecutionResultName) {
      console.log(`[${label}] successful:`, isSuccessful(tx));
      break;
    }
    await new Promise(r => setTimeout(r, 15000));
  }
  const latest = await client.readContract({ address: ADDRESS, functionName: 'get_latest', args: [] });
  console.log(`[${label}] get_latest:`, latest);
  return txId;
}

// ---- (1) verify_quote demos (pure view, deterministic) ----
const exampleHtml = await (await fetch('https://example.com')).text();
const exampleRendered = exampleHtml.replace(/<[^>]*>/g, ' ');
console.log('example.com fetched, chars:', exampleHtml.length);
const realQuote = 'This domain is for use in documentation examples without needing permission.';
const fakeQuote = 'Example Domain was founded in 1999 by the Internet Engineering Task Force.';
const gateCases = [
  ['real quote (expect ACCEPTED)', exampleRendered, realQuote],
  ['fabricated quote (expect REJECTED: not found)', exampleRendered, fakeQuote],
  ['short page (expect REJECTED: too short)', 'Too short.', realQuote],
  ['short quote (expect REJECTED: 10-300 chars)', exampleRendered, 'Example.'],
];
for (const [label, page, quote] of gateCases) {
  const out = await client.readContract({ address: ADDRESS, functionName: 'verify_quote', args: [page, quote] });
  console.log(`[verify_quote] ${label}:`, out);
}

// ---- (2) demo B: page too short ----
await callCheck(
  'This robots file disallows all crawling.',
  'https://httpbin.org/robots.txt',
  'demo-B short page',
);

// ---- (3) demo C: false claim ----
await callCheck(
  'Example Domain is operated by Google.',
  'https://example.com',
  'demo-C false claim',
);

const count = await client.readContract({ address: ADDRESS, functionName: 'get_count', args: [] });
console.log('get_count:', String(count));
console.log('DONE test-v2b');
