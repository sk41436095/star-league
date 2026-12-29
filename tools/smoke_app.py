"""app.js 동작 스모크 테스트 (DOM + Firebase 스텁, QuickJS)

실제 브라우저/Firestore 없이 app.js 전체를 실행해
- 첫 실행 자동 시드 배치(선수 12명 + meta/seed 만 · 리그 자동 시드 없음 · 재시드 안 됨)
- 4개 탭 렌더링 (순위표/경기 기록/승부의 신/선수 관리)
- 경기 저장, 2회 탭 삭제, 리매치·스왑·메모 칩
- v4 승부의 신 5팀 자유 매치: 빈 상태·초깔끔 UI(배지 2개·컴팩트 순위표·랭킹 접힘·완료 아코디언 접힘),
  새 매치 등록(팀A/팀B 선택·중복 팀 방지·메모·addDoc), 횟수 제한 없는 재등록,
  진행중 투표·변경·실시간 지지율, 결과 확정·자동 채점, 완료 접힘/펼침, 결과 되돌리기,
  잘못 올린 매치 2회 탭 삭제, 메모 수정·XSS 이스케이프
- 선수 추가/삭제, 규칙 복사, 연결 오류 상태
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
globalThis._emitLeague = function (docs, fromCache) {
  _emit('league_matches', (docs || []).map((d) => ({ id: d.id, data: d.data })), !!fromCache);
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


def emit_league(docs, from_cache=False):
    ctx.eval(f"_emitLeague({json.dumps(docs, ensure_ascii=False)}, {'true' if from_cache else 'false'});")
    flush()


flush()

print('1) 첫 실행: 선수 자동 시드만 (리그 자동 시드 없음) + 초기 렌더')
seeds = ev(r'''(() => {
  const p = _fx.batches[0] || [];
  const players = p.filter(o => o.op === 'set' && o.col === 'players');
  const meta = p.find(o => o.col === 'meta');
  const allBatchOps = _fx.batches.flatMap(b => b);
  const leagueOps = allBatchOps.filter(o => o.col === 'league_matches');
  const leagueMeta = allBatchOps.find(o => o.col === 'meta' && o.id === 'league_seed');
  return {
    batchCount: _fx.batches.length,
    playerOps: players.length,
    firstPlayer: players[0] ? players[0].data : null,
    metaId: meta ? meta.id : null,
    metaData: meta ? meta.data : null,
    leagueOps: leagueOps.length,
    leagueMeta: !!leagueMeta,
    writeCols: _fx.writes.map(w => w.col),
  };
})()''')
check('시드 배치는 선수 1개뿐 (리그 자동 시드 없음)', seeds['batchCount'] == 1 and seeds['leagueOps'] == 0 and not seeds['leagueMeta'], seeds)
check('선수 12명 set', seeds['playerOps'] == 12, seeds['playerOps'])
check('meta/seed 문서 생성', seeds['metaId'] == 'seed' and seeds['metaData']['count'] == 12, seeds['metaData'])
check('첫 선수 데이터 강동원/강동균...', seeds['firstPlayer']['name'] == '강동원' and seeds['firstPlayer']['hunter'] == {'w': 26, 'l': 32} and seeds['firstPlayer']['inf'] == {'w': 12, 'l': 12})
check('league_matches 쓰기 0건 (자동 시드 없음)', 'league_matches' not in seeds['writeCols'], seeds['writeCols'])

# 스냅샷 전송 (서버에서 막 도착한 것처럼 · league_matches 는 비어 있음)
ctx.eval("_emit('players', _seedDocs(), false); _emit('matches', [], false); _emit('league_matches', [], false);")
flush()
res = ev(r'''(() => {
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
    batchesAfterEmpty: _fx.batches.length,
    leagueWritesAfterEmpty: _fx.writes.filter(w => w.col === 'league_matches').length,
  };
})()''')
check('순위표 렌더링 (선수 12명)', res['len'] > 3000 and res['hasKdw'] and res['hasWsd'] and res['hasCjh'])
check('종합 1위 원상돈 62.2% + 왕관', res['pctTop'] and res['rank1'])
check('합계 검산 287/148/435 ✓', res['check287'] and res['check148'] and res['check435'] and res['ok'])
check('실시간 연결 표시 (players+matches+league)', res['conn'].endswith('live') and res['connText'] == '실시간 연결', (res['conn'], res['connText']))
check('빈 최근 경기 안내', res['emptyRecent'])
check('빈 league_matches 를 받아도 재시드 안 됨', res['batchesAfterEmpty'] == 1 and res['leagueWritesAfterEmpty'] == 0, res)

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
    tip: html.includes('5팀 풀리그(3선승) 결과는 <b>승부의 신</b> 탭에 따로 기록'),
  };
})()''')
check('경기 기록 상단 누구나 배지', res['badge'], res)
check('상단 선택 요약 줄 + 큰 인원 카운트', res['summaryEmpty'] and res['bigCount'], res)
check('↩ 방금 멤버 그대로 활성 + 최근 경기 요약', res['lastLoad'] and res['lastLine'], res)
check('⇄ 승·패 뒤집기 활성', res['swapEnabled'], res)
check('메모 원탭 칩 6종', res['chips'] == 6 and res['chipNames'], res)
check('리그 안내 문구 보존', res['tip'], res)
ctx.eval("_click('rematch-load');")
res = ev('''(() => {
  const h = _view();
  return {
    win: /data-team="winners" data-id="b_kdw" aria-pressed="true"/.test(h),
    lose: /data-team="losers" data-id="b_cjh" aria-pressed="true"/.test(h),
    count: h.includes('ps-count">1<small>명'),
    names: h.includes('ps-names">강동원') && h.includes('ps-names">최진호'),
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
ctx.eval("_click('memo-chip', { chip: '점심내기' });")
res = ev('''(() => { const h = _view(); return { v: h.includes('value="점심내기"'), on: /class="memo-chip on"[^>]*data-chip="점심내기"/.test(h) }; })()''')
check('메모 칩 탭 → 메모 입력란 채움 + 칩 활성', res['v'] and res['on'], res)
ctx.eval("_click('memo-chip', { chip: '점심내기' });")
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

print('5) 승부의 신 v4: 빈 상태 + 초깔끔 UI (자동 시드 없음)')
ctx.eval("_click('tab', { tab: 'oracle' });")
res = ev(r'''(() => {
  const h = _view();
  const iS = h.indexOf('league-standings');
  const iR = h.indexOf('league-rank');
  const iN = h.indexOf('league-new-wrap');
  const standings = h.slice(iS, iR);
  const rank = h.slice(iR, iN);
  return {
    hero: h.includes('승부의 신 · 5팀 리그'),
    badgeOpen: h.includes('open-badge oracle') && h.includes('🔓 로그인 없이 누구나 가능'),
    badgeRule: h.includes('rule-badge-bar') && h.includes('>승리만 +1 · 스코어까지 +3 · 오답 0<'),
    badgeRow: (h.match(/class="oracle-badges"/g) || []).length === 1,
    standings: standings.includes('5팀 리그 순위표'),
    trowCount: (standings.match(/class="league-trow/g) || []).length,
    thead: standings.includes('<span>#</span><span>팀</span><span>승</span><span>패</span><span>세트득실</span><span>경기</span>'),
    teamNames: ['김성남 / 진성범', '정승용 / 임정현', '강동원 / 백동협', '강동균 / 지은석', '장지훈 / 원상돈'].every(n => standings.includes(n)),
    zeroSets: standings.includes('lg-num sets">0-0<small class="dzero">(0)</small>'),
    noLead: !standings.includes('league-trow lead'),
    rankCompact: rank.includes('league-rank compact') && rank.includes('첫 매치 결과를 확정하면 예측왕 순위가 열려요!'),
    rankRows: (rank.match(/class="oracle-row/g) || []).length,
    newBtn: h.includes('data-action="league-new-toggle"') && h.includes('aria-expanded="false"') && h.includes('+ 새 매치 열기'),
    noForm: !h.includes('league-new-form'),
    sectionOpen: h.includes('진행중인 매치') && h.includes('<span class="pill">0</span>'),
    emptyState: h.includes('아직 열린 매치가 없어요') && h.includes("위 '+ 새 매치 열기'로 오늘 대진을 등록해 보세요!"),
    noMeBar: !h.includes('league-me-bar'),
    closedAcc: h.includes('closed-acc-btn') && h.includes('완료된 매치') && h.includes('<span class="pill">0경기</span>') && h.includes('aria-expanded="false"'),
    closedBodyHidden: !h.includes('id="leagueClosedBody"') && !h.includes('data-match='),
  };
})()''')
check('히어로 + 배지 2개 (누구나 가능 / 점수 규칙)', res['hero'] and res['badgeOpen'] and res['badgeRule'] and res['badgeRow'], res)
check('① 5팀 리그 순위표 컴팩트 6컬럼(승·패·세트득실·경기)', res['standings'] and res['trowCount'] == 5 and res['thead'] and res['teamNames'] and res['zeroSets'] and res['noLead'], res)
check('② 참여 0건 → 랭킹 한 줄 안내로 접힘 (12명 목록 없음)', res['rankCompact'] and res['rankRows'] == 0, res)
check('③ + 새 매치 열기 버튼 (닫힘 상태 · 폼 숨김)', res['newBtn'] and res['noForm'], res)
check('④ 진행중 0개 → 빈 상태 카드 (내 이름 바 숨김)', res['sectionOpen'] and res['emptyState'] and res['noMeBar'], res)
check('⑤ 완료된 매치 0경기 아코디언 기본 접힘', res['closedAcc'] and res['closedBodyHidden'], res)

print('5-2) 새 매치 열기: 팀A/팀B 선택(중복 불가)·메모·매치 등록')
ctx.eval("_click('league-new-toggle');")
res = ev(r'''(() => {
  const h = _view();
  return {
    form: h.includes('league-new-form'),
    expanded: h.includes('data-action="league-new-toggle" aria-expanded="true"') && h.includes('✕ 새 매치 닫기'),
    aChips: (h.match(/data-action="league-pick-team" data-side="a"/g) || []).length,
    bChips: (h.match(/data-action="league-pick-team" data-side="b"/g) || []).length,
    hint: h.includes('팀A를 먼저 고르면 나머지 4팀 중에서 고를 수 있어요'),
    memoInput: h.includes('id="leagueNewMemo"') && h.includes('일시 · 메모 (선택)'),
    disabled: h.includes('data-action="league-create" disabled'),
  };
})()''')
check('+ 새 매치 열기 → 등록 폼 펼침 (팀A 5칩 · 팀B 안내 · 메모 입력 · 등록 비활성)', res['form'] and res['expanded'] and res['aChips'] == 5 and res['bChips'] == 0 and res['hint'] and res['memoInput'] and res['disabled'], res)

ctx.eval("_click('league-pick-team', { side: 'a', team: 't2' });")
res = ev(r'''(() => {
  const h = _view();
  const iB = h.indexOf('팀B');
  const teamB = h.slice(iB, h.indexOf('일시 · 메모'));
  return {
    aOn: /class="team-chip a on" data-action="league-pick-team" data-side="a" data-team="t2" aria-pressed="true"/.test(h),
    bChips: (teamB.match(/data-action="league-pick-team" data-side="b"/g) || []).length,
    noT2InB: !teamB.includes('data-side="b" data-team="t2"'),
    hintGone: !h.includes('팀A를 먼저 고르면 나머지 4팀'),
    disabled: h.includes('data-action="league-create" disabled'),
  };
})()''')
check('팀A 선택 → 팀B는 나머지 4팀만 (팀A 제외 · 중복 불가)', res['aOn'] and res['bChips'] == 4 and res['noT2InB'] and res['hintGone'], res)
check('팀B 미선택이면 매치 등록 비활성', res['disabled'], res)

ctx.eval("_click('league-pick-team', { side: 'b', team: 't2' });")
res = ev(r'''(() => ({ toast: _toast(), bOn: /data-side="b" data-team="t2" aria-pressed="true"/.test(_view()), disabled: _view().includes('data-action="league-create" disabled') }))()''')
check('같은 팀을 팀B로 선택 시도 → 차단 (안내 토스트 · 선택 안 됨)', '같은 팀' in res['toast'] and not res['bOn'] and res['disabled'], res)

ctx.eval("_click('league-pick-team', { side: 'b', team: 't5' }); _input('leagueNewMemo', '  오늘  20시 · 1차전 <img src=x onerror=alert(1)>  ');")
res = ev(r'''(() => {
  const h = _view();
  return {
    bOn: /class="team-chip b on" data-action="league-pick-team" data-side="b" data-team="t5" aria-pressed="true"/.test(h),
    preview: h.includes('league-new-preview') && h.includes('A · 정승용 / 임정현') && h.includes('B · 장지훈 / 원상돈'),
    enabled: !h.includes('data-action="league-create" disabled'),
    memoVal: h.includes('id="leagueNewMemo"') && state.leagueView.memo === '  오늘  20시 · 1차전 <img src=x onerror=alert(1)>  ',
  };
})()''')
check('팀B 선택 + 미리보기 + 매치 등록 활성', res['bOn'] and res['preview'] and res['enabled'], res)
check('메모 입력란 값 유지', res['memoVal'], res)

ctx.eval("_click('league-create');")
flush()
res = ev(r'''(() => {
  const w = _fx.writes[_fx.writes.length - 1];
  const h = _view();
  return {
    kind: w.kind, col: w.col, data: w.data, toast: _toast(),
    formClosed: !h.includes('league-new-form') && h.includes('aria-expanded="false"'),
    cleared: !h.includes('value="  오늘  20시'),
  };
})()''')
check('매치 등록: addDoc league_matches', res['kind'] == 'add' and res['col'] == 'league_matches', res)
d = res['data']
check('등록 데이터 (teamA t2 · teamB t5 · 메모 정리 · open · 빈 winner/score · votes {} · createdAt)',
      d['teamA'] == 't2' and d['teamB'] == 't5' and d['memo'] == '오늘 20시 · 1차전 <img src=x onerror=alert(1)>'
      and d['status'] == 'open' and d['winner'] == '' and d['score'] == '' and d['votes'] == {}
      and d['createdAt'] == {'__serverTimestamp': True} and isinstance(d['createdAtMs'], (int, float)), d)
check('등록 후 폼 닫힘 + 초기화 + 토스트', res['formClosed'] and res['cleared'] and '새 매치를 열었어요' in res['toast'], res)

# 같은 팀 조합을 또 등록해도 된다 (횟수 제한 없음 · 메모 비워도 OK)
ctx.eval("_click('league-new-toggle'); _click('league-pick-team', { side: 'a', team: 't2' }); _click('league-pick-team', { side: 'b', team: 't5' }); _click('league-create');")
flush()
res = ev(r'''(() => {
  const w = _fx.writes[_fx.writes.length - 1];
  return { kind: w.kind, col: w.col, teamA: w.data.teamA, teamB: w.data.teamB, memo: w.data.memo };
})()''')
check('같은 팀 조합(정승용/임정현 vs 장지훈/원상돈) 재등록 허용 · 빈 메모 OK', res['kind'] == 'add' and res['col'] == 'league_matches' and res['teamA'] == 't2' and res['teamB'] == 't5' and res['memo'] == '', res)

print('6) 진행중 매치 카드 · 내 이름 선택 · 원탭 투표 · 실시간 지지율')
a1_memo = '오늘 20시 · 1차전 <img src=x onerror=alert(1)>'
open_docs = [
    {'id': 'a1', 'data': {'teamA': 't2', 'teamB': 't5', 'memo': a1_memo, 'status': 'open', 'winner': '', 'score': '', 'votes': {}, 'createdAtMs': 2000}},
    {'id': 'a2', 'data': {'teamA': 't3', 'teamB': 't4', 'memo': '오늘 21시', 'status': 'open', 'winner': '', 'score': '', 'votes': {}, 'createdAtMs': 3000}},
]
emit_league(open_docs)
res = ev(r'''(() => {
  const h = _view();
  const i1 = h.indexOf('data-match="a1"');
  const i2 = h.indexOf('data-match="a2"');
  const card1 = h.slice(h.lastIndexOf('<article', i1), h.indexOf('</article>', i1) + 10);
  const card2 = h.slice(h.lastIndexOf('<article', i2), h.indexOf('</article>', i2) + 10);
  return {
    openCards: (h.match(/class="card league-card open"/g) || []).length,
    newestFirst: i2 > -1 && i1 > -1 && i2 < i1,
    a1MemoEscaped: card1.includes('📝 오늘 20시 · 1차전 &lt;img src=x onerror=alert(1)&gt;'),
    rawXss: h.includes('<img src=x'),
    a2Memo: card2.includes('📝 오늘 21시'),
    a1Teams: card1.includes('정승용 / 임정현') && card1.includes('장지훈 / 원상돈') && card1.includes('예측중'),
    voteBtns: (h.match(/data-action="league-vote"/g) || []).length,
    resultToggles: (h.match(/data-action="league-result-toggle"/g) || []).length,
    deleteBtns: (h.match(/data-action="league-delete"/g) || []).length,
    emptyVotes: h.includes('아직 아무도 예측하지 않았어요'),
    meBar: h.includes('league-me-bar') && h.includes('투표할 내 이름을 선택하세요'),
    meOpts: (h.match(/<option value="b_/g) || []).length,
    rankFolded: h.includes('첫 매치 결과를 확정하면 예측왕 순위가 열려요!'),
    closedZero: h.includes('<span class="pill">0경기</span>'),
  };
})()''')
check('진행중 카드 2개 (최신 등록순: a2 → a1) · 카드마다 6개 투표 버튼 + 결과 입력 + 삭제', res['openCards'] == 2 and res['newestFirst'] and res['voteBtns'] == 12 and res['resultToggles'] == 2 and res['deleteBtns'] == 2 and res['a1Teams'] and res['emptyVotes'], res)
check('메모 표시 + XSS 이스케이프 (원시 <img 주입 없음)', res['a1MemoEscaped'] and res['a2Memo'] and not res['rawXss'], res)
check('내 이름 선택 바 (12명 옵션) · 예측 전까지 랭킹은 접힘 유지', res['meBar'] and res['meOpts'] == 12 and res['rankFolded'] and res['closedZero'], res)

before = ev("_fx.writes.length")
ctx.eval("_click('league-vote', { match: 'a1', pick: 'a:3:1' });")
flush()
res = ev(r'''(() => ({ toast: _toast(), writes: _fx.writes.length }))()''')
check('이름 선택 전 투표 → 안내만 (저장 안 함)', '먼저 내 이름' in res['toast'] and res['writes'] == before, res)

ctx.eval("_change('b_kdw');")
res = ev(r'''(() => ({ ls: localStorage.getItem('sc_my_player_v1'), toast: _toast(), view: _view() }))()''')
check('내 이름 저장 + 강동원으로 예측 중 표시', res['ls'] == 'b_kdw' and '강동원' in res['toast'] and 'league-me-set' in res['view'] and '<b>강동원</b>으로 예측 중' in res['view'] and 'league-me-bar' not in res['view'], res['ls'])

ctx.eval("_click('league-vote', { match: 'a1', pick: 'a:3:1' });")
flush()
res = ev(r'''(() => { const w = _fx.writes[_fx.writes.length - 1]; return { kind: w.kind, col: w.col, id: w.id, data: w.data, toast: _toast() }; })()''')
check('투표: updateDoc league_matches/a1 votes.b_kdw = a:3:1', res['kind'] == 'update' and res['col'] == 'league_matches' and res['id'] == 'a1' and res['data'] == {'votes.b_kdw': 'a:3:1'}, res)
check('투표 토스트 (강동원 → A 3:1)', '강동원' in res['toast'] and 'A 3:1' in res['toast'], res['toast'])

ctx.eval("_click('league-vote', { match: 'a1', pick: 'b:3:0' });")
flush()
res = ev(r'''(() => { const w = _fx.writes[_fx.writes.length - 1]; return { col: w.col, id: w.id, data: w.data }; })()''')
check('확정 전 예측 변경 → votes.b_kdw = b:3:0', res['col'] == 'league_matches' and res['id'] == 'a1' and res['data'] == {'votes.b_kdw': 'b:3:0'}, res)

a1_votes3 = {'b_kdw': 'a:3:1', 'b_ksn': 'b:3:2', 'b_ktw': 'a:3:0'}
open_docs[0]['data']['votes'] = a1_votes3
emit_league(open_docs)
res = ev(r'''(() => {
  const h = _view();
  const i = h.indexOf('data-match="a1"');
  const seg = h.slice(h.lastIndexOf('<article', i), h.indexOf('</article>', i));
  return {
    pct: seg.includes('A 2표 · 67%') && seg.includes('33% · 1표 B'),
    chips: seg.includes('>강동원: 3:1<') && seg.includes('>김성남: 3:2<') && seg.includes('>김태완: 3:0<'),
    selected: seg.includes('class="score-btn a on" data-action="league-vote" data-match="a1" data-pick="a:3:1"'),
    hint: seg.includes('현재 내 예측: <b class="a">A 3:1</b>'),
  };
})()''')
check('실시간 지지율 67% vs 33% + 투표자 칩 (이름: 스코어)', res['pct'] and res['chips'], res)
check('내 예측 버튼 선택 표시 + 현재 예측 안내', res['selected'] and res['hint'], res)

print('7) 결과 입력 → 확정 → 3/1/0 자동 채점 · 순위표 · 랭킹')
a1_votes = {'b_kdw': 'b:3:0', 'b_ksn': 'b:3:2', 'b_ktw': 'a:3:0', 'b_wsd': 'b:3:1'}
open_docs[0]['data']['votes'] = a1_votes
emit_league(open_docs)
ctx.eval("_click('league-result-toggle', { match: 'a1' });")
res = ev(r'''(() => {
  const h = _view();
  return {
    panel: h.includes('result-panel') && h.includes('결과 입력 닫기'),
    resultBtns: (h.match(/data-action="league-result"/g) || []).length,
    hasB31: h.includes('data-action="league-result" data-match="a1" data-pick="b:3:1"'),
  };
})()''')
check('결과 입력 펼침 → 6개 스코어 버튼', res['panel'] and res['resultBtns'] == 6 and res['hasB31'], res)
ctx.eval("_click('league-result', { match: 'a1', pick: 'b:3:1' });")
res = ev(r'''(() => {
  const m = _modal();
  return {
    title: m.includes('장지훈 / 원상돈 3:1 승리로 확정할까요'),
    teams: m.includes('정승용 / 임정현 vs 장지훈 / 원상돈'),
    memo: m.includes('오늘 20시 · 1차전 &lt;img src=x onerror=alert(1)&gt;'),
    rawXss: m.includes('<img src=x'),
    preview: m.includes('완벽 적중 1명') && m.includes('승리 적중 2명') && m.includes('오답 1명'),
    noAutoMatch: m.includes('자동 합산되지 않아요'),
    confirm: m.includes('결과 확정'),
  };
})()''')
check('결과 확정 확인 모달 (팀·메모 이스케이프·채점 미리보기 3/1/0)', res['title'] and res['teams'] and res['memo'] and not res['rawXss'] and res['preview'] and res['confirm'], res)
check('확인 모달에 개인 전적 미합산 안내', res['noAutoMatch'], res)

writes_before = ev("_fx.writes.length")
ctx.eval("_click('modal-ok');")
flush()
res = ev("(() => { const w = _fx.writes[_fx.writes.length - 1]; const matchWrites = _fx.writes.slice(" + str(writes_before) + ").filter(x => x.col === 'matches').length; return { kind: w.kind, col: w.col, id: w.id, data: w.data, matchWrites: matchWrites }; })()")
check('확정: updateDoc league_matches/a1 status=closed winner=b score=3:1', res['kind'] == 'update' and res['col'] == 'league_matches' and res['id'] == 'a1' and res['data']['status'] == 'closed' and res['data']['winner'] == 'b' and res['data']['score'] == '3:1' and res['data']['closedAtMs'] > 0 and res['data']['closedAt'] == {'__serverTimestamp': True}, res)
check('리그 결과는 matches(개인 전적)에 자동 합산 안 함', res['matchWrites'] == 0, res)

closed_docs = [
    {'id': 'a1', 'data': {'teamA': 't2', 'teamB': 't5', 'memo': a1_memo, 'status': 'closed', 'winner': 'b', 'score': '3:1', 'votes': a1_votes, 'createdAtMs': 2000, 'closedAtMs': 5000}},
    {'id': 'a2', 'data': {'teamA': 't3', 'teamB': 't4', 'memo': '오늘 21시', 'status': 'open', 'winner': '', 'score': '', 'votes': {}, 'createdAtMs': 3000}},
]
emit_league(closed_docs)
res = ev(r'''(() => {
  const h = _view();
  const standings = h.slice(h.indexOf('league-standings'), h.indexOf('league-rank'));
  const rank = h.slice(h.indexOf('league-rank'), h.indexOf('league-new-wrap'));
  const rowIdx = standings.indexOf('장지훈 / 원상돈');
  const rowT5 = standings.slice(standings.lastIndexOf('<div class="league-trow', rowIdx), standings.indexOf('</div>', rowIdx) + 6);
  const rowIdx2 = standings.indexOf('정승용 / 임정현');
  const rowT2 = standings.slice(standings.lastIndexOf('<div class="league-trow', rowIdx2), standings.indexOf('</div>', rowIdx2) + 6);
  const rIdx = rank.indexOf('원상돈');
  const rBlock = rank.slice(rank.lastIndexOf('<li class="oracle-row', rIdx), rank.indexOf('</li>', rIdx) + 5);
  const lIdx = rank.indexOf('김태완');
  const lBlock = rank.slice(rank.lastIndexOf('<li class="oracle-row', lIdx), rank.indexOf('</li>', lIdx) + 5);
  return {
    openCards: (h.match(/class="card league-card open"/g) || []).length,
    closedCount: h.includes('<span class="pill">1경기</span>'),
    closedCollapsed: !h.includes('id="leagueClosedBody"') && !h.includes('data-match="a1"'),
    openHasA2: h.includes('data-match="a2"'),
    t5Lead: rowT5.includes('league-trow lead') && rowT5.includes('lg-rank crown">👑') && rowT5.includes('lg-num w">1') && rowT5.includes('lg-num sets">3-1<small class="dplus">(+2)</small>') && rowT5.includes('lg-num played">1'),
    t2: rowT2.includes('lg-num l">1') && rowT2.includes('lg-num sets">1-3<small class="dminus">(-2)</small>'),
    rankFull: (rank.match(/class="oracle-row/g) || []).length === 12,
    rankNotFolded: !rank.includes('첫 매치 결과를 확정하면 예측왕 순위가 열려요!'),
    rankTop: rBlock.includes('oracle-row top') && rBlock.includes('rank-badge crown') && rBlock.includes('승부의 신') && rBlock.includes('완벽 3점 <b>1회</b>') && rBlock.includes('oracle-pts"><strong>3</strong>'),
    rankLast: lBlock.includes('oracle-row last') && lBlock.includes('꼴찌') && lBlock.includes('참여 1경기') && lBlock.includes('적중률 0%'),
    kdwHit: rank.includes('완벽 3점 <b>0회</b> · 승리 1점 <b>1회</b> · 적중률 100% · 참여 1경기'),
  };
})()''')
check('확정 후: 진행중 1개(a2) + 완료 1경기 아코디언은 여전히 접힘', res['openCards'] == 1 and res['openHasA2'] and res['closedCount'] and res['closedCollapsed'], res)
check('① 순위표 갱신: 장지훈/원상돈 1승 3-1 +2 (👑) / 정승용/임정현 1패 1-3 -2', res['t5Lead'] and res['t2'], res)
check('② 참여 1명 이상 → 랭킹 펼침: 12명 · 원상돈 3점 👑 · 김태완 💀 · 강동원 1점', res['rankFull'] and res['rankNotFolded'] and res['rankTop'] and res['rankLast'] and res['kdwHit'], res)

print('8) 완료된 매치 아코디언 접힘/펼침 + 채점 결과 + 되돌리기')
ctx.eval("_click('league-closed-toggle');")
res = ev(r'''(() => {
  const h = _view();
  const i = h.indexOf('data-match="a1"');
  const c1 = h.slice(h.lastIndexOf('<article', i), h.indexOf('</article>', i));
  return {
    expanded: /class="closed-acc-btn" data-action="league-closed-toggle" aria-expanded="true"/.test(h),
    body: h.includes('id="leagueClosedBody"') && h.includes('class="card league-card closed"'),
    closedState: c1.includes('league-state closed') && c1.includes('완료 3:1'),
    winB: c1.includes('lf-team b win') && c1.includes('lf-score">3') && c1.includes('lf-score">1') && !c1.includes('lf-team a win'),
    grades: c1.includes('강동원: 3:0<b class="grade">+1 ✓</b>') && c1.includes('원상돈: 3:1<b class="grade">+3 🎯</b>') && c1.includes('김태완: 3:0<b class="grade">0</b>') && c1.includes('김성남: 3:2<b class="grade">+1 ✓</b>'),
    noVote: !c1.includes('data-action="league-vote"') && !c1.includes('data-action="league-result-toggle"'),
    reopen: c1.includes('data-action="league-reopen" data-match="a1"') && c1.includes('↩ 결과 되돌리기'),
    foot: c1.includes('채점 완료 · 예측 4표'),
    memoEscaped: c1.includes('📝 오늘 20시 · 1차전 &lt;img src=x onerror=alert(1)&gt;'),
    rawXss: h.includes('<img src=x'),
    noDeleteOnClosed: !c1.includes('data-action="league-delete"'),
  };
})()''')
check('아코디언 펼침 → 완료 카드 표시 (완료 3:1 · B 승 · A 1 / B 3)', res['expanded'] and res['body'] and res['closedState'] and res['winB'], res)
check('개인별 채점 결과 (+3 🎯 / +1 ✓ / 0) + 예측 4표', res['grades'] and res['foot'], res)
check('완료 카드: 투표·결과 입력 숨김 · 삭제 버튼 없음 · 결과 되돌리기 버튼', res['noVote'] and res['reopen'] and res['noDeleteOnClosed'], res)
check('완료 카드 메모도 XSS 이스케이프', res['memoEscaped'] and not res['rawXss'], res)

ctx.eval("_click('league-closed-toggle');")
res = ev("(() => ({ collapsed: !_view().includes('id=\"leagueClosedBody\"') && _view().includes('aria-expanded=\"false\"') }))()")
check('아코디언 다시 탭 → 접힘', res['collapsed'], res)

ctx.eval("_click('league-closed-toggle'); _click('league-reopen', { match: 'a1' });")
res = ev("(() => ({ modal: _modal().includes('결과를 되돌릴까요'), detail: _modal().includes('정승용 / 임정현') && _modal().includes('재오픈') }))()")
check('결과 되돌리기 확인 모달', res['modal'] and res['detail'], res)
ctx.eval("_click('modal-ok');")
flush()
res = ev("(() => { const w = _fx.writes[_fx.writes.length - 1]; return { kind: w.kind, col: w.col, id: w.id, data: w.data }; })()")
check('되돌리기: updateDoc a1 status=open winner/score 빈값', res['kind'] == 'update' and res['col'] == 'league_matches' and res['id'] == 'a1' and res['data']['status'] == 'open' and res['data']['winner'] == '' and res['data']['score'] == '', res)

open_docs2 = [
    {'id': 'a1', 'data': {'teamA': 't2', 'teamB': 't5', 'memo': a1_memo, 'status': 'open', 'winner': '', 'score': '', 'votes': a1_votes, 'createdAtMs': 2000}},
    {'id': 'a2', 'data': {'teamA': 't3', 'teamB': 't4', 'memo': '오늘 21시', 'status': 'open', 'winner': '', 'score': '', 'votes': {}, 'createdAtMs': 3000}},
]
emit_league(open_docs2)
res = ev(r'''(() => {
  const h = _view();
  return {
    openCards: (h.match(/class="card league-card open"/g) || []).length,
    voteBtns: (h.match(/data-action="league-vote"/g) || []).length,
    votesKept: h.includes('>강동원: 3:0<') && h.includes('>원상돈: 3:1<'),
    closedZero: h.includes('<span class="pill">0경기</span>'),
    rankFoldedAgain: h.includes('첫 매치 결과를 확정하면 예측왕 순위가 열려요!'),
  };
})()''')
check('되돌린 후 예측중 복귀 · 투표 유지 · 완료 0경기 · 랭킹 다시 접힘', res['openCards'] == 2 and res['voteBtns'] == 12 and res['votesKept'] and res['closedZero'] and res['rankFoldedAgain'], res)

print('8-2) 메모 수정 + XSS')
ctx.eval("_click('league-memo-edit', { match: 'a2' });")
res = ev("(() => ({ input: _view().includes('id=\"leagueMemoInput\"'), editBox: _view().includes('league-memo-edit') && _view().includes('value=\"오늘 21시\"') }))()")
check('메모 수정 열기 → 기존 메모 채워진 입력란', res['input'] and res['editBox'], res)
ctx.eval("_input('leagueMemoInput', '  12/30  저녁 9시 · 점심내기 <img src=x onerror=alert(1)>  '); _click('league-memo-save', { match: 'a2' });")
flush()
xss_memo = '12/30 저녁 9시 · 점심내기 <img src=x onerror=alert(1)>'
res = ev("(() => { const w = _fx.writes[_fx.writes.length - 1]; return { kind: w.kind, col: w.col, id: w.id, memo: w.data.memo, toast: _toast() }; })()")
check('메모 저장: 공백 정리 + updateDoc league_matches/a2 memo', res['kind'] == 'update' and res['col'] == 'league_matches' and res['id'] == 'a2' and res['memo'] == xss_memo, res)
open_docs3 = json.loads(json.dumps(open_docs2))
open_docs3[1]['data']['memo'] = xss_memo
emit_league(open_docs3)
res = ev("(() => ({ memo: _view().includes('league-memo\">📝 12/30 저녁 9시'), escaped: _view().includes('&lt;img src=x onerror=alert(1)&gt;'), raw: _view().includes('<img src=x') }))()")
check('메모 표시 + XSS 이스케이프', res['memo'] and res['escaped'] and not res['raw'], res)
ctx.eval("_click('league-memo-edit', { match: 'a2' }); _click('league-memo-cancel');")
res = ev("(() => ({ closed: !_view().includes('id=\"leagueMemoInput\"') }))()")
check('메모 수정 취소', res['closed'], res)

print('9) 잘못 올린 매치 삭제 (2회 탭) · 완료 매치 삭제 차단 · 재시드 안 됨')
del_before = ev("_fx.writes.filter(w => w.kind === 'deleteDoc').length")
ctx.eval("_click('league-delete', { match: 'a2' });")
res = ev("(() => ({ armed: _view().includes('한 번 더 탭!'), deletes: _fx.writes.filter(w => w.kind === 'deleteDoc').length }))()")
check('진행중 매치 삭제 첫 탭: 무장만 (삭제 안 됨)', res['armed'] and res['deletes'] == del_before, res)
ctx.eval("_click('league-delete', { match: 'a2' });")
flush()
res = ev("(() => { const w = _fx.writes[_fx.writes.length - 1]; return { kind: w.kind, col: w.col, id: w.id, toast: _toast(), armed: _view().includes('한 번 더 탭!') }; })()")
check('두 번째 탭: deleteDoc league_matches/a2 (누구나 정리 가능)', res['kind'] == 'deleteDoc' and res['col'] == 'league_matches' and res['id'] == 'a2' and not res['armed'], res)

closed_a3 = {'id': 'a3', 'data': {'teamA': 't1', 'teamB': 't3', 'memo': '', 'status': 'closed', 'winner': 'a', 'score': '3:0', 'votes': {'b_kdw': 'a:3:0'}, 'createdAtMs': 1000}}
emit_league([open_docs3[0], closed_a3])
ctx.eval("_click('league-closed-toggle'); _click('league-delete', { match: 'a3' });")
flush()
res = ev("(() => ({ toast: _toast(), deletes: _fx.writes.filter(w => w.kind === 'deleteDoc' && w.col === 'league_matches' && w.id === 'a3').length }))()")
check('완료된 매치는 삭제 차단 (되돌리기 안내 · deleteDoc 없음)', '완료된 매치' in res['toast'] and res['deletes'] == 0, res)

batches_before = ev("_fx.batches.length")
writes_before = ev("_fx.writes.length")
emit_league([])
res = ev("(() => ({ batches: _fx.batches.length, writes: _fx.writes.length, leagueWritesDelta: _fx.writes.length - " + str(writes_before) + ", emptyState: _view().includes('아직 열린 매치가 없어요'), closedZero: _view().includes('<span class=\"pill\">0경기</span>') }))()")
check('빈 league_matches(재오픈) → 자동 시드 다시 안 생김 · 빈 상태 유지', res['batches'] == batches_before and res['leagueWritesDelta'] == 0 and res['emptyState'] and res['closedZero'], res)

print('9) 선수 추가 / 삭제 + XSS 방어 (리그 투표자 칩 포함)')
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
res = ev("(() => ({ xss: _view().includes('<img src=x') }))()")
check('악성 이름이 HTML로 주입되지 않음 (escapeHtml)', not res['xss'], res['xss'])
ctx.eval("_click('tab', { tab: 'oracle' });")
emit_league([{'id': 'x1', 'data': {'teamA': 't1', 'teamB': 't3', 'memo': '', 'status': 'open', 'winner': '', 'score': '', 'votes': {'u_test1': 'a:3:0'}, 'createdAtMs': 1000}}])
res = ev("(() => ({ escaped: _view().includes('&lt;img src=x onerror=alert(1)&gt;: 3:0'), raw: _view().includes('<img src=x') }))()")
check('리그 투표자 칩에서도 악성 이름 이스케이프', res['escaped'] and not res['raw'], res)
ctx.eval("_click('tab', { tab: 'players' });")
ctx.eval("_click('delete-player', { id: 'u_test1' });")
res = ev("(() => ({ modal: _modal().includes('선수를 삭제할까요') }))()")
check('선수 삭제 확인 모달', res['modal'], res)
ctx.eval("_click('modal-ok');")
flush()
res = ev("(() => { const w = _fx.writes[_fx.writes.length - 1]; return { kind: w.kind, col: w.col, id: w.id }; })()")
check('선수 삭제 deleteDoc', res['kind'] == 'deleteDoc' and res['col'] == 'players' and res['id'] == 'u_test1', res)

print('10) 규칙 복사 + 연결 오류 상태')
ctx.eval("_click('copy-rules');")
flush()
res = ev("(() => ({ toast: _toast(), rulesHasLeague: SCLogic && true, view: _view() }))()")
check('규칙 복사 토스트', '복사' in res['toast'], res['toast'])
res = ev("(() => ({ leagueRule: _view().includes('league_matches') && _view().includes('validLeagueMatch') && _view().includes('v4 · 5팀 자유 매치') && _view().includes('allow delete: if true;') }))()")
check('규칙 박스에 v4 league_matches(삭제 허용 포함) 규칙 포함', res['leagueRule'], res)
ctx.eval("_fx.snap.players.errCb({ code: 'permission-denied' });")
flush()
res = ev("(() => ({ conn: _els.connPill.className, text: _els.connText.textContent, banner: _els.connBanner.innerHTML }))()")
check('오류 상태 표시 (연결 오류 pill + 배너)', res['conn'].endswith('err') and res['text'] == '연결 오류' and '규칙' in res['banner'], res)

print()
if failures:
    print('FAILED:', len(failures), failures)
    sys.exit(1)
print('ALL APP SMOKE TESTS PASSED ✅')
