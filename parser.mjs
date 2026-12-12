import { createStreamingParser } from '@openuidev/lang-core';
import { createInterface } from 'node:readline';
import { readFileSync } from 'node:fs';

const {schema} = JSON.parse(readFileSync(new URL('./spec.json', import.meta.url)));
const parser = createStreamingParser(schema, 'Brief');
let size = 0;
for await (const line of createInterface({ input: process.stdin, crlfDelay: Infinity })) {
  try {
    if (Buffer.byteLength(line) > 33000) throw Error('Frame too large');
    const {chunk, done} = JSON.parse(line);
    if (typeof chunk !== 'string' || typeof done !== 'boolean') throw Error('Invalid frame');
    size += Buffer.byteLength(chunk);
    if (size > 32768) throw Error('Response too large');
    const result = parser.push(chunk, done);
    if (result.queryStatements.length || result.mutationStatements.length || Object.keys(result.stateDeclarations).length) {
      throw Error('This renderer does not execute state, queries, or mutations');
    }
    if (done && (!result.root || result.meta.errors.length || result.meta.unresolved.length || result.meta.incomplete)) {
      throw Error('The stream ended without a complete Brief');
    }
    const root = result.root?.typeName === 'Brief' ? result.root : null;
    process.stdout.write(JSON.stringify({root,done})+'\n');
    if (done) break;
  } catch (e) {
    process.stdout.write(JSON.stringify({error:e.message,done:true})+'\n');
    process.exitCode=1;
    break;
  }
}
