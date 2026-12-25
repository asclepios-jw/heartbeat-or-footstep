// 크롬으로 화면을 열어 확인한다: node test/ui_check.mjs [캡처를 둘 폴더]
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'hr-')), out = path.resolve(process.argv[2] || tmp); fs.mkdirSync(out, { recursive: true });
const ch = spawn('google-chrome', ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${tmp}/prof`, '--no-first-run', 'about:blank']);
const ws = await new Promise((ok, no) => { let b = ''; ch.stderr.on('data', d => { b += d; const m = b.match(/ws:\/\/\S+/); if (m) ok(m[0]); }); setTimeout(() => no('크롬이 뜨지 않음'), 15000); });
const s = new WebSocket(ws); await new Promise(r => s.onopen = r); let id = 0, bad = 0; const wait = new Map(), errors = [], asked = [];
s.onmessage = e => { const m = JSON.parse(e.data); if (m.id) return wait.get(m.id)(m); if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description); if (m.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(m.params.type)) errors.push(m.params.args.map(a => a.value).join(' ')); if (m.method === 'Network.requestWillBeSent') asked.push(m.params.request.url); if (m.method === 'Network.loadingFailed') errors.push('못 받은 파일'); };
const cmd = (method, params = {}, sessionId) => new Promise(r => { wait.set(++id, r); s.send(JSON.stringify({ id, method, params, sessionId })); });
const { result: { targetId } } = await cmd('Target.createTarget', { url: 'about:blank' }), { result: { sessionId } } = await cmd('Target.attachToTarget', { targetId, flatten: true });
const c = (m, p) => cmd(m, p, sessionId), sleep = t => new Promise(r => setTimeout(r, t));
const js = async x => { const r = (await c('Runtime.evaluate', { expression: x, returnByValue: true, awaitPromise: true })).result; if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description); return r.result.value; };
const ok = (n, v, x = '') => { if (!v) bad++; console.log(v ? '통과' : '실패', n, x); };
const shot = async (n, full) => { const o = { format: 'png' }; if (full) { const h = await js('document.documentElement.scrollHeight'); o.captureBeyondViewport = true; o.clip = { x: 0, y: 0, width: await js('innerWidth'), height: h, scale: 1 }; } fs.writeFileSync(`${out}/${n}.png`, Buffer.from((await c('Page.captureScreenshot', o)).result.data, 'base64')); };
const text = q => js(`document.querySelector('${q}').textContent`), press = (q, t) => js(`[...document.querySelectorAll('${q} button')].find(b=>b.textContent==='${t}').click()`);
await c('Runtime.enable'); await c('Page.enable'); await c('Network.enable');
const size = (width, height) => c('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width < 500 });
await size(1280, 900); await c('Page.navigate', { url: new URL('../index.html', import.meta.url).href }); await sleep(900);
ok('글꼴 세 개', await js("document.fonts.ready.then(()=>[...document.fonts].every(f=>f.status==='loaded'))"));
ok('걷기로 열린다', await js("document.querySelector('#pick [aria-pressed=true]').textContent") === '걷기');
ok('구간 열 개, 방법 세 개', await js("document.querySelectorAll('#pick button').length*10+document.querySelectorAll('#how button').length") === 103);
await shot('w1280_첫화면');
for (const [k, n] of [['base', '보정 전'], ['rep', '연속성+가속도'], ['off', '끝까지 듣고']]) {
  await press('#how', n);
  ok(`${n}: 화면의 오차와 끌려간 수가 자료에서 다시 센 값과 같다`, await js(`(()=>{const q=DATA.segments[seg],m=q.est.${k}.reduce((a,v,i)=>a+Math.abs(v-q.ref[i]),0)/q.n,d=q.est.${k}.filter((v,i)=>q.state[i]===2&&Math.abs(v-q.ref[i])>10&&[.5,1,2].some(z=>{const b=z*q.move[i];return b>=40&&b<=200&&Math.abs(v-b)<=5})).length,t=document.querySelector('#score').textContent;const [a,b]=t.match(/[\\d.]+/g).map(Number);return Math.abs(a-m)<.11&&Math.abs(b-d)<=1})()`), await text('#score'));
  await shot(`걷기_${k}`);
}
const px = (x, y) => js(`[...document.querySelector('#map').getContext('2d').getImageData(${x},${y},1,1).data].join()`);
await press('#how', '보정 전'); const r = await js("(()=>{const b=document.querySelector('#map').getBoundingClientRect();return [b.x,b.y]})()");
await c('Input.dispatchMouseEvent', { type: 'mouseMoved', x: r[0] + 600, y: r[1] + 100 }); await sleep(80); ok('짚으면 그 8초를 보여 준다', await js("cur===Math.floor((600-box.L)/box.cw)&&document.querySelector('#oneh').textContent.startsWith(clock(cur*2))"), await text('#read'));
ok('방법별 답과 정답이 자료와 같다', await js("JSON.stringify([...document.querySelectorAll('#ans b')].map(b=>+b.textContent))===JSON.stringify([DATA.segments[seg].ref[cur],...HOW.map(h=>DATA.segments[seg].est[h[0]][cur])].map(Math.round))"), await text('#ans'));
await js("document.querySelector('#next').click()"); ok('다음 끌려간 순간으로 간다', await js("DATA.segments[seg].drag[how][cur]===1") && /끌려갔습니다/.test(await text('#read')), await text('#read')); await js("document.querySelector('#one').scrollIntoView()"); await shot('한창'); await js('scrollTo(0,0)');
await js("document.querySelector('#map').focus()"); const b4 = await text('#oneh'); await c('Input.dispatchKeyEvent', { type: 'keyDown', key: 'ArrowRight' }); await sleep(80); ok('화살표로 옮긴다', b4 !== await text('#oneh'));
for (const n of await js("DATA.segments.map(s=>s.name)")) { await press('#pick', n); ok(`구간 ${n}`, (await text('#why')).includes('참가자 S') && await px(300, 150) !== '0,0,0,0', await text('#score')); await shot('구간_' + n); await js("document.querySelector('#one').scrollIntoView()"); await shot('창_' + n); await js('scrollTo(0,0)'); if (n === '자전거') { await press('#how', '연속성+가속도'); await shot('자전거_보정후'); await press('#how', '보정 전'); } }
await press('#pick', '걷기');
ok('보류는 보정 전에는 안 보인다', await js("document.querySelector('#hold').hidden")); await press('#how', '연속성+가속도'); await press('#hold', '20%');
ok('보류한 뒤의 숫자가 다시 센 값과 같다', await js("(()=>{const s=DATA.segments[seg],i=s.level.map((v,i)=>i).filter(i=>s.level[i]>=2),m=i.reduce((a,j)=>a+Math.abs(s.est.rep[j]-s.ref[j]),0)/i.length,[a,,c]=document.querySelector('#score').textContent.match(/[\\d.]+/g).map(Number);return Math.abs(a-m)<.06&&c===s.n-i.length})()"), await text('#score')); await js("document.activeElement.blur()"); await shot('보류20'); await js("document.querySelector('#curve').scrollIntoView()"); await shot('곡선'); await js('scrollTo(0,0)');
let all = 0; for (const n of await js("DATA.segments.map(s=>s.name)")) { await press('#pick', n); await press('#hold', '50%'); if (/NaN|undefined/.test(await text('#score'))) all++; } ok('50%를 보류해도 빈 값이 없다', !all); await press('#hold', '안 함'); await press('#how', '보정 전'); await press('#pick', '걷기');
ok('요약 그래프의 줄 수', await js("document.querySelectorAll('#sum svg g').length") === 30); ok('빈 값이나 NaN이 글에 없다', !/NaN|undefined|null/.test(await js("document.body.innerText")));
await js("document.querySelectorAll('details').forEach(d=>d.open=true)");
for (const w of [360, 720, 1280]) {
  await size(w, 900); await sleep(300); ok(`${w}px 가로 넘침 없음`, await js('document.documentElement.scrollWidth<=innerWidth'));
  ok(`${w}px 누르는 곳 44px 이상`, await js("[...document.querySelectorAll('button,summary')].filter(b=>b.offsetParent).every(b=>b.getBoundingClientRect().height>=44)")); await js('scrollTo(0,0)'); await shot(`w${w}`, true);
}
// 처음 보는 사람의 점검: 키보드만, 아주 좁은 폭, 큰 글자, 느린 기기, 그림 밖을 짚기
await size(320, 700); await sleep(200); ok('320px 가로 넘침 없음', await js('document.documentElement.scrollWidth<=innerWidth'));
ok('표가 잘리면 옆으로 밀 수 있다', await js("[...document.querySelectorAll('.scroll')].every(e=>e.tabIndex===0&&getComputedStyle(e).overflowX==='auto')"));
ok('스펙트럼 글자끼리 겹치지 않음', await js("(()=>{const b=[...document.querySelectorAll('#spec text')].map(t=>t.getBoundingClientRect());return b.every((p,i)=>b.every((q,j)=>i===j||p.right<=q.left||q.right<=p.left||p.bottom<=q.top+4||q.bottom<=p.top+4))})()"));
await size(1280, 900); await sleep(200); await js("document.querySelector('#map').focus()"); const key = async k => { await c('Input.dispatchKeyEvent', { type: 'keyDown', key: k }); await sleep(60); };
await key('End'); ok('End 키로 끝까지', await js('cur===S[seg].n-1')); await key('ArrowRight'); ok('끝에서 넘치지 않는다', await js('cur===S[seg].n-1')); await key('Home'); await key('PageDown'); ok('Home, PageDown', await js('cur===10'));
await js("(()=>{const m=document.querySelector('#map'),r=m.getBoundingClientRect();for(const x of [-500,r.left,r.right+500])m.dispatchEvent(new PointerEvent('pointermove',{clientX:x,clientY:r.top+50}))})()"); await sleep(60); ok('그림 밖을 짚어도 그대로', await js('cur>=0&&cur<S[seg].n'));
await press('#pick', '걷기'); await press('#how', '연속성+가속도'); await press('#hold', '50%'); ok('보류한 창은 끌려간 순간에서 뺀다', await js("document.querySelector('#next').disabled===!S[seg].drag.rep.some((v,i)=>v&&!held(i))")); await press('#hold', '안 함'); await press('#how', '보정 전');
await c('Emulation.setCPUThrottlingRate', { rate: 6 }); const slow = await js("(()=>{const t=performance.now();for(let i=0;i<10;i++){cur=i*10;draw();read()}return (performance.now()-t)/10})()"); await c('Emulation.setCPUThrottlingRate', { rate: 1 }); ok('6배 느린 기기에서 한 번 그리기 100ms 아래', slow < 100, slow.toFixed(0) + 'ms');
ok('이름 없는 단추나 링크가 없다', await js("[...document.querySelectorAll('button,a')].every(e=>e.textContent.trim())")); ok('다른 자료에서 나아지지 않은 것을 첫 화면에 적었다', await js("document.querySelector('#warn').getBoundingClientRect().bottom+scrollY<900&&/45\\.6.*45\\.6/.test(document.querySelector('#warn').textContent)"));
ok('빠진 글자 없음', await js(`(()=>{const g=document.createElement('canvas').getContext('2d'),t=new Set(document.body.innerText.replace(/\\s/g,''));return [...t].filter(x=>!document.fonts.check('16px Body',x)).join('')})()`) === '');
ok('인터넷에 묻지 않는다', asked.every(u => /^(file|data|blob|about):/.test(u))); ok('오류 없음', !errors.length, errors.join('\n'));
console.log('캡처', out); s.close(); ch.kill(); setTimeout(() => { fs.rmSync(`${tmp}/prof`, { recursive: true, force: true }); process.exit(bad ? 1 : 0); }, 500);
