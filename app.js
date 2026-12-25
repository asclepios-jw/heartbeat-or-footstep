'use strict';
const $ = q => document.querySelector(q), S = DATA.segments, U = DATA.summary, LO = 30, HI = 241.875;
const HOW = [['base', '보정 전'], ['track', '연속성만'], ['sub_track', '연속성+가속도']];
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
let seg = Math.max(0, S.findIndex(s => s.name === '걷기')), how = 'base', cur = null;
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
// 규칙대로 고른 구간에서 본 것. 구간이 바뀌면 다시 확인해야 한다
const NOTE = { '걷기': '이 사람은 보정해도 풀리지 않습니다. 추정값이 걸음(1분에 110쯤)이 아니라 그 절반인 팔 흔들기 박자(55쯤)에 붙어 있는데, 가속도에서는 그 박자가 약해 빼도 맥파 쪽 봉우리가 남습니다.', '자전거': '여기서는 가속도를 쓴 쪽이 더 나쁩니다. 처음 1분 40초쯤 낮은 값에 붙어 빠져나오지 못합니다.' };
const clock = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
let box = null;
function draw() {
  const cv = $('#map'), W = cv.parentElement.clientWidth, small = W < 560, ph = small ? 210 : 240, gap = 40, L = 44, top = 30, H = top + ph + gap + ph + 34, d = devicePixelRatio || 1;
  cv.width = W * d; cv.height = H * d; cv.style.height = H + 'px';
  const g = cv.getContext('2d'); g.scale(d, d); g.clearRect(0, 0, W, H);
  const s = S[seg], w = W - L, cw = w / s.n, x = i => L + (i + .5) * cw, T = [top, top + ph + gap], y = (v, p) => T[p] + ph - (v - LO) / (HI - LO) * ph;
  box = { L, cw, n: s.n };
  const ink = css('--ink'), soft = css('--soft'), drag = css('--drag'), est = s.est[how], pulled = s.drag[how];
  g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high';
  g.drawImage(image(seg, how === 'sub_track' ? 'clean' : 'ppg'), L, T[0], w, ph); g.drawImage(image(seg, 'acc'), L, T[1], w, ph);
  // 끌려간 때와 겹친 때: 두 그림 사이의 띠와 세로 음영
  const run = (hit, paint) => { for (let i = 0, j; i < s.n; i = j + 1) { for (j = i; j < s.n && hit(j); j++); if (j > i) paint(L + i * cw, (j - i) * cw); } };
  run(i => pulled[i], (X, B) => { g.fillStyle = drag; g.globalAlpha = .13; g.fillRect(X, T[0], B, ph); g.fillRect(X, T[1], B, ph); g.globalAlpha = 1; g.fillRect(X, T[0] + ph + 1, B, 8); });
  run(i => s.state[i] === 1, (X, B) => { g.fillStyle = '#8b998e'; g.fillRect(X, T[0] + ph + 1, B, 8); });
  g.font = `500 ${small ? 15 : 16}px Body,system-ui,sans-serif`; g.textBaseline = 'alphabetic'; g.fillStyle = ink; g.textAlign = 'left';
  g.fillText(how === 'sub_track' ? '맥파에서 가속도를 뺀 주파수 지도' : '손목 맥파의 주파수 지도', L, 20); g.fillText('손목 가속도의 주파수 지도', L, T[1] - 9);
  g.font = '400 14px Body,system-ui,sans-serif'; g.fillStyle = soft; g.textAlign = 'right'; g.textBaseline = 'middle';
  for (const p of [0, 1]) for (const v of [60, 120, 180]) { g.fillText(v, L - 8, y(v, p)); g.strokeStyle = ink; g.globalAlpha = .14; g.lineWidth = 1; g.beginPath(); g.moveTo(L, y(v, p)); g.lineTo(W, y(v, p)); g.stroke(); g.globalAlpha = 1; }
  g.textBaseline = 'alphabetic'; g.fillText('1분에', W, 20); g.textAlign = 'center';
  for (let t = 0; t < s.n * 2; t += 60) { g.textAlign = t ? 'center' : 'left'; g.fillText(t / 60 + '분', L + t / 2 * cw, H - 8); }
  // 정답
  const path = () => { g.beginPath(); s.ref.forEach((v, i) => g[i ? 'lineTo' : 'moveTo'](x(i), y(v, 0))); g.stroke(); };
  g.lineJoin = 'round'; g.strokeStyle = '#fff'; g.lineWidth = 6; path(); g.strokeStyle = ink; g.lineWidth = 2.5; path();
  const r = small ? 2.5 : 4;
  est.forEach((v, i) => {
    for (const p of pulled[i] ? [0, 1] : [0]) {
      g.beginPath(); const X = x(i), Y = y(v, p), q = r + 1;
      if (pulled[i]) { g.moveTo(X, Y - q); g.lineTo(X + q, Y); g.lineTo(X, Y + q); g.lineTo(X - q, Y); g.closePath(); g.fillStyle = drag; } else { g.arc(X, Y, r, 0, 7); g.fillStyle = css('--est'); }
      g.strokeStyle = '#fff'; g.lineWidth = small ? 1 : 1.5; g.stroke(); g.fill();
    }
  });
  if (cur !== null) { g.strokeStyle = ink; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x(cur), T[0]); g.lineTo(x(cur), T[1] + ph); g.stroke(); }
}
function read() {
  const s = S[seg]; if (cur === null) { $('#read').textContent = '그림을 짚으면 그때의 값을 읽어 드립니다.'; return; }
  const e = s.est[how][cur], R = s.ref[cur], n = v => Math.round(v);
  const say = s.drag[how][cur] ? '추정값이 움직임 박자로 끌려갔습니다.' : s.state[cur] === 0 ? '뚜렷한 움직임 박자가 없습니다.' : s.state[cur] === 1 ? '심박과 움직임 박자가 겹쳐 끌려갔는지 판정하지 않았습니다.' : Math.abs(e - R) <= 10 ? '정답과 10 이내입니다.' : '틀렸지만 움직임 박자와는 다른 값입니다.';
  $('#read').textContent = `${clock(cur * 2)}부터 8초: 정답 ${n(R)}, 추정 ${n(e)}${s.state[cur] ? `, 움직임 ${n(s.move[cur])}` : ''}(1분에). ${say}`;
}
function show() {
  const s = S[seg], can = s.state.filter(v => v === 2).length, k = s.drag[how].reduce((a, b) => a + b, 0);
  document.querySelectorAll('#pick button').forEach((b, i) => b.setAttribute('aria-pressed', i === seg)); document.querySelectorAll('#how button').forEach(b => b.setAttribute('aria-pressed', b.dataset.k === how));
  $('#score').innerHTML = `평균 오차 <b>${s.mae[how].toFixed(1)}</b> bpm, 끌려간 창 <b>${k}</b>개`;
  const min = Math.floor(s.n * 2 / 60), sec = s.n * 2 % 60, len = `${min}분${sec ? ' ' + sec + '초' : ''}`;
  $('#why').textContent = (s.why === 'median' ? `참가자 ${s.who}의 ${s.name} 중 ${len}입니다. 이 활동에서 보정 전 오차가 15명 가운데쯤인 사람을 고르고, 그 안에서 그 사람의 평균 오차에 가장 가까운 구간을 골랐습니다.`
    : `참가자 ${s.who}의 ${len}입니다. 전체 기록에서 연속성+가속도 보정이 보정 전보다 가장 많이 ${s.why === 'best' ? '좋아진' : '나빠진'} 구간이라 대표값이 아닙니다.`)
    + ` 창 ${s.n}개 가운데 끌려갔는지 판정할 수 있는 것은 ${can}개입니다.` + (NOTE[s.name] ? ' ' + NOTE[s.name] : '');
  $('#map').setAttribute('aria-label', `${s.name}: 위는 맥파, 아래는 가속도의 주파수 지도. 평균 오차 ${s.mae[how].toFixed(1)}bpm, 끌려간 창 ${k}개. 왼쪽과 오른쪽 화살표로 값을 읽을 수 있습니다.`);
  draw(); read();
}
S.forEach((s, i) => { const b = document.createElement('button'); b.textContent = s.name; b.onclick = () => { seg = i; cur = null; show(); }; $('#pick').append(b); });
HOW.forEach(([k, n]) => { const b = document.createElement('button'); b.textContent = n; b.dataset.k = k; b.onclick = () => { how = k; show(); }; $('#how').append(b); });
const at = e => { const i = Math.floor((e.clientX - $('#map').getBoundingClientRect().left - box.L) / box.cw); cur = i >= 0 && i < box.n ? i : cur; draw(); read(); };
$('#map').addEventListener('pointermove', at); $('#map').addEventListener('pointerdown', at);
$('#map').addEventListener('keydown', e => { const k = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (!k) return; e.preventDefault(); cur = cur === null ? 0 : Math.min(S[seg].n - 1, Math.max(0, cur + k)); draw(); read(); });
addEventListener('resize', () => { draw(); summary(); });

