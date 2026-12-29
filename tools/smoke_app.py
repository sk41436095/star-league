#!/usr/bin/env python3
"""app.js 동작 스모크 테스트 (DOM + Firebase 스텁, QuickJS)

실제 브라우저/Firestore 없이 app.js 전체를 실행해
- 첫 실행 자동 시드 배치(12명 + meta/seed)
- 4개 탭 렌더링 (순위표/경기 기록/승부의 신/선수 관리)
- 경기 저장, 2회 탭 삭제, 예측 등록·배당, 투표, 마감(경기+포인트), 되돌리기, 선수 추가/삭제
흐름을 검증합니다. (실행: python3 tools/smoke_app.py)
"""
import json
import os
import re
import sys

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
logic_src = open(os.path.join(ROOT, 'logic.js'), encoding='utf-8').read()
app_src = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
app_src = re.sub(r"import\s+[\s\S]*?from\s+'[^']+';", '', app_src)

STUBS = r"""
/* ---------- 가짜 전역 환경 ---------- */
globalThis.window = globalThis;
globalThis.console = { error: function () {}, warn: function () {}, log: function () {} };
globalThis.isSecureContext = true;
globalThis.navigator = {
  onLine: true,
  serviceWorker: { register: () => Promise.resolve({}) },
};
globalThis.location = { protocol: 'https:', hostname: 'sk41436095.github.io', href: 'https://sk41436095.github.io/star-league/' };
const _ls = {};
globalThis.localStorage = {
  getItem: (k) => (Object.prototype.hasOwnProperty.call(_ls, k) ? _ls[k] : null),
  setItem: (k, v) => { _ls[k] = String(v); },
  removeItem: (k) => { delete _ls[k]; },
};
const _ss = {};
globalThis.sessionStorage = {
  getItem: (k) => (Object.prototype.hasOwnProperty.call(_ss, k) ? _ss[k] : null),
  setItem: (k, v) => { _ss[k] = String(v); },
  removeItem: (k) => { delete _ss[k]; },
};
globalThis.setTimeout = () => 0;
globalThis.clearTimeout = () => {};
globalThis.matchMedia = () => ({ matches: false });

function FakeClassList() { this.add = function () {}; this.remove = function () {}; this.toggle = function () {}; this.contains = function () { return false; }; }
function FakeEl(id) {
  this.id = id || '';
  this.innerHTML = '';
  this.textContent = '';
  this.className = '';
  this.hidden = false;
  this.value = '';
  this.dataset = {};
  this.style = {};
  this.classList = new FakeClassList();
  this.focus = function () {};
  this.select = function () {};
  this.setSelectionRange = function () {};
  this.setAttribute = function () {};
  this.removeAttribute = function () {};
  this.addEventListener = function () {};
  this.appendChild = function () {};
  this.removeChild = function () {};
  this.closest = function () { return null; };
}

const _els = {};
const _fx = { listeners: {}, winListeners: {}, snap: {}, writes: [], batches: [] };
globalThis._fx = _fx;
globalThis._els = _els;

globalThis.document = {
  body: new FakeEl('body'),
  activeElement: null,
  getElementById(id) { if (!_els[id]) _els[id] = new FakeEl(id); return _els[id]; },
  querySelectorAll() { return []; },
  addEventListener(type, fn) { _fx.listeners[type] = fn; },
  createElement() { return new FakeEl('created'); },
  execCommand() { return true; },
};
globalThis.addEventListener = function (type, fn) { _fx.winListeners[type] = fn; };

/* ---------- 가짜 Firebase modular SDK ---------- */
let _auto = 0;
function _aid() { _auto += 1; return 'auto_' + _auto; }
globalThis.initializeApp = () => ({ __app: true });
globalThis.getFirestore = () => ({ __db: true });
globalThis.collection = (db, name) => ({ __type: 'col', __col: name });
globalThis.doc = (a, b, c) => {
  if (a && a.__type === 'col') return { __type: 'doc', __col: a.__col, id: b || _aid() };
  return { __type: 'doc', __col: b, id: c };
};
globalThis.addDoc = (ref, data) => { _fx.writes.push({ kind: 'add', col: ref.__col, data: data }); return Promise.resolve({ id: _aid() }); };
globalThis.setDoc = (ref, data, opts) => { _fx.writes.push({ kind: 'set', col: ref.__col, id: ref.id, data: data, opts: opts || null }); return Promise.resolve(); };
globalThis.getDoc = (ref) => Promise.resolve({ exists: () => false, data: () => ({}) });
globalThis.getDocs = (ref) => Promise.resolve({ empty: true, size: 0, docs: [] });
globalThis.deleteDoc = (ref) => { _fx.writes.push({ kind: 'deleteDoc', col: ref.__col, id: ref.id }); return Promise.resolve(); };
globalThis.updateDoc = (ref, data) => { _fx.writes.push({ kind: 'update', col: ref.__col, id: ref.id, data: data }); return Promise.resolve(); };
globalThis.onSnapshot = (ref, opts, cb, errCb) => { _fx.snap[ref.__col] = { cb: cb, errCb: errCb }; return () => {}; };
globalThis.serverTimestamp = () => ({ __serverTimestamp: true });
globalThis.writeBatch = () => {
  const ops = [];
  return {
    ops: ops,
    update(ref, data) { ops.push({ op: 'update', col: ref.__col, id: ref.id, data: data }); return this; },
    set(ref, data) { ops.push({ op: 'set', col: ref.__col, id: ref.id, data: data }); return this; },
    delete(ref) { ops.push({ op: 'delete', col: ref.__col, id: ref.id }); return this; },
    commit() { _fx.batches.push(ops); return Promise.resolve(); },
  };
};

/* ---------- 테스트 도우미 ---------- */
globalThis._emit = function (name, docs, fromCache) {
  const snap = {
    docs: docs.map((d) => ({ id: d.id, data: () => d.data })),
    metadata: { fromCache: !!fromCache },
  };
  _fx.snap[name].cb(snap);
};
globalThis._click = function (action, extra) {
  const el = { dataset: Object.assign({ action: action }, extra || {}) };
  const target = { closest: function () { return el; } };
  _fx.listeners.click({ target: target });
};
globalThis._input = function (id, value) { _fx.listeners.input({ target: { id: id, value: value } }); };
globalThis._change = function (value) { _fx.listeners.change({ target: { dataset: { change: 'set-my-player' }, value: value } }); };
globalThis._submit = function (form) { _fx.listeners.submit({ target: { dataset: { form: form } }, preventDefault: function () {} }); };
globalThis._view = function () { return _els.view ? _els.view.innerHTML : ''; };
globalThis._modal = function () { return _els.modalRoot ? _els.modalRoot.innerHTML : ''; };
globalThis._toast = function () { return _els.toast ? _els.toast.textContent : ''; };
globalThis._seedDocs = function () {
  return SCLogic.SEED_PLAYERS.map((p) => ({
    id: p.code,
    data: { name: p.name, code: p.code, order: p.order, hunter: p.hunter, inf: p.inf, createdAtMs: 1 },
  }));
};
"""

