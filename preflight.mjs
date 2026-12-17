// Preflight: derive agent-wallet address (prints ADDRESS ONLY, never the key),
// fetch the v1 deploy tx sender, and read the agent wallet Studio balance.
import { readFileSync } from 'node:fs';
import { createAccount, createClient } from 'genlayer-js';
import { studionet } from 'genlayer-js/chains';

const key = readFileSync(process.env.HOME + '/workspace/genlayer-portal/agent_wallet_key', 'utf8').trim();
const account = createAccount(key.startsWith('0x') ? key : '0x' + key);
const client = createClient({ chain: studionet, account });
console.log('agent wallet address:', account.address);

const tx = await client.getTransaction({ hash: '0x5507b633a03681cdbbcfefa1c65b2d69231b21bce32c471203d0b2cd7ad01964' });
console.log('v1 deploy tx from:', tx.from ?? tx.sender ?? JSON.stringify(Object.keys(tx)));
console.log('v1 deploy tx status:', tx.statusName, tx.txExecutionResultName);

// Balance via the client's public client if available
try {
  const bal = await client.getBalance({ address: account.address });
  console.log('agent wallet balance:', String(bal));
} catch (e) {
  console.log('getBalance unavailable:', e.message?.slice(0, 200));
}