const M = HOW;
const mark = (i, x, y) => i === 0 ? `<circle cx="${x}" cy="${y}" r="5" fill="#e6eee5" stroke="#14251c" stroke-width="2"/>` : i === 1 ? `<path d="M${x} ${y - 7}L${x + 7} ${y + 5}H${x - 7}Z" fill="#96590a" stroke="#e6eee5"/>` : `<rect x="${x - 5.5}" y="${y - 5.5}" width="11" height="11" fill="#2457d6" stroke="#e6eee5"/>`;
// 활동별 오차: 점은 사람 평균의 평균, 선은 95% 구간
function summary() {
  const el = $('#sum'); if (!el) return;
  const rows = [{ name: '전체', ...U.mae }, ...U.activity.slice(1), U.activity[0]], W = el.clientWidth, small = W < 560, L = small ? 0 : 120, rh = small ? 82 : 58, top = 34, H = top + rows.length * rh + 26;
  const max = Math.ceil(Math.max(...rows.flatMap(r => M.map(m => r[m[0]].hi))) / 10) * 10, x = v => L + 6 + v / max * (W - L - 18);
  let o = '';
  for (let v = 0; v <= max; v += small ? 20 : 10) o += `<path d="M${x(v)} ${top - 8}V${H - 22}" stroke="#b3c2b4"/><text class="t" x="${x(v)}" y="${H - 2}" text-anchor="${v ? v === max ? 'end' : 'middle' : 'start'}">${v}${v === max ? ' bpm' : ''}</text>`;
  rows.forEach((r, j) => {
    const y0 = top + j * rh + (small ? 24 : 0); o += `<text x="0" y="${small ? y0 - 6 : y0 + 24}" font-weight="${j ? 400 : 700}" style="font-weight:${j ? 400 : 700}">${r.name}</text>`;
    M.forEach((m, i) => { const v = r[m[0]], y = y0 + 6 + i * 15; o += `<g><title>${r.name}, ${m[1]}: ${v.mean.toFixed(1)}bpm (95% 구간 ${v.lo.toFixed(1)}-${v.hi.toFixed(1)})</title><rect x="${L}" y="${y - 7}" width="${W - L}" height="15" fill="transparent"/><path d="M${x(v.lo)} ${y}H${x(v.hi)}" stroke="${['#14251c', '#96590a', '#2457d6'][i]}" stroke-width="2"/>${mark(i, x(v.mean), y)}</g>`; });
  });
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="활동별 평균 절대 오차. 값은 아래 표에 있습니다.">${o}</svg>`;
}
const f1 = v => v.toFixed(1), ci = v => `${f1(v.mean)} (${f1(v.lo)}~${f1(v.hi)})`, sg = v => (+v.toFixed(1) > 0 ? '+' : +v.toFixed(1) < 0 ? '−' : '') + Math.abs(v).toFixed(1), sci = v => `${sg(v.mean)} (${sg(v.lo)} ~ ${sg(v.hi)})`;
const table = (cap, head, rows) => `<div class="scroll" tabindex="0" role="region" aria-label="${cap}"><table><thead><tr>${head.map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((v, i) => i ? `<td>${v}</td>` : `<th scope="row">${v}</th>`).join('')}</tr>`).join('')}</tbody></table></div>`;
function words() {
  const u = U.mae, d = U.drag, [c1, c2, c3, c4] = U.compare, act = U.activity, get = n => act.find(a => a.name === n), P = U.subjects, up = (v, ref) => v > ref ? `<span class="up">${f1(v)} ↑</span>` : f1(v);
  const worse = P.filter((_, i) => u.sub_track.per_subject[i] > u.track.per_subject[i]), all = P.filter((_, i) => u.sub_track.per_subject[i] > u.base.per_subject[i]);
  const st = get('계단'), cy = get('자전거'), so = get('테이블 축구'), si = get('앉기'), n = a => a.diff['sub_track-base'].worse.length, p = v => v < .001 ? '0.001 미만' : v.toFixed(3);
  $('#text').innerHTML = `
<h2>평균 오차는 ${f1(u.base.mean)}에서 ${f1(u.sub_track.mean)}로 줄었습니다</h2>
<p>${U.people}명의 창 ${U.windows.toLocaleString('ko')}개에서 잰 평균 절대 오차(bpm)입니다. 앞뒤 값이 이어지게만 해도 ${f1(u.track.mean)}까지 줄고, 가속도를 함께 쓰면 거기서 ${f1(-c3.mean)} 더 줄었습니다. 가속도의 몫만 따로 본 이 차이의 95% 구간은 ${f1(-c3.hi)}~${f1(-c3.lo)}입니다.</p>
<ul class="key">${M.map((m, i) => `<li><svg width="18" height="16">${mark(i, 9, 8)}</svg>${m[1]}</li>`).join('')}</ul>
<div id="sum"></div>
<p class="lead">점은 사람마다 낸 평균을 다시 평균한 값, 가로선은 사람을 단위로 다시 뽑아 구한 95% 구간입니다. 왼쪽일수록 정확합니다.</p>
<details><summary>활동별 숫자 보기</summary>${table('활동별 오차와 끌려감', ['활동', '보정 전', '연속성만', '연속성+가속도', '보정 전 대비 차이', '나빠진 사람', '끌려감 전', '끌려감 후'], act.slice(1).concat(act[0]).map(a => [a.name, f1(a.base.mean), up(a.track.mean, a.base.mean), up(a.sub_track.mean, a.base.mean), sci(a.diff['sub_track-base']), `${n(a)}/${a.base.n}명`, f1(a.drag.base.mean) + '%', f1(a.drag.sub_track.mean) + '%']))}<p>↑는 보정 전보다 커진 값입니다.</p></details>
<details><summary>사람별 숫자 보기</summary>${table('사람별 오차', ['참가자', '보정 전', '연속성만', '연속성+가속도', '끌려감 전', '끌려감 후'], P.map((s, i) => [s, f1(u.base.per_subject[i]), up(u.track.per_subject[i], u.base.per_subject[i]), up(u.sub_track.per_subject[i], u.base.per_subject[i]), f1(d.base.per_subject[i]) + '%', f1(d.sub_track.per_subject[i]) + '%']))}</details>
<h2>끌려감은 ${f1(d.base.rate.mean)}%에서 ${f1(d.sub_track.rate.mean)}%로 줄었습니다</h2>
<p>움직임에 뚜렷한 박자가 있고 심박과 겹치지 않는 창에서 센 비율입니다. 다만 그 값이 모두 움직임 때문이라고 할 수는 없습니다. 움직임 기록의 순서를 돌려 짝을 어긋나게 해도 ${f1(d.base.chance.mean)}%가 같은 조건에 걸렸고, 실제로는 그보다 ${f1(d.base.excess.mean)}%포인트(${f1(d.base.excess.lo)}~${f1(d.base.excess.hi)}) 많았습니다. 걸음 박자는 몇 분씩 일정해서 순서를 돌려도 진짜 끌려감이 일부 남으므로, 이 차이는 적게 잡은 값입니다.</p>
<p>보정 전에 끌려갔던 창 가운데 ${f1(U.fate.sub_track.correct.mean)}%는 정답에서 10bpm 안으로 돌아왔습니다. ${f1(U.fate.sub_track.still.mean)}%는 여전히 끌려가 있었고, ${f1(U.fate.sub_track.other_wrong.mean)}%는 다른 틀린 값으로 옮겨 갔습니다. 연속성만 썼을 때 끌려감은 ${f1(d.track.rate.mean)}%로 거의 그대로였습니다.</p>
<h2>나아지지 않은 곳</h2>
<p>계단에서는 보정한 뒤에도 평균 ${f1(st.sub_track.mean)}bpm이 틀렸고, ${st.base.n}명 중 ${n(st)}명은 보정 전보다 나빠졌습니다. 연속성만 쓰면 오히려 ${f1(st.track.mean)}로 커졌습니다. 자전거에서도 ${cy.base.n}명 중 ${n(cy)}명이 나빠졌습니다. 테이블 축구에서는 오차는 줄었지만 끌려감이 ${f1(so.drag.base.mean)}%에서 ${f1(so.drag.sub_track.mean)}%로 늘었습니다. 앉아 있을 때는 줄일 오차가 거의 없어 ${f1(si.base.mean)}에서 ${f1(si.sub_track.mean)}로 비슷합니다.</p>
<p>사람별 전체 평균은 ${all.length ? all.join(', ') + '를 빼고 모두' : U.people + '명 모두'} 보정 전보다 줄었습니다. 그러나 ${worse.join(', ')}은 가속도를 쓰지 않고 연속성만 썼을 때가 더 나았습니다. 맞던 창이 보정 뒤 틀리게 된 경우도 전체 창의 ${f1(BROKEN)}%입니다.</p>
<h2>어떻게 쟀나요</h2>
<p>8초 길이의 창을 2초씩 옮기며 심박을 하나씩 추정했습니다. 정답은 자료에 들어 있는, 심전도로 구한 심박입니다. 창, 방법, 끌려감의 정의, 비교할 것을 결과를 보기 전에 정해 두었습니다.</p>
<h3>보정 전</h3><p>창마다 맥파의 주파수에서 가장 센 봉우리를 심박으로 봅니다(1분에 40~200).</p>
<h3>연속성만</h3><p>심박이 2초 만에 크게 뛰지 않는다고 보고, 지난 창들과 이어지는 봉우리를 고릅니다. 뒤의 창은 보지 않습니다.</p>
<h3>연속성+가속도</h3><p>맥파의 주파수에서 가속도의 주파수를 뺀 다음 같은 방법으로 잇습니다. 빼는 세기와 잇는 세기는 한 사람을 빼고 나머지 14명으로 고른 뒤, 빼 둔 사람에게 적용했습니다. 빼는 세기는 미리 정한 범위의 가장 큰 값이 골라져, 더 세게 빼면 나아질 여지는 남아 있습니다.</p>
<h3>끌려감</h3><p>추정값이 움직임 박자의 절반, 같은 값, 두 배 중 하나와 5bpm 이내이면서 정답과는 10bpm 넘게 다른 경우입니다. 정답이 그 박자들과 10bpm 이내로 겹치면 착각인지 맞은 것인지 가릴 수 없어 빼고 셌습니다. 그런 창이 전체의 ${f1(U.parts['박자 있음, 겹침'].share.mean)}%입니다.</p>
<details><summary>미리 정한 비교 네 가지</summary>${table('미리 정한 비교', ['비교', '오차의 차이(95% 구간)', '보정한 p값'], [['연속성만 − 보정 전', c1], ['가속도만 − 보정 전', c2], ['연속성+가속도 − 연속성만', c3], ['연속성+적응 필터 − 연속성만', c4]].map(([a, c]) => [a, sci(c), p(c.p_holm)]))}<p>적응 필터는 가속도를 쓰는 다른 방법입니다. 연속성과 함께 썼을 때 평균 오차는 ${f1(u.nlms_track.mean)}이었습니다. p값은 사람별 차이의 부호를 바꿔 보는 검정에 홀름 보정을 했습니다.</p></details>
<h3>자료를 만든 논문과 나란히 놓으면</h3><p>같은 자료, 같은 창 수, 같은 정답, 사람을 하나씩 빼는 방식으로 잰 <a href="https://doi.org/10.3390/s19143079">Reiss 등(2019)</a>의 값은 규칙 기반 방법이 11.06, 신경망이 7.65입니다. 이 페이지의 ${u.sub_track.mean.toFixed(2)}은 그 사이에 있습니다. 두 방법의 차이를 검정한 것은 아닙니다.</p>
<h2>주의할 점</h2>
<p>이 페이지는 신호처리 실험의 결과이며 진단이나 건강 관리에 쓸 수 없습니다. 평균 오차 ${f1(u.sub_track.mean)}bpm은 실제로 쓰기에는 큽니다. 한 기종(Empatica E4)을 찬 ${U.people}명의 기록이라 다른 시계나 다른 사람에게 그대로 들어맞는다고 할 수 없고, 시판 시계의 정확도를 잰 것도 아닙니다.</p>
<footer>자료: Reiss, Indlekofer, Schmidt(2019), <a href="https://doi.org/10.24432/C53890">PPG-DaLiA</a>, UCI Machine Learning Repository, CC BY 4.0. 위 그림은 그 가운데 일부 구간을 주파수로 바꾸고 줄인 것입니다. 참가자는 자료의 번호로만 적었습니다. <a href="LICENSES.txt">이용 조건</a></footer>`;
}
const BROKEN = U.broken.sub_track.mean;
words(); summary(); show(); document.fonts.ready.then(() => { draw(); summary(); });