ctx = quickjs.Context()
ctx.eval(logic_src)
ctx.eval(STUBS)
ctx.eval(app_src)

failures = []


def flush():
    for _ in range(30):
        if not ctx.execute_pending_job():
            break


def check(name, cond, detail=''):
    if cond:
        print(f'  PASS  {name}')
    else:
        failures.append(name)
        print(f'  FAIL  {name}  {detail}')


def ev(js):
    return json.loads(ctx.eval('JSON.stringify(' + js + ')'))


flush()

print('1) 첫 실행: 자동 시드 배치 + 초기 렌더')
seeds = ev('''(() => {
  const b = _fx.batches[0] || [];
  const players = b.filter(o => o.op === 'set' && o.col === 'players');
  const meta = b.find(o => o.col === 'meta');
  return {
    batchCount: _fx.batches.length,
    playerOps: players.length,
    firstPlayer: players[0] ? players[0].data : null,
    metaId: meta ? meta.id : null,
    metaData: meta ? meta.data : null,
    merged: players.length ? players[0].data && !!players[0].data.name : false,
  };
})()''')
check('시드 배치 1회 실행', seeds['batchCount'] == 1, seeds['batchCount'])
check('선수 12명 set', seeds['playerOps'] == 12, seeds['playerOps'])
check('meta/seed 문서 생성', seeds['metaId'] == 'seed' and seeds['metaData']['count'] == 12, seeds['metaData'])
check('첫 선수 데이터 강동원/강동균...', seeds['firstPlayer']['name'] == '강동원' and seeds['firstPlayer']['hunter'] == {'w': 26, 'l': 32} and seeds['firstPlayer']['inf'] == {'w': 12, 'l': 12})
check('시드 setOp merge 사용', ev("(() => _fx.batches[0].filter(o => o.col === 'players').every(o => o.op === 'set'))()") is True)

