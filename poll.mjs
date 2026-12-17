import { readFileSync } from 'node:fs';
import { createAccount, createClient, isSuccessful } from 'genlayer-js';
import { studionet } from 'genlayer-js/chains';

const ADDRESS = '0xc9A8EF54c1041e346e3B16FE637143D4bb1Aa9Eb';
const HASH = '0x6476921fa466da16805e82d5ff30d31c4ed513a8483943cf3abfc0f86aafd30c';
const key = readFileSync(process.env.HOME + '/workspace/genlayer-portal/agent_wallet_key', 'utf8').trim();
const account = createAccount(key.startsWith('0x') ? key : '0x' + key);
const client = createClient({ chain: studionet, account });

for (let i = 0; i < 40; i++) {
  const tx = await client.getTransaction({ hash: HASH });
  console.log(new Date().toISOString(), 'status:', tx.statusName ?? tx.status, tx.txExecutionResultName ?? '');
  if (tx.txExecutionResultName) {
    console.log('successful:', isSuccessful(tx));
    break;
  }
  await new Promise(r => setTimeout(r, 15000));
}
const count = await client.readContract({ address: ADDRESS, functionName: 'get_count', args: [] });
console.log('get_count:', String(count));
const latest = await client.readContract({ address: ADDRESS, functionName: 'get_latest', args: [] });
console.log('get_latest:', latest);
