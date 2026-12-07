// Run with node scripts/test_story_filter.mjs. No browser or shared credentials required.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const script = fs.readFileSync(new URL('../site/js/catalog.js', import.meta.url), 'utf8');
const node = (attrs = {}) => ({
  hidden: false,
  textContent: '',
  classList: { toggle() {} },
  getAttribute: name => attrs[name],
  setAttribute(name, value) { attrs[name] = value; }
});
const tiles = [
  node({ 'data-student': 'fixture-a', 'data-class': 'a', 'data-story-categories': 'character story' }),
  node({ 'data-student': 'fixture-b', 'data-class': 'b', 'data-story-categories': 'environment' }),
  node({ 'data-student': 'fixture-c', 'data-class': 'a' })
];
const button = (kind, value) => node({ 'data-filter': kind, 'data-value': value });
const [all, classA, storyAll, story, environment] = [
  button('all', ''), button('class', 'a'), button('story-all', ''), button('story', 'story'),
  button('story', 'environment')
];
const buttons = [all, classA, storyAll, story, environment];
const status = node();
const row = node();
row.hidden = true;
let click, langChange;
const grid = { querySelectorAll: () => tiles };
const controls = {
  querySelector: selector => selector === '[data-story-filters]' ? row : status,
  querySelectorAll: () => buttons,
  contains: button => buttons.includes(button),
  addEventListener(event, cb) { assert.equal(event, 'click'); click = cb; }
};
const documentElement = node({ 'data-lang': 'en' });
const document = {
  documentElement,
  querySelector: sel => ({
    '#portfolio [data-catalog]': grid,
    '#portfolio [data-catalog-bar]': controls
  })[sel],
  addEventListener(event, cb) { assert.equal(event, 'demo:lang'); langChange = cb; }
};
vm.runInNewContext(script, { document });
const select = btn => click({ target: { closest: () => btn } });
const hidden = () => tiles.map(t => t.hidden);
assert.equal(row.hidden, false);
assert.deepEqual(hidden(), [false, false, false]);
select(story);
assert.deepEqual(hidden(), [false, true, true]);
assert.equal(story.getAttribute('aria-pressed'), 'true');
select(classA);
select(environment);
assert.deepEqual(hidden(), [true, true, true]);
assert.match(status.textContent, /No works/);
documentElement.setAttribute('data-lang', 'zh');
langChange();
assert.equal(status.textContent, '这个筛选下暂无作品。');
select(storyAll);
assert.deepEqual(hidden(), [false, true, false]);
select(all);
assert.deepEqual(hidden(), [false, false, false]);
assert.equal(all.getAttribute('aria-pressed'), 'true');
console.log('story filter: multi-label, combined filter, clear, translated empty state passed');