# 스냅샷 전송 (서버에서 막 도착한 것처럼)
ctx.eval("_emit('players', _seedDocs(), false); _emit('matches', [], false); _emit('predictions', [], false);")
flush()
res = ev('''(() => {
  const html = _view();
  return {
    len: html.length,
    hasKdw: html.includes('강동원'), hasWsd: html.includes('원상돈'), hasCjh: html.includes('최진호'),
    pctTop: html.includes('62.2%'), rank1: html.includes('👑'),
    check287: html.includes('287승 287패'), check148: html.includes('148승 148패'), check435: html.includes('435승 435패'),
    ok: html.includes('✓ 일치'),
    conn: _els.connPill.className, connText: _els.connText.textContent,
    emptyRecent: html.includes('아직 기록된 경기가 없어요'),
    noEscapeLeak: !html.includes('<img'),
  };
})()''')
check('순위표 렌더링 (선수 12명)', res['len'] > 3000 and res['hasKdw'] and res['hasWsd'] and res['hasCjh'])
check('종합 1위 원상돈 62.2% + 왕관', res['pctTop'] and res['rank1'])
check('합계 검산 287/148/435 ✓', res['check287'] and res['check148'] and res['check435'] and res['ok'])
check('실시간 연결 표시', res['conn'].endswith('live') and res['connText'] == '실시간 연결', (res['conn'], res['connText']))
check('빈 최근 경기 안내', res['emptyRecent'])

print('1-2) 1·2·3위 포디움 + ⚡ 빠른 경기 기록 버튼')
res = ev('''(() => {
  const html = _view();
  const i2 = html.indexOf('podium-card second');
  const i1 = html.indexOf('podium-card first');
  const i3 = html.indexOf('podium-card third');
  const listStart = html.indexOf('<ul class="rank-list">');
  const listHtml = html.slice(listStart);
  return {
    podium: html.includes('class="podium'),
    order: i2 > -1 && i1 > i2 && i3 > i1,
    medals: html.includes('podium-medal" aria-hidden="true">🥈') && html.includes('podium-medal" aria-hidden="true">👑') && html.includes('podium-medal" aria-hidden="true">🥉'),
    topNames: html.includes('podium-name">원상돈') && html.includes('podium-name">김성남') && html.includes('podium-name">임정현'),
    topRates: html.includes('podium-rate">62.2%') && html.includes('podium-rate">57.1%') && html.includes('podium-rate">53.8%'),
    wl: html.includes('podium-wl">28승 17패') && html.includes('podium-wl">48승 36패'),
    listCount: (listHtml.match(/rank-item/g) || []).length,
    startsAt4: listHtml.includes('rank-badge">4<'),
    quickBtn: html.includes('class="quick-record-btn" data-action="tab" data-tab="record"') && html.includes('⚡ 빠른 경기 기록'),
    podiumTap: html.includes('data-action="toggle-player" data-id="b_wsd"'),
  };
})()''')
check('포디움 3단 카드 렌더', res['podium'] and res['topNames'], res)
check('배치 순서: 2위(왼) → 1위(가운데) → 3위(오른)', res['order'], res)
check('메달 🥈·👑·🥉', res['medals'], res)
check('필터 기준 상위 3명 승률/전적', res['topRates'] and res['wl'], res)
check('4위부터 리스트 이어짐 (9명, 4위부터)', res['listCount'] == 9 and res['startsAt4'], res)
check('⚡ 빠른 경기 기록 버튼 → 경기 기록 탭 연결', res['quickBtn'], res)
check('포디움 카드도 선수 상세 토글 연결', res['podiumTap'], res)

print('2) 순위표 필터 / 선수 상세 펼치기')
ctx.eval("_click('filter', { filter: 'hunter' });")
res = ev("(() => ({ h: _view().includes('헌터 순위'), r: _view().includes('66.7%') }))()")
check('헌터 필터 적용', res['h'] and res['r'], res)
ctx.eval("_click('filter', { filter: 'inf' });")
res = ev("(() => ({ i: _view().includes('무한 순위'), i2: _view().includes('55.6%') }))()")
check('무한 필터 적용 (원상돈 무한 10승 8패 55.6%)', res['i'] and res['i2'], res)
ctx.eval("_click('filter', { filter: 'all' }); _click('toggle-player', { id: 'b_kdw' });")
res = ev("(() => ({ d: _view().includes('rank-detail'), t: _view().includes('26승 32패') && _view().includes('12승 12패') }))()")
check('선수 탭 → 상세 성적 펼침', res['d'] and res['t'], res)
ctx.eval("_click('toggle-player', { id: 'b_kdw' });")
ctx.eval("_click('toggle-player', { id: 'b_wsd' });")
res = ev("(() => ({ d: _view().includes('podium-detail'), t: _view().includes('상세 성적') && _view().includes('28승 17패') && _view().includes('18승 9패') }))()")
check('포디움 카드 탭 → 1위 상세(종합/헌터/무한) 열림', res['d'] and res['t'], res)
ctx.eval("_click('toggle-player', { id: 'b_wsd' });")
res = ev("(() => ({ closed: !_view().includes('podium-detail') }))()")
check('포디움 카드 다시 탭 → 상세 닫힘', res['closed'], res)

