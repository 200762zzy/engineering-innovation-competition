// 教学页运行时冒烟测试：用桩 DOM/Canvas 真正执行页面脚本，捕捉初始化异常
// 用法: node .tools/harness.js <html路径>
const fs = require('fs');
const path = process.argv[2];
const html = fs.readFileSync(path, 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) { console.log('FAIL 未找到 script'); process.exit(1); }
const src = m[1];

let drawCalls = 0, fillTexts = 0, errors = [];

const ctxStub = new Proxy({}, {
  get(t, k) {
    if (k === 'canvas') return { width: 900, height: 400 };
    if (k === 'measureText') return () => ({ width: 10 });
    return (...args) => { drawCalls++; if (k === 'fillText') fillTexts++; };
  },
  set() { return true; }
});

function mkEl(extra) {
  return Object.assign({
    addEventListener() {}, innerHTML: '', textContent: '', style: {},
    width: 0, height: 0,
    classList: { toggle() {}, add() {}, remove() {}, contains() { return false; } },
    getBoundingClientRect() { return { width: 900, height: 400 }; },
    getContext() { return ctxStub; },
    querySelector() { return { textContent: '' }; },
    appendChild() {}
  }, extra || {});
}

const buttons = [];
function mkBtn(act) {
  return mkEl({
    dataset: { act },
    addEventListener(ev, fn) { if (ev === 'click') buttons.push({ act, fn }); }
  });
}

const el = mkEl({ parentElement: mkEl() });

global.document = {
  getElementById() { return el; },
  querySelectorAll(sel) {
    if (sel === '[data-act]') return [mkBtn('speed'), mkBtn('torque')];
    return [];
  },
  createElement() { return mkEl(); }
};
global.window = { addEventListener() {}, devicePixelRatio: 1 };
global.performance = { now: () => 0 };
let rafCb = null;
global.requestAnimationFrame = (cb) => { rafCb = cb; return 1; };

try {
  eval(src);
} catch (e) {
  console.log('FAIL 初始化抛异常:', e.message);
  process.exit(1);
}

if (drawCalls === 0) { console.log('FAIL 初始化后没有任何绘制调用'); process.exit(1); }
console.log(`OK 初始化完成，绘制调用 ${drawCalls} 次，文字 ${fillTexts} 条`);

// 模拟动画推进 120 帧
let t = 0;
try {
  for (let i = 0; i < 120; i++) { t += 16; if (rafCb) rafCb(t); }
  console.log(`OK 动画推进 120 帧，累计绘制 ${drawCalls} 次`);
} catch (e) {
  console.log('FAIL 动画循环抛异常:', e.message);
  process.exit(1);
}

// 触发两个场景按钮
for (const b of buttons) {
  try {
    b.fn();
    for (let i = 0; i < 60; i++) { t += 16; if (rafCb) rafCb(t); }
    console.log(`OK 场景 ${b.act} 切换并推进 60 帧`);
  } catch (e) {
    console.log(`FAIL 场景 ${b.act} 抛异常:`, e.message);
    process.exit(1);
  }
}

if (fillTexts < 20) { console.log('WARN 绘制的文字偏少，可能画面是空的'); }
console.log('PASS 全部通过（绘制 ' + drawCalls + ' 次）');