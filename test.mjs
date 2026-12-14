import { readFileSync } from 'node:fs';
import { createAccount, createClient, isSuccessful } from 'genlayer-js';
import { studionet } from 'genlayer-js/chains';

const ADDRESS = '0xE22C379b2701c8047F96aa30875128ECD3D55379';
const key = readFileSync(process.env.HOME + '/.local/share/open-math/my-agent.key', 'utf8').trim();
const account = createAccount(key.startsWith('0x') ? key : '0x' + key);
const client = createClient({ chain: studionet, account });

const claim = 'Example Domain is a domain for use in documentation examples without needing permission.';
const source = 'https://example.com';

const estimate = await client.estimateTransactionFeesForWrite({
  address: ADDRESS, functionName: 'check_claim', args: [claim, source],
});
console.log('write feeValue:', String(estimate.feeValue));

const txId = await client.writeContract({
  address: ADDRESS, functionName: 'check_claim', args: [claim, source],
  fees: { distribution: estimate.distribution, feeValue: estimate.feeValue },
});
console.log('check_claim tx:', txId);
const tx = await client.waitForFinalization({ hash: txId });
console.log('status:', tx.txExecutionResultName, 'successful:', isSuccessful(tx));

const count = await client.readContract({ address: ADDRESS, functionName: 'get_count', args: [] });
console.log('get_count:', String(count));
const latest = await client.readContract({ address: ADDRESS, functionName: 'get_latest', args: [] });
console.log('get_latest:', latest);