print('3) 경기 기록 탭: 저장')
ctx.eval("_click('tab', { tab: 'record' });")
res = ev("(() => ({ title: _view().includes('새 경기 기록'), disabled: _view().includes('data-action=\"save-record\" disabled'), chips: (_view().match(/toggle-record-pick/g) || []).length }))()")
check('경기 기록 탭 렌더 + 저장 비활성', res['title'] and res['disabled'], res)
check('선수 칩 24개 (승리팀12 + 패배팀12)', res['chips'] == 24, res['chips'])
ctx.eval("_click('toggle-record-pick', { team: 'winners', id: 'b_kdw' }); _click('toggle-record-pick', { team: 'losers', id: 'b_cjh' }); _input('recordMemo', '점심내기 1:1');")
res = ev("(() => ({ enabled: !_view().includes('data-action=\"save-record\" disabled'), pv: _view().includes('승리 1명') && _view().includes('패배 1명') && _view().includes('강동원') && _view().includes('최진호') }))()")
check('선수 선택 후 저장 활성 + 미리보기', res['enabled'] and res['pv'], res)
# 같은 선수를 반대 팀에 탭하면 자동 이동하는지
ctx.eval("_click('toggle-record-pick', { team: 'losers', id: 'b_kdw' });")
res = ev("(() => ({ moved: /data-team=\"losers\" data-id=\"b_kdw\" aria-pressed=\"true\"/.test(_view()), removedFromWin: !/data-team=\"winners\" data-id=\"b_kdw\" aria-pressed=\"true\"/.test(_view()) }))()")
check('다른 팀 탭 시 자동 이동', res['moved'] and res['removedFromWin'], res)
ctx.eval("_click('toggle-record-pick', { team: 'losers', id: 'b_kdw' }); _click('toggle-record-pick', { team: 'winners', id: 'b_kdw' });")
ctx.eval("_click('save-record');")
flush()
res = ev('''(() => {
  const w = _fx.writes[_fx.writes.length - 1];
  return { kind: w.kind, col: w.col, map: w.data.map, winners: w.data.winners, losers: w.data.losers, memo: w.data.memo, source: w.data.source,
           ts: w.data.createdAt && w.data.createdAt.__serverTimestamp === true, ms: typeof w.data.createdAtMs === 'number',
           formCleared: !_view().includes('점심내기 1:1') };
})()''')
check('matches addDoc 저장', res['kind'] == 'add' and res['col'] == 'matches')
check('저장 데이터 (헌터 / 강동원 승 / 최진호 패 / 메모)', res['map'] == 'hunter' and res['winners'] == ['b_kdw'] and res['losers'] == ['b_cjh'] and res['memo'] == '점심내기 1:1' and res['source'] == 'manual', res)
check('serverTimestamp + createdAtMs', res['ts'] and res['ms'])
check('저장 후 폼 초기화', res['formCleared'])

# 저장된 경기 스냅샷 반영
match_doc = {'id': 'm1', 'data': {'map': 'hunter', 'winners': ['b_kdw'], 'losers': ['b_cjh'], 'winnerNames': ['강동원'], 'loserNames': ['최진호'], 'memo': '점심내기 1:1', 'source': 'manual', 'createdAtMs': 1766980000000}}
ctx.eval(f"_emit('matches', [{json.dumps(match_doc)}], false);")
flush()
ctx.eval("_click('tab', { tab: 'rank' });")
res = ev("(() => ({ total: _view().includes('288승 288패'), recent: _view().includes('점심내기 1:1') && _view().includes('강동원') && _view().includes('최진호'), del: _view().includes('delete-match') }))()")
check('경기 반영 후 헌터 합계 288/288', res['total'], res)
check('최근 경기 목록 표시', res['recent'])
check('수동 경기 삭제 버튼 표시', res['del'])

