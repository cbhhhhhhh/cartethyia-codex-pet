// Run with Node 24+ and a local checkout of the dsh-pet reference revision.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';

const root = resolve(process.argv[2]);
const sha = execFileSync('git', ['-C', root, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
assert.equal(sha, '2842be39540fe690e98aaee8e57aa0baf07fe8e6');
const source = name => import(pathToFileURL(resolve(root, 'dsh-pet/src', name)).href);
const spec = JSON.parse(await readFile(new URL('./fixtures/behavior-0.2.2.json', import.meta.url)));
const pet = JSON.parse(await readFile(new URL('../art/performances/behavior.json', import.meta.url)));
const gallery = JSON.parse(await readFile(new URL('../src/web/gallery.json', import.meta.url)));
const { rollKind, nextWorkStatusAnim, pickWeightedCategory } = await source('shared/pickers.ts');
const { extractChatAction } = await source('host/chat-action.ts');
const { extractChatImage } = await source('host/memes.ts');
const { currentTaskFromTodo } = await source('host/work-status.ts');
const names = pet.categories.flatMap(c => c.actions);
const pictures = gallery.map(m => ({ name: m.title, desc: m.description }));
for (const [r, fixed, kind] of spec.rolls) {
  assert.equal(rollKind(r, pet.weights, {fixed}), kind);
}
const random = Math.random;
try {
  for (const [roll, right, name] of spec.categoryRolls) {
    Math.random = () => roll;
    assert.equal(pickWeightedCategory(pet.categories, right ? 'right' : 'left').group, name);
  }
} finally {
  Math.random = random;
}
for (const [raw, text, image, action] of spec.media) {
  const acted = extractChatAction(raw, names);
  const picked = extractChatImage(acted.text, pictures);
  assert.equal(acted.action ?? '', action);
  assert.equal(picked.text, text);
  assert.equal(gallery.find(p => p.title === picked.image)?.id ?? '', image);
}
const wait = pet.work['waiting-for-approval'].clips;
for (const current of wait) assert.notEqual(nextWorkStatusAnim([wait], current), current);
assert.equal(nextWorkStatusAnim([pet.work.working.clips], pet.work.working.clips[0]), null);
const todos = [{status:'pending',content:'第一步'},{status:'in_progress',content:'第二步'},{status:'in_progress',content:'第三步'}];
assert.equal(currentTaskFromTodo({data:{todos}}), '第三步');
console.log(JSON.stringify({ upstream:sha, rolls:spec.rolls.length, categoryRolls:spec.categoryRolls.length, media:spec.media.length, workAlternatives:wait.length, taskPriority:true }));
