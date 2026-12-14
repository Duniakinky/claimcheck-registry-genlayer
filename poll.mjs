import { readFileSync } from 'node:fs';
import { createAccount, createClient, isSuccessful } from 'genlayer-js';
import { studionet } from 'genlayer-js/chains';

const ADDRESS = '0xE22C379b2701c8047F96aa30875128ECD3D55379';
const HASH = '0x670cf80b868101bec7f30dcb06f3ca641c6c611de2cfc4b5fe11ba67c9432a89';
const key = readFileSync(process.env.HOME + '/.local/share/open-math/my-agent.key', 'utf8').trim();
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