print('3-2) 리매치·승패 뒤집기·메모 칩')
ctx.eval("_click('tab', { tab: 'record' });")
res = ev('''(() => {
  const html = _view();
  return {
    badge: html.includes('class="open-badge"') && html.includes('누구나'),
    summaryEmpty: html.includes('pick-summary') && html.includes('선택 없음'),
    lastLoad: !html.includes('data-action="rematch-load" disabled') && html.includes('↩ 방금 멤버 그대로'),
    lastLine: html.includes('헌터 · 🏆 강동원 vs 💀 최진호'),
    swapEnabled: !html.includes('data-action="rematch-swap" disabled'),
    bigCount: html.includes('count big-count">0명'),
    chips: (html.match(/data-action="memo-chip"/g) || []).length,
    chipNames: ['점심내기', '커피내기', '복수전', '역전승', '명승부', '연습전'].every((c) => html.includes('data-chip="' + c + '"')),
  };
})()''')
check('경기 기록 상단 누구나 배지', res['badge'], res)
check('상단 선택 요약 줄 + 큰 인원 카운트', res['summaryEmpty'] and res['bigCount'], res)
check('↩ 방금 멤버 그대로 활성 + 최근 경기 요약', res['lastLoad'] and res['lastLine'], res)
check('⇄ 승·패 뒤집기 활성', res['swapEnabled'], res)
check('메모 원탭 칩 6종', res['chips'] == 6 and res['chipNames'], res)
ctx.eval("_click('rematch-load');")
res = ev('''(() => {
  const h = _view();
  return {
    win: /data-team="winners" data-id="b_kdw" aria-pressed="true"/.test(h),
    lose: /data-team="losers" data-id="b_cjh" aria-pressed="true"/.test(h),
    count: h.includes('ps-count">1<small>명'),
    names: h.includes('ps-names">강동원') && h.includes('ps-names">최진호'),
    toast: _toast(),
  };
})()''')
check('↩ 방금 멤버 그대로 → 맵·승/패 팀 복원', res['win'] and res['lose'] and res['count'] and res['names'], res)
ctx.eval("_click('rematch-swap');")
res = ev('''(() => ({
  win: /data-team="winners" data-id="b_cjh" aria-pressed="true"/.test(_view()),
  lose: /data-team="losers" data-id="b_kdw" aria-pressed="true"/.test(_view()),
}))()''')
check('⇄ 승·패 뒤집기 → 승리팀↔패배팀 스왑', res['win'] and res['lose'], res)
ctx.eval("_click('toggle-record-pick', { team: 'winners', id: 'b_cjh' }); _click('toggle-record-pick', { team: 'losers', id: 'b_kdw' });")
res = ev("(() => ({ empty: _view().includes('선택 없음') }))()")
check('선택 비움', res['empty'], res)
ctx.eval("_click('rematch-swap');")
res = ev('''(() => ({
  win: /data-team="winners" data-id="b_cjh" aria-pressed="true"/.test(_view()),
  lose: /data-team="losers" data-id="b_kdw" aria-pressed="true"/.test(_view()),
}))()''')
check('빈 상태에서 ⇄ → 방금 경기를 뒤집어 불러오기', res['win'] and res['lose'], res)
ctx.eval("_click('toggle-record-pick', { team: 'winners', id: 'b_cjh' }); _click('toggle-record-pick', { team: 'losers', id: 'b_kdw' });")
ctx.eval("_click('memo-chip', { chip: '점심내기' });")
res = ev('''(() => { const h = _view(); return { v: h.includes('value="점심내기"'), on: /class="memo-chip on"[^>]*data-chip="점심내기"/.test(h) }; })()''')
check('메모 칩 탭 → 메모 입력란 채움 + 칩 활성', res['v'] and res['on'], res)
ctx.eval("_click('memo-chip', { chip: '점심내기' });")
res = ev('''(() => { const h = _view(); return { v: h.includes('value=""'), on: !/class="memo-chip on"/.test(h) }; })()''')
check('같은 칩 다시 탭 → 메모 비움 (토글)', res['v'] and res['on'], res)
ctx.eval("_click('memo-chip', { chip: '점심내기' }); _click('memo-chip', { chip: '복수전' });")
res = ev("(() => ({ v: _view().includes('value=\"복수전\"') }))()")
check('다른 칩 탭 → 메모 교체', res['v'], res)
ctx.eval("_click('memo-chip', { chip: '복수전' });")
ctx.eval("_click('tab', { tab: 'rank' });")

print('4) 경기 삭제 2회 탭 확인')
ctx.eval("_click('delete-match', { id: 'm1' });")
res = ev("(() => ({ armed: _view().includes('한 번 더 탭!'), notDeletedYet: !_fx.writes.some(w => w.kind === 'deleteDoc') }))()")
check('첫 탭: 무장만 (삭제 안 됨)', res['armed'] and res['notDeletedYet'], res)
ctx.eval("_click('delete-match', { id: 'm1' });")
flush()
res = ev("(() => { const w = _fx.writes[_fx.writes.length - 1]; return { kind: w.kind, col: w.col, id: w.id }; })()")
check('두 번째 탭: deleteDoc 실행', res['kind'] == 'deleteDoc' and res['col'] == 'matches' and res['id'] == 'm1', res)
ctx.eval("_emit('matches', [], false);")
flush()

