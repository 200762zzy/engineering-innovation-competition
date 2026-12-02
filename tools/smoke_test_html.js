// 教学页运行时冒烟测试：用桩 DOM/Canvas 真正执行页面脚本
// 覆盖三件事：① 初始化异常 ② 动画帧推进 ③ 点击所有已注册的按钮
// 用法: node tools/smoke_test_html.js <html路径>
const fs = require('fs');

const path = process.argv[2];
if (!path) { console.log('用法: node tools/smoke_test_html.js <html路径>'); process.exit(1); }

const html = fs.readFileSync(path, 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) { console.log('FAIL 未找到 script'); process.exit(1); }
const src = m[1];

let drawCalls = 0, fillTexts = 0;
const clickHandlers = [];   // {where, fn}

const ctxStub = new Proxy({}, {
  get(t, k) {
    if (k === 'canvas') return { width: 900, height: 400 };
    if (k === 'measureText') return () => ({ width: 10 });
    return (...args) => { drawCalls++; if (k === 'fillText') fillTexts++; };
  },
  set() { return true; }
});

function makeEl(tag) {
  const el = {
    _tag: tag,
    innerHTML: '', textContent: '', style: {}, width: 0, height: 0,
    dataset: {},
    classList: { toggle() {}, add() {}, remove() {}, contains() { return false; } },
    addEventListener(ev, fn) { if (ev === 'click') clickHandlers.push({ where: tag, fn }); },
    getBoundingClientRect() { return { width: 900, height: 400 }; },
    getContext() { return ctxStub; },
    querySelector() { return makeEl('child'); },
    appendChild() {},
    setAttribute() {},
    focus() {}
  };
  el.parentElement = null;   // 延迟赋值，避免无限递归
  return el;
}

// 每个 id 复用同一个桩，parentElement 指向一个通用容器
const container = makeEl('container');
container.parentElement = container;
const byId = new Map();
function idEl(id) {
  if (!byId.has(id)) {
    const e = makeEl('#' + id);
    e.parentElement = container;
    byId.set(id, e);
  }
  return byId.get(id);
}

const queryEls = [];
function selEl(sel, i) {
  const key = sel + '#' + i;
  let e = queryEls.find(x => x._key === key);
  if (!e) {
    e = makeEl(sel);
    e._key = key;
    e.parentElement = container;
    queryEls.push(e);
  }
  return e;
}

global.document = {
  getElementById(id) { return idEl(id); },
  querySelectorAll(sel) {
    // 常见选择器返回若干净对象，让页面自己的 forEach 能跑
    const n = 4;
    const arr = [];
    for (let i = 0; i < n; i++) arr.push(selEl(sel, i));
    return arr;
  },
  querySelector(sel) { return selEl(sel, 0); },
  createElement(t) { return makeEl(t); },
  addEventListener() {}
};
global.window = {
  addEventListener() {},
  devicePixelRatio: 1,
  innerWidth: 1440,
  innerHeight: 900
};
global.performance = { now: () => 0 };
let rafCb = null;
global.requestAnimationFrame = (cb) => { rafCb = cb; return 1; };

/* ① 初始化 */
try {
  eval(src);
} catch (e) {
  console.log('FAIL 初始化抛异常:', e.message);
  process.exit(1);
}
if (drawCalls === 0) { console.log('FAIL 初始化后没有任何绘制调用（可能白屏）'); process.exit(1); }
console.log(`OK   初始化完成：绘制 ${drawCalls} 次，文字 ${fillTexts} 条`);

/* ② 推进动画 */
let clock = 0;
try {
  for (let i = 0; i < 240; i++) { clock += 16; if (rafCb) rafCb(clock); }
  console.log(`OK   推进 240 帧：累计绘制 ${drawCalls} 次`);
} catch (e) {
  console.log('FAIL 动画循环抛异常:', e.message);
  process.exit(1);
}

/* ③ 点击所有按钮 */
const seen = new Set();
let clicked = 0;
for (const h of clickHandlers) {
  if (seen.has(h.fn)) continue;
  seen.add(h.fn);
  try {
    h.fn({ clientX: 120, clientY: 120, preventDefault() {}, stopPropagation() {}, target: null });
    for (let i = 0; i < 60; i++) { clock += 16; if (rafCb) rafCb(clock); }
    clicked++;
  } catch (e) {
    console.log(`FAIL 按钮（${h.where}）处理函数抛异常:`, e.message);
    process.exit(1);
  }
}
console.log(`OK   触发 ${clicked} 个按钮处理函数，无异常`);

if (fillTexts < 8) console.log('WARN 文字绘制偏少，画面可能是空的');
console.log(`PASS 全部通过（累计绘制 ${drawCalls} 次）`);