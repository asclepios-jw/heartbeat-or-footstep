'use strict';
const $ = q => document.querySelector(q), S = DATA.segments, U = DATA.summary, LO = 30, HI = 241.875;
const HOW = [['base', '보정 전'], ['rep', '연속성+가속도'], ['off', '끝까지 듣고']], M = [HOW[0], ['track', '연속성만'], HOW[1]];  // 지도의 방법, 요약 그래프의 방법
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
let seg = Math.max(0, S.findIndex(s => s.name === '걷기')), how = 'base', cur = null, hold = 0;
const held = i => how === 'rep' && S[seg].level[i] < hold;  // 보류 단계 0-5는 0-50%
const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const memo = new Map();
// 주파수 지도 하나를 작은 그림으로 만든다. 가로는 창, 세로는 주파수
function image(i, kind) {
  const id = i + kind; if (memo.has(id)) return memo.get(id);
  const s = S[i], b = bytes(s[kind]), c = document.createElement('canvas'); c.width = s.n; c.height = s.bins;
  const g = c.getContext('2d'), m = g.createImageData(s.n, s.bins), lo = hex(css('--plot')), hi = hex(css(kind === 'acc' ? '--move' : '--pulse'));
  for (let t = 0; t < s.n; t++) for (let f = 0; f < s.bins; f++) {
    const v = (b[t * s.bins + f] / 255) ** 1.6 * .92, o = 4 * ((s.bins - 1 - f) * s.n + t);
    for (let k = 0; k < 3; k++) m.data[o + k] = lo[k] + (hi[k] - lo[k]) * v; m.data[o + 3] = 255;
  }
  g.putImageData(m, 0, 0); memo.set(id, c); return c;
}
// 규칙대로 고른 구간에서 본 것. 구간이나 방법이 바뀌면 다시 확인해야 한다
const NOTE = { '걷기': '걸음은 1분에 110쯤인데 보정 전 추정값은 그 절반인 팔 흔들기 박자(55쯤)에 붙어 있습니다. 그 자리까지 빼면 끌려간 창은 크게 줄지만, 지우고 남은 가장자리(60쯤)를 고를 때가 많아 오차가 남습니다. 이 구간에서는 끝까지 듣고 답해도 더 나아지지 않습니다.', '계단': '처음 2분은 걸음 박자가 심박과 거의 같은 1분에 110쯤입니다. 이럴 때 가속도를 빼면 진짜 심박까지 지워집니다.', '가장 나빠진 4분': '앞의 절반은 걷는 중인데 심박과 걸음 박자가 둘 다 1분에 113쯤입니다. 가속도를 빼면서 진짜 심박을 지워, 이때는 보정 전이 더 맞습니다.' };
const clock = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
let box = null;
function draw() {
  const cv = $('#map'), W = cv.parentElement.clientWidth, small = W < 560, ph = small ? 210 : 240, gap = 40, L = 44, top = 30, H = top + ph + gap + ph + 34, d = devicePixelRatio || 1;
  cv.width = W * d; cv.height = H * d; cv.style.height = H + 'px';
  const g = cv.getContext('2d'); g.scale(d, d); g.clearRect(0, 0, W, H);
  const s = S[seg], w = W - L, cw = w / s.n, x = i => L + (i + .5) * cw, T = [top, top + ph + gap], y = (v, p) => T[p] + ph - (v - LO) / (HI - LO) * ph;
  box = { L, cw, n: s.n };
  const ink = css('--ink'), soft = css('--soft'), drag = css('--drag'), est = s.est[how], pulled = s.drag[how].map((v, i) => v && !held(i));
  g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
  g.drawImage(image(seg, how === 'base' ? 'ppg' : 'clean'), L, T[0], w, ph); g.drawImage(image(seg, 'acc'), L, T[1], w, ph);
  // 끌려간 때와 겹친 때: 두 그림 사이의 띠와 세로 음영
  const run = (hit, paint) => { for (let i = 0, j; i < s.n; i = j + 1) { for (j = i; j < s.n && hit(j); j++); if (j > i) paint(L + i * cw, (j - i) * cw); } };
  run(i => pulled[i], (X, B) => { g.fillStyle = drag; g.globalAlpha = .13; g.fillRect(X, T[0], B, ph); g.fillRect(X, T[1], B, ph); g.globalAlpha = 1; g.fillRect(X, T[0] + ph + 1, B, 8); });
  run(i => s.state[i] === 1, (X, B) => { g.fillStyle = '#8b998e'; g.fillRect(X, T[0] + ph + 1, B, 8); });
  g.font = `500 ${small ? 15 : 16}px Body,system-ui,sans-serif`; g.textBaseline = 'alphabetic'; g.fillStyle = ink; g.textAlign = 'left';
  g.fillText(how !== 'base' ? '맥파에서 가속도를 뺀 주파수 지도' : '손목 맥파의 주파수 지도', L, 20); g.fillText('손목 가속도의 주파수 지도', L, T[1] - 9);
  g.font = '400 14px Body,system-ui,sans-serif'; g.fillStyle = soft; g.textAlign = 'right'; g.textBaseline = 'middle';
  for (const p of [0, 1]) for (const v of [60, 120, 180]) { g.fillText(v, L - 8, y(v, p)); g.strokeStyle = ink; g.globalAlpha = .14; g.lineWidth = 1; g.beginPath(); g.moveTo(L, y(v, p)); g.lineTo(W, y(v, p)); g.stroke(); g.globalAlpha = 1; }
  g.textBaseline = 'alphabetic'; g.fillText('1분에', W, 20); g.textAlign = 'center';
  for (let t = 0; t < s.n * 2; t += 60) { g.textAlign = t ? 'center' : 'left'; g.fillText(t / 60 + '분', L + t / 2 * cw, H - 8); }
  // 정답
  const path = () => { g.beginPath(); s.ref.forEach((v, i) => g[i ? 'lineTo' : 'moveTo'](x(i), y(v, 0))); g.stroke(); };
  g.lineJoin = 'round'; g.strokeStyle = '#fff'; g.lineWidth = 6; path(); g.strokeStyle = ink; g.lineWidth = 2.5; path();
  const r = small ? 2.5 : 4;
  est.forEach((v, i) => {
    if (held(i)) { g.beginPath(); g.arc(x(i), y(v, 0), r - .5, 0, 7); g.strokeStyle = soft; g.lineWidth = 1.2; g.stroke(); return; }
    for (const p of pulled[i] ? [0, 1] : [0]) {
      g.beginPath(); const X = x(i), Y = y(v, p), q = r + 1;
      if (pulled[i]) { g.moveTo(X, Y - q); g.lineTo(X + q, Y); g.lineTo(X, Y + q); g.lineTo(X - q, Y); g.closePath(); g.fillStyle = drag; } else { g.arc(X, Y, r, 0, 7); g.fillStyle = css('--est'); }
      g.strokeStyle = '#fff'; g.lineWidth = small ? 1 : 1.5; g.stroke(); g.fill();
    }
  });
  { g.strokeStyle = ink; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x(cur), T[0]); g.lineTo(x(cur), T[1] + ph); g.stroke(); }
}
const mark = (k, x, y) => ({ base: `<circle cx="${x}" cy="${y}" r="5" fill="#e6eee5" stroke="#14251c" stroke-width="2"/>`, track: `<path d="M${x} ${y - 7}L${x + 7} ${y + 5}H${x - 7}Z" fill="#96590a" stroke="#e6eee5"/>`, rep: `<rect x="${x - 5.5}" y="${y - 5.5}" width="11" height="11" fill="#2457d6" stroke="#e6eee5"/>`, off: `<rect x="${x - 5}" y="${y - 5}" width="10" height="10" fill="#e6eee5" stroke="#2457d6" stroke-width="2.5"/>` })[k];
const RANGE = [40, 200], NAME = Object.fromEntries(HOW), bin = i => 30 + i * 1.875;
// 고른 8초의 스펙트럼. 위는 맥파, 아래로 뒤집은 것은 가속도
function spec() {
  const s = S[seg], el = $('#spec'), W = el.clientWidth, h = W < 560 ? 96 : 120, top = 26, mid = top + h, H = mid + h * .7 + 26, x = v => 2 + (v - RANGE[0]) / (RANGE[1] - RANGE[0]) * (W - 4);
  const line = (kind, up) => { const b = bytes(s[kind]); let o = ''; for (let i = 0; i < s.bins; i++) { const v = bin(i); if (v < RANGE[0] - 1 || v > RANGE[1] + 1) continue; o += `${o ? 'L' : 'M'}${x(v).toFixed(1)} ${(mid - up * b[cur * s.bins + i] / 255).toFixed(1)}`; } return o; };
  const area = p => `${p}L${x(RANGE[1])} ${mid}L${x(RANGE[0])} ${mid}Z`, R = s.ref[cur], p0 = line('ppg', h), a = line('acc', -h * .7), now = how === 'base' ? p0 : line('clean', h);
  let o = [60, 90, 120, 150, 180].map(v => `<path d="M${x(v)} ${top}V${H - 22}" stroke="#b3c2b4"/><text x="${x(v)}" y="${H - 4}" text-anchor="middle">${v}</text>`).join('');
  o += `<path d="${area(now)}" fill="#0f6b46" opacity=".3"/><path d="${now}" fill="none" stroke="#0f6b46" stroke-width="2"/>${how !== 'base' ? `<path d="${p0}" fill="none" stroke="#0f6b46" stroke-width="1.2" stroke-dasharray="4 4"/>` : ''}<path d="${area(a)}" fill="#96590a" opacity=".3"/><path d="${a}" fill="none" stroke="#96590a" stroke-width="2"/><path d="M0 ${mid}H${W}" stroke="#14251c"/>`;
  o += `<path d="M${x(R)} ${top}V${mid}" stroke="#14251c" stroke-width="2.5"/>` + HOW.map(([k]) => mark(k, x(s.est[k][cur]), mid)).join('');
  o += `<text x="${W}" y="16" text-anchor="end">위 맥파, 아래 가속도(1분에)</text>`;
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="고른 8초의 주파수별 세기. 정답 ${Math.round(R)}. 값은 아래 목록에 있습니다.">${o}</svg>`;
  $('#oneh').textContent = `${clock(cur * 2)}부터 8초`;
  $('#ans').innerHTML = `<li><svg width="6" height="18"><path d="M3 0V18" stroke="#14251c" stroke-width="2.5"/></svg> 정답 <b>${Math.round(R)}</b></li>` + HOW.map(([k, n]) => `<li${Math.abs(s.est[k][cur] - R) > 10 ? ' class="off"' : ''}><svg width="18" height="16">${mark(k, 9, 8)}</svg> ${n} <b>${Math.round(s.est[k][cur])}</b></li>`).join('');
}
function read() {
  const s = S[seg], e = s.est[how][cur], R = s.ref[cur], m = s.move[cur], b = bytes(s.ppg), top = Math.max(...[...Array(s.bins).keys()].filter(i => Math.abs(bin(i) - R) <= 5).map(i => b[cur * s.bins + i] / 255)) ** 2;
  const beat = [.5, 1, 2].map(k => [k, Math.abs(e - k * m)]).sort((a, b) => a[1] - b[1])[0][0], what = { .5: '의 절반', 1: '', 2: '의 두 배' }[beat];
  let say = s.drag[how][cur] ? `${NAME[how]} 추정값이 움직임 박자 ${Math.round(m)}${what}에 끌려갔습니다.` : Math.abs(e - R) <= 10 ? `${NAME[how]} 추정값은 정답과 10 이내입니다.` : `${NAME[how]} 추정값은 틀렸지만 움직임 박자에 붙은 것은 아닙니다.`;
  if (s.state[cur] === 1) say += ` 심박과 움직임 박자(${Math.round(m)})가 겹쳐 끌려갔는지는 판정하지 않았습니다.`;
  say += top < .5 ? ' 이 8초에는 맥파에서 심박 자리의 봉우리가 흐립니다.' : '';
  if (how === 'rep') say = `맞을 확률을 ${s.conf[cur]}%로 봤습니다${held(cur) ? ' (보류)' : ''}. ` + say;
  $('#read').textContent = say; spec();
  const any = s.drag[how].some((v, i) => v && !held(i)); $('#next').disabled = !any; $('#next').textContent = any ? '다음 끌려간 순간' : '끌려간 순간 없음';
}
const first = () => { const d = S[seg].drag[how].indexOf(1); return d < 0 ? Math.floor(S[seg].n / 2) : d; };
$('#next').onclick = () => { const d = S[seg].drag[how], n = d.length; for (let k = 1; k <= n; k++) if (d[(cur + k) % n] && !held((cur + k) % n)) { cur = (cur + k) % n; break; } draw(); read(); };
function show() {
  const s = S[seg], can = s.state.filter(v => v === 2).length, left = [...s.ref.keys()].filter(i => !held(i)), k = left.filter(i => s.drag[how][i]).length, mae = left.length ? left.reduce((a, i) => a + Math.abs(s.est[how][i] - s.ref[i]), 0) / left.length : null;
  document.querySelectorAll('#pick button').forEach((b, i) => b.setAttribute('aria-pressed', i === seg)); document.querySelectorAll('#how button').forEach(b => b.setAttribute('aria-pressed', b.dataset.k === how));
  document.querySelectorAll('#hold button').forEach((b, i) => b.setAttribute('aria-pressed', i === hold)); $('#hold').hidden = how !== 'rep'; $('#kheld').hidden = how !== 'rep' || !hold;
  const cut = s.n - left.length, note = how === 'rep' && hold ? `, 보류 <b>${cut}</b>개` : '';
  $('#score').innerHTML = mae === null ? `창 ${s.n}개를 모두 보류했습니다` : `평균 오차 <b>${mae.toFixed(1)}</b> bpm, 끌려간 창 <b>${k}</b>개${note}`;
  const min = Math.floor(s.n * 2 / 60), sec = s.n * 2 % 60, len = `${min}분${sec ? ' ' + sec + '초' : ''}`;
  $('#why').textContent = (s.why === 'median' ? `참가자 ${s.who}의 ${s.name} 중 ${len}입니다. 이 활동에서 보정 전 오차가 15명 가운데쯤인 사람을 고르고, 그 안에서 그 사람의 평균 오차에 가장 가까운 구간을 골랐습니다.`
    : `참가자 ${s.who}의 ${len}입니다. 전체 기록에서 연속성+가속도 보정이 보정 전보다 가장 많이 ${s.why === 'best' ? '좋아진' : '나빠진'} 구간이라 대표값이 아닙니다.`)
    + ` 창 ${s.n}개 가운데 끌려갔는지 판정할 수 있는 것은 ${can}개입니다.` + (NOTE[s.name] ? ' ' + NOTE[s.name] : '');
  $('#map').setAttribute('aria-label', `${s.name}: 위는 맥파, 아래는 가속도의 주파수 지도. ${mae === null ? '모두 보류' : `평균 오차 ${mae.toFixed(1)}bpm, 끌려간 창 ${k}개`}. 왼쪽과 오른쪽 화살표로 8초를 골라 아래에서 자세히 볼 수 있습니다.`);
  draw(); read();
}
S.forEach((s, i) => { const b = document.createElement('button'); b.textContent = s.name; b.onclick = () => { seg = i; cur = first(); show(); }; $('#pick').append(b); });
$('#hold').innerHTML = '<span>믿기 어려운 답 보류</span>'; [0, 1, 2, 3, 4, 5].forEach(i => { const b = document.createElement('button'); b.textContent = i ? i * 10 + '%' : '안 함'; b.onclick = () => { hold = i; show(); }; $('#hold').append(b); });
HOW.forEach(([k, n]) => { const b = document.createElement('button'); b.textContent = n; b.dataset.k = k; b.onclick = () => { how = k; show(); }; $('#how').append(b); });
// 짚는 동안에는 화면이 그려질 때마다 한 번만, 다른 8초로 옮겼을 때만 다시 그린다
let wait = 0;
const go = i => { if (i === cur) return; cur = i; if (!wait) wait = requestAnimationFrame(() => { wait = 0; draw(); read(); }); };
const at = e => { const i = Math.floor((e.clientX - $('#map').getBoundingClientRect().left - box.L) / box.cw); if (i >= 0 && i < box.n) go(i); };
$('#map').addEventListener('pointermove', at); $('#map').addEventListener('pointerdown', at);
$('#map').addEventListener('keydown', e => { const n = S[seg].n - 1, k = { ArrowLeft: cur - 1, ArrowRight: cur + 1, PageUp: cur - 10, PageDown: cur + 10, Home: 0, End: n }[e.key]; if (k === undefined) return; e.preventDefault(); go(Math.min(n, Math.max(0, k))); });
addEventListener('resize', () => { draw(); spec(); summary(); curve(); });

// 활동별 오차: 점은 사람 평균의 평균, 선은 95% 구간
function summary() {
  const el = $('#sum'); if (!el) return;
  const rows = [{ name: '전체', ...U.mae }, ...U.activity.slice(1), U.activity[0]], W = el.clientWidth, small = W < 560, L = small ? 0 : 120, rh = small ? 82 : 58, top = 34, H = top + rows.length * rh + 26;
  const max = Math.ceil(Math.max(...rows.flatMap(r => M.map(m => r[m[0]].hi))) / 10) * 10, x = v => L + 6 + v / max * (W - L - 18);
  let o = '';
  for (let v = 0; v <= max; v += small ? 20 : 10) o += `<path d="M${x(v)} ${top - 8}V${H - 22}" stroke="#b3c2b4"/><text class="t" x="${x(v)}" y="${H - 2}" text-anchor="${v ? v === max ? 'end' : 'middle' : 'start'}">${v}${v === max ? ' bpm' : ''}</text>`;
  rows.forEach((r, j) => {
    const y0 = top + j * rh + (small ? 24 : 0); o += `<text x="0" y="${small ? y0 - 6 : y0 + 24}" font-weight="${j ? 400 : 700}" style="font-weight:${j ? 400 : 700}">${r.name}</text>`;
    M.forEach((m, i) => { const v = r[m[0]], y = y0 + 6 + i * 15; o += `<g><title>${r.name}, ${m[1]}: ${v.mean.toFixed(1)}bpm (95% 구간 ${v.lo.toFixed(1)}-${v.hi.toFixed(1)})</title><rect x="${L}" y="${y - 7}" width="${W - L}" height="15" fill="transparent"/><path d="M${x(v.lo)} ${y}H${x(v.hi)}" stroke="${['#14251c', '#96590a', '#2457d6'][i]}" stroke-width="2"/>${mark(m[0], x(v.mean), y)}</g>`; });
  });
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="활동별 평균 절대 오차. 값은 아래 표에 있습니다.">${o}</svg>`;
}
// 보류 비율과 남은 답의 오차
function curve() {
  const el = $('#curve'), W = Math.min(el.clientWidth, 640), C = U.hold.curve, B = U.hold.best, L = 30, top = 30, h = 210, H = top + h + 46, max = 9, x = v => L + v / 50 * (W - L - 12), y = v => top + h - v / max * h, l = f => C.map((q, i) => `${i ? 'L' : 'M'}${x(q.target)} ${y(f(q, i))}`).join('');
  let o = [0, 3, 6, 9].map(v => `<path d="M${L} ${y(v)}H${W - 12}" stroke="#b3c2b4"/><text x="${L - 8}" y="${y(v) + 5}" text-anchor="end">${v}</text>`).join('') + C.map(q => `<text x="${x(q.target)}" y="${top + h + 20}" text-anchor="middle">${q.target}</text>`).join('') + `<text x="${W - 12}" y="${H - 4}" text-anchor="end">보류하려 한 비율(%)</text><text x="${L}" y="${top - 2}">남은 답의 평균 오차(bpm)</text>`;
  o += `<path d="${l(q => q.hi)}${[...C].reverse().map(q => `L${x(q.target)} ${y(q.lo)}`).join('')}Z" fill="#2457d6" opacity=".16"/><path d="M${x(0)} ${y(C[0].mean)}H${x(50)}" stroke="#14251c" stroke-dasharray="2 5" stroke-width="2"/><path d="${l((q, i) => B[i])}" fill="none" stroke="#46584d" stroke-width="2" stroke-dasharray="7 5"/><path d="${l(q => q.mean)}" fill="none" stroke="#2457d6" stroke-width="3"/>` + C.map(q => `<circle cx="${x(q.target)}" cy="${y(q.mean)}" r="4.5" fill="#2457d6"/>`).join('');
  o += `<text x="${x(50)}" y="${y(C[0].mean) - 9}" text-anchor="end">아무 창이나 보류할 때</text><text x="${x(24)}" y="${y(C[2].mean) - 8}" style="font-weight:700">확률이 낮은 창부터</text><text x="${x(1)}" y="${y(1.1)}">정답을 알고 고를 때(한계)</text>`;
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="보류 비율에 따른 남은 답의 평균 오차(bpm): ${C.map(q => `${q.target}% ${q.mean.toFixed(1)}`).join(', ')}">${o}</svg>`;
}
const f1 = v => v.toFixed(1), ci = v => `${f1(v.mean)} (${f1(v.lo)}~${f1(v.hi)})`, sg = v => (+v.toFixed(1) > 0 ? '+' : +v.toFixed(1) < 0 ? '−' : '') + Math.abs(v).toFixed(1), sci = v => `${sg(v.mean)} (${sg(v.lo)} ~ ${sg(v.hi)})`;
const table = (cap, head, rows) => `<div class="scroll" tabindex="0" role="region" aria-label="${cap}"><table><thead><tr>${head.map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((v, i) => i ? `<td>${v}</td>` : `<th scope="row">${v}</th>`).join('')}</tr>`).join('')}</tbody></table></div>`;
function words() {
  const u = U.mae, d = U.drag, act = U.activity, get = n => act.find(a => a.name === n), P = U.subjects, up = (v, ref) => v > ref ? `<span class="up">${f1(v)} ↑</span>` : f1(v);
  const worse = P.filter((_, i) => u.rep.per_subject[i] > u.track.per_subject[i]), all = P.filter((_, i) => u.rep.per_subject[i] > u.base.per_subject[i]);
  const st = get('계단'), wa = get('걷기'), si = get('앉기'), n = a => a.diff.worse.length, g = U.accel, q = U.stairs, C = U.hold.curve, K = C[2], HA = U.hold.activity, Z = U.time, X = U.ext, N = U.nn, H = U.history;
  $('#text').innerHTML = `
<h2>${U.people}명에게서 평균 오차는 ${f1(u.base.mean)}에서 ${f1(u.rep.mean)}로 줄었습니다</h2>
<p>${U.people}명의 창 ${U.windows.toLocaleString('ko')}개에서 잰 평균 절대 오차(bpm)입니다. 앞뒤 값이 이어지게만 해도 ${f1(u.track.mean)}까지 줄고, 가속도를 함께 쓰면 거기서 ${f1(-g.mean)} 더 줄었습니다. 가속도의 몫만 따로 본 이 차이의 95% 구간은 ${f1(-g.hi)}~${f1(-g.lo)}입니다.</p>
<ul class="key">${M.map(m => `<li><svg width="18" height="16">${mark(m[0], 9, 8)}</svg>${m[1]}</li>`).join('')}</ul>
<div id="sum"></div>
<p class="lead">점은 사람마다 낸 평균을 다시 평균한 값, 가로선은 사람을 단위로 다시 뽑아 구한 95% 구간입니다. 왼쪽일수록 정확합니다.</p>
<details><summary>활동별 숫자 보기</summary>${table('활동별 오차와 끌려감', ['활동', '보정 전', '연속성만', '연속성+가속도', '보정 전 대비 차이', '나빠진 사람', '끌려감 전', '끌려감 후'], act.slice(1).concat(act[0]).map(a => [a.name, f1(a.base.mean), up(a.track.mean, a.base.mean), up(a.rep.mean, a.base.mean), sci(a.diff), `${n(a)}/${a.base.n}명`, f1(a.drag.base) + '%', f1(a.drag.rep) + '%']))}<p>↑는 보정 전보다 커진 값입니다.</p></details>
<details><summary>사람별 숫자 보기</summary>${table('사람별 오차', ['참가자', '보정 전', '연속성만', '연속성+가속도', '끌려감 전', '끌려감 후'], P.map((s, i) => [s, f1(u.base.per_subject[i]), up(u.track.per_subject[i], u.base.per_subject[i]), up(u.rep.per_subject[i], u.base.per_subject[i]), f1(d.base.per_subject[i]) + '%', f1(d.rep.per_subject[i]) + '%']))}</details>
<h2 id="outside">처음 보는 자료에서는 통하지 않았습니다</h2>
<p>이 방법을 고치지 않고 그대로, 다른 연구진이 다른 기기로 잰 ${X.n.length}명의 기록 ${X.records}개(<a href="https://doi.org/10.13026/C2PQ1X">Wrist PPG During Exercise</a>)에 한 번 적용했습니다. 평균 오차는 보정 전 ${f1(X.mae.base.mean)}, 연속성+가속도 ${f1(X.mae.v2.mean)}(${f1(X.mae.v2.lo)}~${f1(X.mae.v2.hi)})로 나아지지 않았습니다.</p>
${table('다른 자료에서 잰 오차', ['운동', '기록 수', '보정 전', '연속성+가속도', '끝까지 듣고', '신경망'], Object.entries(X.kind).map(([k, v]) => [k, v.n, f1(v.base), up(v.v2, v.base), up(v.off, v.base), up(N.kind[k], v.base)]))}
<p>자전거에서는 줄었지만 걷기와 달리기에서는 오히려 커졌습니다. 이 자료의 걷기에서는 심박이 걸음 박자나 그 절반과 겹치는 때가 ${Math.round(X.diag['걷기'].overlap_half_or_same)}%로, 위 15명의 걷기(${Math.round(X.home['걷기'].overlap_half_or_same)}%)보다 훨씬 많았습니다. 그 자리를 빼면 심박까지 지워지고, 남은 잡음을 따라가다 돌아오지 못했습니다. 맞을 확률도 걷기에서 평균 ${Math.round(X.diag['걷기'].said)}%라고 했지만 실제로 맞은 것은 ${Math.round(X.diag['걷기'].was)}%뿐이었습니다. 앞뒤의 숫자는 이 15명과 이 기기에서만 맞는 값으로 읽어 주십시오.</p>
<h2>신경망에게 배우게 하면 ${f1(N.mae.mean)}까지 줄지만, 다른 자료에서는 ${f1(N.out.mean)}입니다</h2>
<p>빼는 규칙을 손으로 정하는 대신, 맥파와 가속도의 주파수를 그대로 넣고 매개변수 4만 7천 개짜리 작은 신경망에게 심박 자리를 배우게 했습니다. 같은 ${U.people}명에게서 한 사람씩 빼고 재면 ${f1(N.mae.mean)}(${f1(N.mae.lo)}~${f1(N.mae.hi)})로 규칙보다 ${f1(-N.diff.mean)} 낮고, 계단은 ${f1(st.rep.mean)}에서 ${f1(N.stairs)}로 줄었습니다. ${N.diff.worse.join(', ')}만 나빠졌습니다.</p>
<p>다른 기기의 ${X.n.length}명에게서는 ${f1(N.out.mean)}(${f1(N.out.lo)}~${f1(N.out.hi)})였습니다. 규칙의 ${f1(X.mae.v2.mean)}보다 낮아 보이지만 사람마다 크게 엇갈려 나아졌다고 말할 수 없고, 쓸 만한 정확도도 아닙니다. 배우는 방법도 한 기기에서 배운 것이 다른 기기로 옮겨 가지 않았습니다.</p>
<h2>끌려감은 ${f1(d.base.rate.mean)}%에서 ${f1(d.rep.rate.mean)}%로 줄었습니다</h2>
<p>움직임에 뚜렷한 박자가 있고 심박과 겹치지 않는 창에서 센 비율입니다. 다만 그 값이 모두 움직임 때문이라고 할 수는 없습니다. 움직임 기록의 순서를 돌려 짝을 어긋나게 해도 보정 전 추정의 ${f1(U.chance.chance.mean)}%가 같은 조건에 걸렸고, 실제로는 그보다 ${f1(U.chance.excess.mean)}%포인트(${f1(U.chance.excess.lo)}~${f1(U.chance.excess.hi)}) 많았습니다. 걸음 박자는 몇 분씩 일정해서 순서를 돌려도 진짜 끌려감이 일부 남으므로, 이 차이는 적게 잡은 값입니다.</p>
<p>보정 전에 끌려갔던 창 가운데 ${f1(U.fate.correct.mean)}%는 정답에서 10bpm 안으로 돌아왔습니다. ${f1(U.fate.still.mean)}%는 여전히 끌려가 있었고, ${f1(U.fate.other_wrong.mean)}%는 다른 틀린 값으로 옮겨 갔습니다. 연속성만 썼을 때 끌려감은 ${f1(d.track.rate.mean)}%로 거의 그대로였습니다.</p>
<h2>나아지지 않은 곳</h2>
<p>계단에서는 보정한 뒤에도 평균 ${f1(st.rep.mean)}bpm이 틀렸고, ${st.base.n}명 중 ${n(st)}명은 보정 전보다 나빠졌습니다. 걸음과 심박이 같은 박자라 함께 지워지는 탓이라고 짐작했지만, 그런 창은 계단의 ${f1(q.same)}%뿐이고 오차도 다른 창과 비슷했습니다. 크게 틀린 창(${f1(q.bad)}%) 가운데 더 흔한 것은 맥파에 심박 봉우리가 애초에 흐린 경우(${f1(q.bad_nosignal)}%)였고, 대부분 높아진 심박을 낮게 읽었습니다. 걷기도 ${f1(wa.rep.mean)}bpm으로 남은 오차가 큽니다. 앉아 있을 때는 줄일 오차가 거의 없어 ${f1(si.base.mean)}에서 ${f1(si.rep.mean)}로 비슷합니다.</p>
<p>사람별 전체 평균은 ${all.length ? all.join(', ') + '를 빼고 모두' : U.people + '명 모두'} 보정 전보다 줄었습니다.${worse.length ? ` 그러나 ${worse.join(', ')}은 가속도를 쓰지 않고 연속성만 썼을 때가 더 나았습니다.` : ''} 맞던 창이 보정 뒤 틀리게 된 경우도 전체 창의 ${f1(U.broken.mean)}%입니다.</p>
<h2>모를 때 답하지 않으면 ${f1(K.mean)}까지 줄어듭니다</h2>
<p>연속성+가속도 방법에, 정답 없이 구할 수 있는 단서로 답이 10bpm 안에 들 확률을 매기게 했습니다. 확률이 낮은 창부터 전체의 20%쯤을 보류하면 남은 답의 평균 오차는 ${f1(C[0].mean)}에서 ${f1(K.mean)}(${f1(K.lo)}~${f1(K.hi)})로, 50%쯤을 보류하면 ${f1(C[5].mean)}로 줄었습니다. 위 그림에서 연속성+가속도를 고르면 보류 비율을 바꿔 볼 수 있습니다.</p>
<div id="curve"></div>
<p>쉬운 창만 남기는 것이므로 어려운 활동에서 정확해진 것은 아닙니다. 20%를 목표로 하면 계단은 ${Math.round(HA['계단'][2].held)}%, 테이블 축구는 ${Math.round(HA['테이블 축구'][2].held)}%, 걷기는 ${Math.round(HA['걷기'][2].held)}%가 보류되고 앉기는 ${Math.round(HA['앉기'][2].held)}%만 보류됩니다. 남긴 계단 창의 오차는 여전히 ${f1(HA['계단'][2].mae)}bpm입니다. 문턱은 다른 14명으로 정했기 때문에, 실제로 보류된 비율은 사람에 따라 ${Math.round(K.range[0])}%에서 ${Math.round(K.range[1])}%까지 달랐습니다.</p>
<h2>끝까지 듣고 답하면 ${f1(Z.off.mean)}, 바로 답하면 ${f1(Z.rt.mean)}입니다</h2>
<p>연속성+가속도는 그때까지의 창만 이어서 답합니다. 같은 점수를 쓰되 기록이 끝난 뒤 거꾸로 되짚어 가장 자연스러운 길을 고르면 평균 오차가 ${f1(-Z.off_diff.mean)}(${f1(-Z.off_diff.hi)}~${f1(-Z.off_diff.lo)}) 더 줄고, ${U.people}명 모두 나아졌습니다. 운동을 마친 뒤 기록을 볼 때는 이쪽이 맞습니다. 위 그림의 "끝까지 듣고"가 이 방법입니다.</p>
<p>반대로 차고 있는 동안 바로 답하려면 앞날을 보는 필터도 쓸 수 없습니다. 필터까지 한 방향으로 바꾸면 ${f1(Z.rt_diff.mean)}(${f1(Z.rt_diff.lo)}~${f1(Z.rt_diff.hi)}) 나빠집니다. 여기에 8초를 모아 답하는 늦음이 더해집니다. 창의 끝 순간의 심박과 견주면 오차는 ${f1(Z.late.mean)}입니다.</p>
<h2>어떻게 쟀나요</h2>
<p>8초 길이의 창을 2초씩 옮기며 심박을 하나씩 추정했습니다. 정답은 자료에 들어 있는, 심전도로 구한 심박입니다. 실험마다 무엇을 어떻게 견줄지 결과를 보기 전에 정해 두었습니다.</p>
<h3>보정 전</h3><p>창마다 맥파의 주파수에서 가장 센 봉우리를 심박으로 봅니다(1분에 40~200).</p>
<h3>연속성만</h3><p>심박이 2초 만에 크게 뛰지 않는다고 보고, 지난 창들과 이어지는 봉우리를 고릅니다. 뒤의 창은 보지 않습니다.</p>
<h3>연속성+가속도</h3><p>맥파의 주파수에서 가속도의 주파수를 뺀 다음 같은 방법으로 잇습니다. 걸을 때 팔은 두 걸음에 한 번 흔들려서 맥파에는 걸음의 절반 박자가 섞이는데, 가속도에는 그 박자가 약하게만 보입니다. 그래서 가속도 박자의 절반 자리도 같은 세기로 뺍니다. 빼는 세기와 잇는 세기는 한 사람을 빼고 나머지 14명으로 고른 뒤, 빼 둔 사람에게 적용했습니다.</p>
<h3>보류</h3><p>고른 봉우리가 다른 봉우리보다 얼마나 앞서는지, 그 자리의 맥파가 얼마나 센지, 움직임이 얼마나 큰지 같은 값 11가지로 맞을 확률을 배우게 했습니다(로지스틱 회귀). 이것도 한 사람을 빼고 배운 뒤 빼 둔 사람에게 적용했습니다.</p>
<h3>신경망</h3><p>지금까지의 창 8개를 보고 1분에 40~200 가운데 심박이 있을 자리의 확률을 내놓습니다. 한 사람을 빼고, 11명으로 배우고 3명으로 멈출 때를 정했습니다. 그 확률을 위와 같은 방법으로 이었습니다. 다른 자료에는 12명으로 배운 것을 고치지 않고 썼습니다.</p>
<h3>끌려감</h3><p>추정값이 움직임 박자의 절반, 같은 값, 두 배 중 하나와 5bpm 이내이면서 정답과는 10bpm 넘게 다른 경우입니다. 정답이 그 박자들과 10bpm 이내로 겹치면 착각인지 맞은 것인지 가릴 수 없어 빼고 셌습니다. 그런 창이 전체의 ${f1(U.overlap.mean)}%입니다.</p>
<h3>방법을 고쳐 온 순서</h3><p>같은 ${U.people}명의 결과를 보며 방법을 여러 번 고쳤습니다. 매개변수는 늘 다른 사람들로 골랐지만, 무엇을 고칠지는 이 사람들을 보고 정했으므로 이 숫자는 낙관적입니다. 다른 자료에서 잰 값이 위에 있습니다.</p><ol>${H.map(h => `<li>${h.what}: <b>${h.mae.toFixed(2)}</b> bpm${h.kept ? '' : `. 쓰지 않음, ${h.why}`}</li>`).join('')}</ol>
<h3>자료를 만든 논문과 나란히 놓으면</h3><p>같은 자료, 같은 창 수, 같은 정답, 사람을 하나씩 빼는 방식으로 잰 <a href="https://doi.org/10.3390/s19143079">Reiss 등(2019)</a>의 값은 규칙 기반 방법이 11.06, 신경망이 7.65입니다. 이 페이지의 규칙은 ${u.rep.mean.toFixed(2)}, 작은 신경망은 ${N.mae.mean.toFixed(2)}입니다. 다만 여기서는 같은 사람들을 되풀이해 보며 고쳤고, 논문의 방법과 차이를 검정하지도 않았으므로 더 낫다고 말할 수 없습니다.</p>
<h2>주의할 점</h2>
<p>이 페이지는 신호처리 실험의 결과이며 진단이나 건강 관리에 쓸 수 없습니다. 평균 오차 ${f1(u.rep.mean)}bpm은 실제로 쓰기에는 큽니다. 한 기종(Empatica E4)을 찬 ${U.people}명에게 맞춘 방법이고, 다른 기기의 기록에서는 통하지 않았습니다. 시판 시계의 정확도를 잰 것이 아닙니다.</p>
<footer>자료: Reiss, Indlekofer, Schmidt(2019), <a href="https://doi.org/10.24432/C53890">PPG-DaLiA</a>, UCI Machine Learning Repository, CC BY 4.0. 다른 자료: Jarchi, Casson(2017), <a href="https://doi.org/10.13026/C2PQ1X">Wrist PPG During Exercise</a>, PhysioNet, ODC-By 1.0(요약한 숫자만 실었습니다). 위 그림은 그 가운데 일부 구간을 주파수로 바꾸고 줄인 것입니다. 참가자는 자료의 번호로만 적었습니다. <a href="LICENSES.txt">이용 조건</a></footer>`;
}
cur = first(); $('#warn').innerHTML = `보정하는 방법은 ${U.people}명과 한 기기에 맞춘 것입니다. <a href="#outside">다른 기기로 잰 ${U.ext.n.length}명</a>에게 그대로 적용하면 평균 오차가 보정 전 ${U.ext.mae.base.mean.toFixed(1)}, 보정 뒤 ${U.ext.mae.v2.mean.toFixed(1)}bpm으로 나아지지 않았습니다.`;
words(); summary(); curve(); show(); document.fonts.ready.then(() => { draw(); spec(); summary(); curve(); });