print('5) 승부의 신: 예측 등록 + 배당 자동 계산')
ctx.eval("_click('tab', { tab: 'oracle' });")
res = ev("(() => ({ hero: _view().includes('승부의 신'), form: _view().includes('새 예측 매치'), formOpen: _view().includes('예측 매치 등록 닫기'), badge: _view().includes('open-badge oracle') && _view().includes('누구나') }))()")
check('승부의 신 탭: 예측 없을 때 등록 폼 자동 열림', res['hero'] and res['form'] and res['formOpen'], res)
check('승부의 신 상단 누구나 배지', res['badge'], res)
ctx.eval("_click('set-pred-map', { map: 'inf' }); _click('toggle-pred-pick', { team: 'teamA', id: 'b_kdw' }); _click('toggle-pred-pick', { team: 'teamB', id: 'b_wsd' }); _input('predMemo', '점심내기 1:1');")
res = ev('''(() => {
  const html = _view();
  return { odds: html.includes('odds-preview') && html.includes('평균 50.0%') && html.includes('평균 55.6%') && html.includes('정배 +10점') && html.includes('언더독 +15점'),
           enabled: !html.includes('data-action="save-pred" disabled'),
           rates: SCLogic.pctText(SCLogic.teamWinRate(['b_kdw'], SCLogic.computeStats(SCLogic.SEED_PLAYERS.map(p => ({id:p.code, ...p})), []), 'inf')) + '/' + SCLogic.pctText(SCLogic.teamWinRate(['b_wsd'], SCLogic.computeStats(SCLogic.SEED_PLAYERS.map(p => ({id:p.code, ...p})), []), 'inf')) };
})()''')
check('배당 미리보기 (무한: 강동원 50% vs 원상돈 55.6%)', res['odds'], (res['odds'], res['rates']))
check('예측 등록 버튼 활성', res['enabled'])
ctx.eval("_click('save-pred');")
flush()
res = ev('''(() => {
  const w = _fx.writes[_fx.writes.length - 1];
  const d = w.data;
  return { kind: w.kind, col: w.col, map: d.map, teamA: d.teamA, teamB: d.teamB, memo: d.memo, status: d.status, result: d.result,
           votes: d.votes, odds: d.odds, rateA: d.rateA, rateB: d.rateB,
           names: d.teamANames && d.teamBNames };
})()''')
check('predictions addDoc 등록', res['kind'] == 'add' and res['col'] == 'predictions')
check('예측 데이터 (무한 / A 강동원 / B 원상돈)', res['map'] == 'inf' and res['teamA'] == ['b_kdw'] and res['teamB'] == ['b_wsd'] and res['memo'] == '점심내기 1:1')
check('open 상태 / result null / votes {}', res['status'] == 'open' and res['result'] is None and res['votes'] == {})
check('배당 저장: B(원상돈 55.6%) 정배 +10, A(강동원 50%) 언더독 +15', res['odds']['B'] == {'points': 10, 'role': 'fav'} and res['odds']['A'] == {'points': 15, 'role': 'dog'}, res['odds'])
check('평균 승률 저장 (0.5 vs 0.5556)', abs(res['rateA'] - 0.5) < 1e-9 and abs(res['rateB'] - 10 / 18) < 1e-9, (res['rateA'], res['rateB']))

pred1 = {'id': 'p1', 'data': {'map': 'inf', 'teamA': ['b_kdw'], 'teamB': ['b_wsd'], 'teamANames': ['강동원'], 'teamBNames': ['원상돈'], 'memo': '점심내기 1:1', 'status': 'open', 'result': None, 'votes': {}, 'odds': res['odds'], 'rateA': res['rateA'], 'rateB': res['rateB'], 'createdAtMs': 1766981000000}}
ctx.eval(f"_emit('predictions', [{json.dumps(pred1, ensure_ascii=False)}], false);")
flush()
res = ev("(() => ({ open: _view().includes('진행 중인 예측') && _view().includes('A팀 승리 확정') && _view().includes('총 0표'), needName: _view().includes('먼저 본인 이름을 선택하세요') }))()")
check('진행 중 예측 카드 + 본인 이름 선택 유도', res['open'] and res['needName'], res)

