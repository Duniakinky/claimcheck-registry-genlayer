// Poll a Studio tx until FINALIZED (up to ~12 min), then print the latest check.
import { readFileSync } from 'node:fs';
import { createAccount, createClient, isSuccessful } from 'genlayer-js';
import { studionet } from 'genlayer-js/chains';

const ADDRESS = process.argv[2];
const HASH = process.argv[3];
if (!ADDRESS || !HASH) {
  console.error('usage: node poll-v2.mjs <ADDRESS> <TX_HASH>');
  process.exit(2);
}
const key = readFileSync(process.env.HOME + '/workspace/genlayer-portal/agent_wallet_key', 'utf8').trim();
const account = createAccount(key.startsWith('0x') ? key : '0x' + key);
const client = createClient({ chain: studionet, account });

for (let i = 0; i < 48; i++) {
  const tx = await client.getTransaction({ hash: HASH });
  console.log(new Date().toISOString(), 'status:', tx.statusName ?? tx.status, tx.txExecutionResultName ?? '');
  // NOTE: txExecutionResultName can be "NOT_VOTED" while still PENDING —
  // only FINALIZED is terminal.
  if ((tx.statusName ?? tx.status) === 'FINALIZED') {
    console.log('successful:', isSuccessful(tx));
    break;
  }
  await new Promise(r => setTimeout(r, 15000));
}
const count = await client.readContract({ address: ADDRESS, functionName: 'get_count', args: [] });
console.log('get_count:', String(count));
const latest = await client.readContract({ address: ADDRESS, functionName: 'get_latest', args: [] });
console.log('get_latest:', latest);