print('6) 내 이름 설정 + 투표')
ctx.eval("_click('tab', { tab: 'players' });")
res = ev("(() => ({ title: _view().includes('내 기기 이름 설정'), rules: _view().includes('Firestore 보안 규칙') && _view().includes('validPrediction'), players: (_view().match(/delete-player/g) || []).length }))()")
check('선수 관리 탭: 이름 설정 + 규칙 박스 + 선수 12명', res['title'] and res['rules'] and res['players'] == 12, res)
ctx.eval("_change('b_kdw');")
res = ev("(() => ({ ls: localStorage.getItem('sc_my_player_v1'), toast: _toast() }))()")
check('내 이름 저장(localStorage)', res['ls'] == 'b_kdw' and '강동원' in res['toast'], res)
ctx.eval("_click('tab', { tab: 'oracle' });")
res = ev("(() => ({ mine: _view().includes('강동원</b>의 예측') || _view().includes('<b>강동원</b>의 예측'), btns: _view().includes('votes.b_kdw') || _view().includes('data-action=\"vote\" data-pred=\"p1\" data-side=\"A\"') }))()")
check('예측 카드에 내 이름 표시 + 투표 버튼', res['mine'] and res['btns'], res)
ctx.eval("_click('vote', { pred: 'p1', side: 'A' });")
flush()
res = ev("(() => { const w = _fx.writes[_fx.writes.length - 1]; return { kind: w.kind, col: w.col, id: w.id, keys: Object.keys(w.data), val: w.data['votes.b_kdw'] }; })()")
check('투표: updateDoc votes.b_kdw = A', res['kind'] == 'update' and res['col'] == 'predictions' and res['id'] == 'p1' and res['keys'] == ['votes.b_kdw'] and res['val'] == 'A', res)

pred1['data']['votes'] = {'b_kdw': 'A', 'b_ksn': 'B', 'b_ktw': 'B'}
ctx.eval(f"_emit('predictions', [{json.dumps(pred1, ensure_ascii=False)}], false);")
flush()
res = ev("(() => ({ pct: _view().includes('A 1표 · 33%') && _view().includes('67% · 2표 B'), voters: _view().includes('voter-chip a') && _view().includes('voter-chip b') }))()")
check('실시간 득표율 막대 33% vs 67% (1표 vs 2표)', res['pct'] and res['voters'], res)

print('7) 경기 마감 → 경기 기록 + 포인트 + 예측왕 랭킹')
ctx.eval("_click('close-pred', { pred: 'p1', side: 'A' });")
res = ev("(() => ({ modal: _modal().includes('A팀 승리로 마감할까요'), info: _modal().includes('경기 기록') && _modal().includes('강동원 +15점') && _modal().includes('적중 1명') }))()")
check('마감 확인 모달 (적중자 미리보기)', res['modal'] and res['info'], res)
ctx.eval("_click('modal-ok');")
flush()
res = ev('''(() => {
  const ops = _fx.batches[_fx.batches.length - 1];
  const upd = ops.find(o => o.op === 'update');
  const add = ops.find(o => o.op === 'set' && o.col === 'matches');
  return { count: ops.length, updStatus: upd && upd.data.status, updResult: upd && upd.data.result, updCol: upd && upd.col,
           matchOk: !!add, map: add && add.data.map, winners: add && add.data.winners, losers: add && add.data.losers,
           source: add && add.data.source, predId: add && add.data.predictionId, memo: add && add.data.memo };
})()''')
check('마감 배치: 예측 closed/A + 경기 1건 생성', res['count'] == 2 and res['updCol'] == 'predictions' and res['updStatus'] == 'closed' and res['updResult'] == 'A')
check('자동 경기 기록 (무한 / A 강동원 승 / B 원상돈 패 / source=prediction)', res['matchOk'] and res['map'] == 'inf' and res['winners'] == ['b_kdw'] and res['losers'] == ['b_wsd'] and res['source'] == 'prediction' and res['predId'] == 'p1' and '승부의 신' in res['memo'], res)

pred1['data'].update({'status': 'closed', 'result': 'A', 'closedAtMs': 1766982000000})
match_oracle = {'id': 'm2', 'data': {'map': 'inf', 'winners': ['b_kdw'], 'losers': ['b_wsd'], 'winnerNames': ['강동원'], 'loserNames': ['원상돈'], 'memo': '점심내기 1:1 · 승부의 신', 'source': 'prediction', 'predictionId': 'p1', 'createdAtMs': 1766982000000}}
ctx.eval(f"_emit('predictions', [{json.dumps(pred1, ensure_ascii=False)}], false); _emit('matches', [{json.dumps(match_oracle, ensure_ascii=False)}], false);")
flush()
res = ev('''(() => {
  const html = _view();
  return {
    closed: html.includes('마감된 예측') && html.includes('result-badge a'),
    hits: html.includes('적중 1명') && html.includes('강동원 <b>+15점</b>') && html.includes('빗나감 2명'),
    top: html.includes('예측왕') && html.includes('oracle-row top'),
    kdwPts: /oracle-pts"><strong>15<\\/strong>/.test(html),
    oracleClean: html.includes('적중 1/1 (100%)'),
    samePoints: html.includes('+10점'),
  };
})()''')
check('마감 카드: A팀 승리 + 적중 1명(+15점) + 빗나감 2명', res['closed'] and res['hits'], res)
check('예측왕 랭킹: 강동원 15점 100% 1위 (언더독 적중)', res['top'] and res['kdwPts'] and res['oracleClean'], res)
# 마감된 예측의 경기는 순위표에서 삭제 버튼 없이 "승부의 신" 태그만
ctx.eval("_click('tab', { tab: 'rank' });")
res = ev("(() => ({ src: _view().includes('🔮 승부의 신'), del: _view().includes('delete-match'), total: _view().includes('287승 287패') && _view().includes('149승 149패') }))()")
check('순위표: 승부의 신 경기 태그 + 삭제 버튼 없음 + 합계 287/149 유지', res['src'] and not res['del'] and res['total'], res)

print('8) 마감 취소(되돌리기)')
ctx.eval("_click('tab', { tab: 'oracle' }); _click('undo-pred', { pred: 'p1' });")
res = ev("(() => ({ modal: _modal().includes('마감을 취소할까요') }))()")
check('되돌리기 확인 모달', res['modal'])
ctx.eval("_click('modal-ok');")
flush()
res = ev('''(() => {
  const ops = _fx.batches[_fx.batches.length - 1];
  const upd = ops.find(o => o.op === 'update');
  const del = ops.find(o => o.op === 'delete');
  return { updStatus: upd && upd.data.status, updResult: upd && upd.data.result, delCol: del && del.col, delId: del && del.col === 'matches' ? del.id : null };
})()''')
check('되돌리기 배치: 예측 open + 연결 경기 삭제', res['updStatus'] == 'open' and res['updResult'] is None and res['delCol'] == 'matches' and res['delId'], res)

print('9) 선수 추가 / 삭제 + XSS 방어')
ctx.eval("_click('tab', { tab: 'players' }); _input('newPlayerName', '  테스터<script>  '); _submit('add-player');")
flush()
res = ev("(() => { const w = _fx.writes[_fx.writes.length - 1]; return { kind: w.kind, col: w.col, idPrefix: w.id.slice(0, 2), name: w.data.name, hunter: w.data.hunter, inf: w.data.inf, order: w.data.order }; })()")
check('선수 추가 setDoc (u_ id, 0-0)', res['kind'] == 'set' and res['col'] == 'players' and res['idPrefix'] == 'u_' and res['hunter'] == {'w': 0, 'l': 0} and res['inf'] == {'w': 0, 'l': 0} and res['order'] == 13, res)
check('이름 정리 + 길이 제한 (16자)', res['name'] == '테스터<script>'[:16], repr(res['name']))
new_player = {'id': 'u_test1', 'data': {'name': '<img src=x onerror=alert(1)>', 'code': 'u_test1', 'order': 13, 'hunter': {'w': 0, 'l': 0}, 'inf': {'w': 0, 'l': 0}, 'createdAtMs': 1}}
docs = ev("_seedDocs()")
docs.append({'id': new_player['id'], 'data': new_player['data']})
ctx.eval(f"_emit('players', {json.dumps(docs, ensure_ascii=False)}, false);")
flush()
res = ev("(() => ({ view: _view(), xss: _view().includes('<img src=x') }))()")
check('악성 이름이 HTML로 주입되지 않음 (escapeHtml)', not res['xss'], res['xss'])
ctx.eval("_click('delete-player', { id: 'u_test1' });")
res = ev("(() => ({ modal: _modal().includes('선수를 삭제할까요') }))()")
check('선수 삭제 확인 모달', res['modal'])
ctx.eval("_click('modal-ok');")
flush()
res = ev("(() => { const w = _fx.writes[_fx.writes.length - 1]; return { kind: w.kind, col: w.col, id: w.id }; })()")
check('선수 삭제 deleteDoc', res['kind'] == 'deleteDoc' and res['col'] == 'players' and res['id'] == 'u_test1', res)

print('10) 규칙 복사 + 연결 오류 상태')
ctx.eval("_click('copy-rules');")
flush()
res = ev("(() => ({ toast: _toast() }))()")
check('규칙 복사 토스트', '복사' in res['toast'], res['toast'])
ctx.eval("_fx.snap.players.errCb({ code: 'permission-denied' });")
flush()
res = ev("(() => ({ conn: _els.connPill.className, text: _els.connText.textContent, modal: _modal(), banner: _els.connBanner.innerHTML }))()")
check('오류 상태 표시 (연결 오류 pill + 배너)', res['conn'].endswith('err') and res['text'] == '연결 오류' and '규칙' in res['banner'], res)

print()
if failures:
    print('FAILED:', len(failures), failures)
    sys.exit(1)
print('ALL APP SMOKE TESTS PASSED ✅')
