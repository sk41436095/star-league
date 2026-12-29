#!/usr/bin/env python3
"""logic.js 검증 스크립트 (python3 tools/test_logic.py)

- 초기 12명 데이터 합계 검증: 무한 148/148, 헌터 287/287, 종합 435/435
- 전적 계산 / 랭킹 / 배당 / 투표 집계 / 예측왕 랭킹 / 입력 검증 단위 테스트
QuickJS(pip install quickjs)가 필요합니다.
"""
import json
import re
import os
import sys

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
logic_src = open(os.path.join(ROOT, 'logic.js'), encoding='utf-8').read()

ctx = quickjs.Context()
ctx.eval(logic_src)

failures = []


def check(name, cond, detail=''):
    if cond:
        print(f'  PASS  {name}')
    else:
        failures.append(name)
        print(f'  FAIL  {name}  {detail}')


def ev(js):
    return ctx.eval('JSON.stringify(' + js + ')')


print('1) 초기 12명 데이터 합계')
res = json.loads(ev('''
(() => {
  const L = globalThis.SCLogic;
  const players = L.SEED_PLAYERS.map((p, i) => ({ id: p.code, ...p }));
  const stats = L.computeStats(players, []);
  return {
    count: players.length,
    inf: stats.totals.inf,
    hunter: stats.totals.hunter,
    all: stats.totals.all,
    perPlayer: players.map(p => ({ name: p.name, code: p.code, infW: p.inf.w, infL: p.inf.l, hW: p.hunter.w, hL: p.hunter.l })),
  };
})()
'''))
check('선수 12명', res['count'] == 12)
check('무한 148승 148패', res['inf']['w'] == 148 and res['inf']['l'] == 148, res['inf'])
check('헌터 287승 287패', res['hunter']['w'] == 287 and res['hunter']['l'] == 287, res['hunter'])
check('종합 435승 435패', res['all']['w'] == 435 and res['all']['l'] == 435, res['all'])
expected_codes = ['b_kdw', 'b_kdg', 'b_ksn', 'b_ktw', 'b_bdh', 'b_wsd', 'b_ijh', 'b_jjh', 'b_jsy', 'b_jes', 'b_jsb', 'b_cjh']
check('선수 코드 순서 일치', [p['code'] for p in res['perPlayer']] == expected_codes)
expected_rows = {
    '강동원': (12, 12, 26, 32), '강동균': (10, 14, 23, 19), '김성남': (14, 15, 34, 21), '김태완': (11, 12, 22, 21),
    '백동협': (18, 15, 25, 33), '원상돈': (10, 8, 18, 9), '임정현': (16, 10, 26, 26), '장지훈': (11, 16, 28, 21),
    '정승용': (18, 10, 24, 32), '지은석': (17, 18, 39, 32), '진성범': (9, 13, 15, 29), '최진호': (2, 5, 7, 12),
}
for p in res['perPlayer']:
    row = (p['infW'], p['infL'], p['hW'], p['hL'])
    check(f"{p['name']} {row}", expected_rows.get(p['name']) == row)

print('2) 전적 계산 + 경기 반영/삭제')
res = json.loads(ev('''
(() => {
  const L = globalThis.SCLogic;
  const players = L.SEED_PLAYERS.map(p => ({ id: p.code, ...p }));
  const matches = [
    { id: 'm1', map: 'hunter', winners: ['b_kdw'], losers: ['b_cjh'], memo: 'test' },
    { id: 'm2', map: 'inf', winners: ['b_kdw', 'b_ksn'], losers: ['b_cjh', 'b_kdg'], memo: '팀전' },
  ];
  const stats = L.computeStats(players, matches);
  const kdw = stats.byId['b_kdw'];
  const cjh = stats.byId['b_cjh'];
  const rankedAll = L.rankPlayers(players, stats, 'all');
  const rankedHunter = L.rankPlayers(players, stats, 'hunter');
  const statsNoMatch = L.computeStats(players, []);
  return {
    kdwHunter: kdw.hunter, kdwInf: kdw.inf, kdwAll: kdw.all,
    cjhHunter: cjh.hunter, cjhInf: cjh.inf,
    totalsHunter: stats.totals.hunter, totalsInf: stats.totals.inf,
    matchCount: stats.matchCount,
    topAll: rankedAll[0].id, topAllRank: rankedAll[0].rank,
    topHunter: rankedHunter[0].id,
    rankCount: rankedAll.length,
    kdwAllAfterNoMatch: statsNoMatch.byId['b_kdw'].all,
  };
})()
'''))
check('헌터 승 +1', res['kdwHunter']['w'] == 27 and res['kdwHunter']['l'] == 32)
check('무한 승/패 반영', res['kdwInf']['w'] == 13 and res['kdwInf']['l'] == 12)
check('종합 = 헌터+무한', res['kdwAll']['w'] == res['kdwHunter']['w'] + res['kdwInf']['w'] and res['kdwAll']['l'] == res['kdwHunter']['l'] + res['kdwInf']['l'])
check('패배 반영', res['cjhHunter']['l'] == 13 and res['cjhInf']['l'] == 6)
check('경기 후에도 합계 승=패', res['totalsHunter']['w'] == res['totalsHunter']['l'] and res['totalsInf']['w'] == res['totalsInf']['l'])
check('matchCount', res['matchCount'] == 2)
check('종합 1위 원상돈(62.2%)', res['topAll'] == 'b_wsd' and res['topAllRank'] == 1, res['topAll'])
check('헌터 1위 원상돈(66.7%)', res['topHunter'] == 'b_wsd', res['topHunter'])
check('랭킹 12명', res['rankCount'] == 12)
check('기준 stats 독립(불변)', res['kdwAllAfterNoMatch']['w'] == 38 and res['kdwAllAfterNoMatch']['l'] == 44)

print('3) 팀 평균 승률 + 배당 계산')
res = json.loads(ev('''
(() => {
  const L = globalThis.SCLogic;
  const players = L.SEED_PLAYERS.map(p => ({ id: p.code, ...p }));
  const S = L.computeStats(players, []);
  const rA = L.teamWinRate(['b_kdw'], S, 'hunter');   // 26/58 = 0.4483
  const rB = L.teamWinRate(['b_wsd'], S, 'hunter');   // 18/27 = 0.6667
  const odds1 = L.calcOdds(rA, rB);
  const oddsEqual = L.calcOdds(0.5, 0.5);
  const oddsClose = L.calcOdds(0.51, 0.50);
  const oddsBig = L.calcOdds(0.70, 0.30);
  const oddsMid = L.calcOdds(0.55, 0.45);
  const oddsZero = L.calcOdds(0.40, 0.35); // 호각 아님(5%p)
  const unknown = L.teamWinRate([], S, 'hunter');
  const unknownPlayer = L.teamWinRate(['nope'], S, 'hunter');
  const zeroGames = L.teamWinRate(['newbie'], L.computeStats([{ id: 'newbie', hunter: {w:0,l:0}, inf:{w:0,l:0} }], []), 'hunter');
  return { rA, rB, odds1, oddsEqual, oddsClose, oddsBig, oddsMid, oddsZero, unknown, unknownPlayer, zeroGames,
           texts: [L.pctText(rA), L.rateText(S.byId['b_kdw'].hunter), L.roleLabel('fav'), L.roleLabel('dog'), L.roleLabel('even')] };
})()
'''))
check('헌터 팀 승률 a (0.4483)', abs(res['rA'] - 26 / 58) < 1e-9, res['rA'])
check('헌터 팀 승률 b (0.6667)', abs(res['rB'] - 18 / 27) < 1e-9, res['rB'])
check('정배 B +10점', res['odds1']['B'] == {'points': 10, 'role': 'fav'} and res['odds1']['A']['role'] == 'dog', res['odds1'])
check('언더독 A 15~25점', 15 <= res['odds1']['A']['points'] <= 25, res['odds1']['A'])
check('차이 0.2184 → 언더독 26? clamp 25', res['odds1']['A']['points'] == 25, res['odds1']['A'])
check('호각 양쪽 +12', res['oddsEqual']['A']['points'] == 12 and res['oddsEqual']['B']['points'] == 12)
check('차이 1%p도 호각', res['oddsClose']['A']['role'] == 'even')
check('0.70 vs 0.30 → 언더독 25', res['oddsBig']['B']['points'] == 25 and res['oddsBig']['A']['points'] == 10, res['oddsBig'])
check('0.55 vs 0.45 → 언더독 18', res['oddsMid']['B']['points'] == 18, res['oddsMid'])
check('0.40 vs 0.35 → 언더독 15', res['oddsZero']['B']['points'] == 15, res['oddsZero'])
check('빈 팀 null', res['unknown'] is None)
check('없는 선수 50%', res['unknownPlayer'] == 0.5)
check('0전 선수 50%', res['zeroGames'] == 0.5)
check('포맷 텍스트', res['texts'] == ['44.8%', '44.8%', '정배', '언더독', '호각'], res['texts'])

print('4) 승부의 신 투표 집계 / 마감 결과 / 예측왕 랭킹')
res = json.loads(ev('''
(() => {
  const L = globalThis.SCLogic;
  const players = L.SEED_PLAYERS.map(p => ({ id: p.code, ...p }));
  const valid = new Set(players.map(p => p.id));
  const preds = [
    {
      id: 'p1', status: 'closed', result: 'A', closedAtMs: 1000,
      odds: { A: { points: 10, role: 'fav' }, B: { points: 18, role: 'dog' } },
      votes: { b_kdw: 'A', b_ksn: 'B', b_ktw: 'A', b_wsd: 'B', ghost: 'A' },
    },
    {
      id: 'p2', status: 'closed', result: 'B', closedAtMs: 2000,
      odds: { A: { points: 10, role: 'fav' }, B: { points: 22, role: 'dog' } },
      votes: { b_kdw: 'B', b_ksn: 'B', b_ktw: 'A' },
    },
    {
      id: 'p3', status: 'open', result: null, createdAtMs: 3000, votes: { b_kdw: 'A', b_ksn: 'B' },
    },
  ];
  const openCounts = L.voteCounts(preds[2], valid);
  const closedCounts = L.voteCounts(preds[0], valid); // ghost 제외
  const outcome = L.predictionOutcome(preds[0]);
  const board = L.computeOracleRanking(players, preds);
  return { openCounts, closedCounts, outcome, board: board.slice(0, 5), totalBoard: board.length,
           kdw: board.find(r => r.id === 'b_kdw'), ksn: board.find(r => r.id === 'b_ksn'),
           ktw: board.find(r => r.id === 'b_ktw') };
})()
'''))
check('open 투표 1:1', res['openCounts']['A'] == 1 and res['openCounts']['B'] == 1 and res['openCounts']['pctA'] == 50 and res['openCounts']['pctB'] == 50)
check('삭제된 선수 ghost 표 제외', res['closedCounts']['A'] == 2 and res['closedCounts']['B'] == 2 and res['closedCounts']['total'] == 4)
check('적중자 계산 p1 (ghost 포함 3명)', len(res['outcome']['correct']) == 3 and res['outcome']['correct'][0]['points'] == 10 and len(res['outcome']['wrong']) == 2)
check('강동원 10 + 22 = 32점, 2/2 적중, 연속 2', res['kdw']['points'] == 32 and res['kdw']['hits'] == 2 and res['kdw']['attempts'] == 2 and res['kdw']['streak'] == 2 and res['kdw']['bestStreak'] == 2, res['kdw'])
check('김성남 p1 빗나감 p2 적중(+22) → 22점 1/2 연속 1', res['ksn']['points'] == 22 and res['ksn']['hits'] == 1 and res['ksn']['attempts'] == 2 and res['ksn']['streak'] == 1 and res['ksn']['bestStreak'] == 1, res['ksn'])
check('김태완 p1 적중(+10) p2 빗나감 → 10점 1/2', res['ktw']['points'] == 10 and res['ktw']['hits'] == 1 and res['ktw']['attempts'] == 2 and res['ktw']['streak'] == 0 and res['ktw']['bestStreak'] == 1, res['ktw'])
check('예측왕 1위 강동원', res['board'][0]['id'] == 'b_kdw' and res['board'][0]['rank'] == 1)
check('랭킹 인원 12명', res['totalBoard'] == 12)

print('5) 입력 검증 / 유틸')
res = json.loads(ev(r'''
(() => {
  const L = globalThis.SCLogic;
  return {
    v1: L.validateNewMatch('hunter', [], ['b_kdw']),
    v2: L.validateNewMatch('hunter', ['b_kdw'], []),
    v3: L.validateNewMatch('hunter', ['b_kdw'], ['b_kdw']),
    v4: L.validateNewMatch('hunter', ['b_kdw', 'b_ksn'], ['b_cjh']),
    v5: L.validateNewMatch('bad', ['b_kdw'], ['b_cjh']),
    p1: L.validateNewPrediction('inf', ['b_kdw'], []),
    p2: L.validateNewPrediction('inf', ['b_kdw'], ['b_kdw']),
    p3: L.validateNewPrediction('inf', ['b_kdw'], ['b_ksn']),
    esc: L.escapeHtml('<img src=x onerror="alert(1)">&\'`'),
    name: L.cleanName('  김  철   수  '),
    when1: L.formatWhen(1000000, 1000000 + 30 * 1000),
    when2: L.formatWhen(1000000, 1000000 + 5 * 60 * 1000),
    when3: L.formatWhen(1000000, 1000000 + 3 * 3600 * 1000),
    when4: L.formatWhen(1000000, 1000000 + 30 * 3600 * 1000),
    when5: L.formatWhen(0, 1000000),
    id1: L.genId('u_'),
    sort: L.sortPlayers([{ id: 'b', name: 'B', order: 2 }, { id: 'a', name: 'A', order: 1 }, { id: 'c', name: 'C' }]).map(p => p.id),
    unk: L.safeMapKey('weird'),
    seedCopy: L.computeStats(L.SEED_PLAYERS.map(p => ({ id: p.code, ...p })), []).totals.all,
  };
})()
'''))
check('빈 승리팀 거부', '승리팀' in res['v1'])
check('빈 패배팀 거부', '패배팀' in res['v2'])
check('중복 선수 거부', '동시에' in res['v3'])
check('정상 경기 통과', res['v4'] == '')
check('잘못된 맵 거부', res['v5'] != '')
check('예측 빈 팀 거부', res['p1'] != '' and res['p2'] != '')
check('정상 예측 통과', res['p3'] == '')
check('XSS 이스케이프', res['esc'] == '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;&amp;&#39;&#96;', res['esc'])
check('이름 정리', res['name'] == '김 철 수', repr(res['name']))
check('시간 포맷', (res['when1'], res['when2'], res['when3'], res['when4']) == ('방금 전', '5분 전', '3시간 전', '어제'), (res['when1'], res['when2'], res['when3'], res['when4']))
check('시간 0 → 빈 문자열', res['when5'] == '')
check('genId prefix', res['id1'].startswith('u_') and len(res['id1']) > 8)
check('정렬 order 없음은 뒤로', res['sort'] == ['a', 'b', 'c'], res['sort'])
check('safeMapKey unknown → null', res['unk'] is None)
check('SEED 불변', res['seedCopy']['w'] == 435 and res['seedCopy']['l'] == 435)

print('6) v2 빠른 기록 도우미 (메모 칩 / 리매치 / 최신 경기)')
res = json.loads(ev(r'''
(() => {
  const L = globalThis.SCLogic;
  const matches = [
    { id: 'old', map: 'hunter', winners: ['b_kdw'], losers: ['b_cjh'], createdAtMs: 1000 },
    { id: 'new', map: 'inf', winners: ['b_ksn', 'b_dead'], losers: ['b_kdg'], createdAt: { seconds: 2 } },
    { id: 'bad', map: 'weird', winners: ['b_kdw'], losers: ['b_cjh'], createdAtMs: 99999 },
  ];
  const latest = L.latestMatch(matches);
  const valid = new Set(['b_kdw', 'b_cjh', 'b_ksn', 'b_kdg']);
  const same = L.rematchFrom(latest, valid, false);
  const swapped = L.rematchFrom(latest, valid, true);
  return {
    chips: L.MEMO_CHIPS,
    c1: L.applyMemoChip('', '점심내기'),
    c2: L.applyMemoChip('점심내기', '점심내기'),
    c3: L.applyMemoChip('점심내기 1:1', '커피내기'),
    c4: L.applyMemoChip('  복수전  ', '복수전'),
    c5: L.applyMemoChip('역전승', ''),
    latestId: latest ? latest.id : null,
    same: same,
    swapped: swapped,
    none: L.rematchFrom(null, valid, false),
    badMap: L.rematchFrom({ map: 'weird', winners: ['b_kdw'], losers: ['b_cjh'] }, valid, false),
    noValid: L.rematchFrom(latest, new Set([]), false),
  };
})()
'''))
check('메모 칩 6종', res['chips'] == ['점심내기', '커피내기', '복수전', '역전승', '명승부', '연습전'], res['chips'])
check('칩 탭 → 메모 채움', res['c1'] == '점심내기')
check('같은 칩 다시 탭 → 비움', res['c2'] == '')
check('다른 글자 있으면 교체', res['c3'] == '커피내기')
check('앞뒤 공백 같은 칩 → 비움', res['c4'] == '')
check('빈 칩은 무시', res['c5'] == '역전승')
check('최신 경기 = createdAt.seconds 포함 new (잘못된 맵 제외)', res['latestId'] == 'new', res['latestId'])
check('방금 멤버 그대로 (삭제 선수 제외)', res['same'] == {'map': 'inf', 'winners': ['b_ksn'], 'losers': ['b_kdg']}, res['same'])
check('승·패 뒤집기', res['swapped'] == {'map': 'inf', 'winners': ['b_kdg'], 'losers': ['b_ksn']}, res['swapped'])
check('경기 없음 → null', res['none'] is None)
check('잘못된 맵 → null', res['badMap'] is None)
check('유효 선수 없으면 빈 팀', res['noValid'] == {'map': 'inf', 'winners': [], 'losers': []}, res['noValid'])

print('7) Service Worker 캐시 버전 v4 + 보안 규칙 동기화')
sw_src = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
check('CACHE_NAME = star-league-shell-v4', "const CACHE_NAME = 'star-league-shell-v4';" in sw_src)
rules_src = open(os.path.join(ROOT, 'firestore.rules'), encoding='utf-8').read()
app_src = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
_m = re.search(r"const RULES_TEXT = `([\s\S]*?)`;", app_src)
rules_text = _m.group(1) if _m else ''
check('RULES_TEXT == firestore.rules (바이트 동일)', rules_text == rules_src, (len(rules_text), len(rules_src)))
_lm = re.search(r"match /league_matches/\{matchId\} \{[\s\S]*?\}", rules_src)
_rule_block = _lm.group(0) if _lm else ''
check('league_matches delete 허용', 'allow delete: if true;' in _rule_block, _rule_block)
check('league_matches create, update validLeagueMatch', 'allow create, update: if validLeagueMatch(request.resource.data);' in _rule_block, _rule_block)
app_body = app_src[:_m.start()] + app_src[_m.end():]
check('app.js 자동 시드(ensureLeagueSeed / buildLeagueSchedule / league_seed) 완전 제거',
      'ensureLeagueSeed' not in app_body and 'buildLeagueSchedule' not in app_body and 'league_seed' not in app_body)
check('app.js 에 l1~l10 자동 시드 잔재 없음', "doc(db, 'league_matches', m.id)" not in app_body and 'count: 10' not in app_body)

print('8) v4 승부의 신 · 확정 5팀 + 자유 매치 검증/정렬')
res = json.loads(ev("""
(() => {
  const L = globalThis.SCLogic;
  const teams = L.LEAGUE_TEAMS;
  const v = {
    emptyA: L.validateNewLeagueMatch('', 't5'),
    emptyB: L.validateNewLeagueMatch('t2', ''),
    same: L.validateNewLeagueMatch('t2', 't2'),
    badA: L.validateNewLeagueMatch('x', 't5'),
    badB: L.validateNewLeagueMatch('t2', 't9'),
    ok1: L.validateNewLeagueMatch('t2', 't5'),
    ok2: L.validateNewLeagueMatch('t5', 't2'),
  };
  const m1 = L.cleanLeagueMemo('  오늘  20시 · 1차전  ');
  const m2 = L.cleanLeagueMemo(null);
  const mLong = L.cleanLeagueMemo('가'.repeat(100));
  const sorted = L.sortLeagueMatches([
    { id: 'a', createdAtMs: 1000 },
    { id: 'c', createdAtMs: 3000 },
    { id: 'b', createdAtMs: 2000 },
    { id: 'd', createdAt: { seconds: 2.5 } },
    { id: 'e' },
  ]).map(m => m.id);
  const tie = L.sortLeagueMatches([
    { id: 'x2', createdAtMs: 1000 },
    { id: 'x1', createdAtMs: 1000 },
  ]).map(m => m.id);
  return {
    teams, v, m1, m2, mLong, long80: mLong.length, sorted, tie,
    buildScheduleGone: typeof L.buildLeagueSchedule === 'undefined',
    filterLabelGone: typeof L.LEAGUE_FILTER_LABEL === 'undefined',
    created: [L.leagueCreatedMs({ createdAtMs: 5000 }), L.leagueCreatedMs({ createdAt: { seconds: 3 } }), L.leagueCreatedMs(null)],
    options: L.LEAGUE_SCORE_OPTIONS,
    teamNames: teams.map(t => L.leagueTeamName(t.id)),
    unknown: L.leagueTeamName('nope'),
  };
})()
"""))
check('확정 5팀 구성', [(t['id'], t['name'], t['playerIds']) for t in res['teams']] == [
    ('t1', '김성남 / 진성범', ['b_ksn', 'b_jsb']),
    ('t2', '정승용 / 임정현', ['b_jsy', 'b_ijh']),
    ('t3', '강동원 / 백동협', ['b_kdw', 'b_bdh']),
    ('t4', '강동균 / 지은석', ['b_kdg', 'b_jes']),
    ('t5', '장지훈 / 원상돈', ['b_jjh', 'b_wsd']),
], res['teams'])
check('팀A 미선택 거부', '팀A' in res['v']['emptyA'], res['v']['emptyA'])
check('팀B 미선택 거부', '팀B' in res['v']['emptyB'], res['v']['emptyB'])
check('같은 팀 중복 매치 거부', res['v']['same'] != '' and '같은 팀' in res['v']['same'], res['v']['same'])
check('없는 팀 ID 거부', res['v']['badA'] != '' and res['v']['badB'] != '', res['v'])
check('서로 다른 두 팀 통과 (순서 무관)', res['v']['ok1'] == '' and res['v']['ok2'] == '', res['v'])
check('메모 정리 (공백 정리 + trim)', res['m1'] == '오늘 20시 · 1차전', repr(res['m1']))
check('빈 메모 → 빈 문자열', res['m2'] == '', repr(res['m2']))
check('메모 최대 80자', res['long80'] == 80, res['long80'])
check('최신 등록순 정렬 (createdAtMs/createdAt.seconds/없음 마지막)', res['sorted'] == ['c', 'd', 'b', 'a', 'e'], res['sorted'])
check('같은 시각이면 id 내림차순', res['tie'] == ['x2', 'x1'], res['tie'])
check('leagueCreatedMs 계산', res['created'] == [5000, 3000, 0], res['created'])
check('10경기 자동 대진 빌더 제거', res['buildScheduleGone'] and res['filterLabelGone'])
check('투표 선택지 6개', res['options'] == ['a:3:0', 'a:3:1', 'a:3:2', 'b:3:0', 'b:3:1', 'b:3:2'], res['options'])
check('팀 이름 조회 + unknown', res['teamNames'] == ['김성남 / 진성범', '정승용 / 임정현', '강동원 / 백동협', '강동균 / 지은석', '장지훈 / 원상돈'] and res['unknown'] == '—', res['teamNames'])

print('9) v4 승부의 신 · 3점/1점/0점 채점 + 팀 순위표 + 예측왕 랭킹')
res = json.loads(ev('''
(() => {
  const L = globalThis.SCLogic;
  const players = L.SEED_PLAYERS.map(p => ({ id: p.code, ...p }));
  const valid = new Set(players.map(p => p.id));
  const closed = (winner, score) => ({ status: 'closed', winner, score });
  // 채점 단위
  const g1 = L.gradeLeaguePick('a:3:0', closed('a', '3:0'));
  const g2 = L.gradeLeaguePick('a:3:1', closed('a', '3:0'));
  const g3 = L.gradeLeaguePick('b:3:2', closed('a', '3:2'));
  const g4 = L.gradeLeaguePick('b:3:1', closed('b', '3:1'));
  const g5 = L.gradeLeaguePick('b:3:0', closed('b', '3:1'));
  const gOpen = L.gradeLeaguePick('a:3:0', { status: 'open', winner: '', score: '' });
  const gBadPick = L.gradeLeaguePick('a:2:0', closed('a', '3:0'));
  const pOk = L.parseLeaguePick('a:3:2');
  const pBad = L.parseLeaguePick('a:4:2');
  const lineB = L.leagueScoreLine({ status: 'closed', winner: 'b', score: '3:1' });
  const lineA = L.leagueScoreLine({ status: 'closed', winner: 'a', score: '3:0' });
  const lineOpen = L.leagueScoreLine({ status: 'open', winner: '', score: '' });
  const label = L.leaguePickLabel('b:3:2');
  const cnt = L.leagueVoteCounts({ votes: { b_kdw: 'a:3:0', b_ksn: 'b:3:1', b_ktw: 'b:3:2', ghost: 'a:3:0', bad: 'zzz' } }, valid);
  return { g1, g2, g3, g4, g5, gOpen, gBadPick, pOk, pBad, lineB, lineA, lineOpen, label, cnt,
           options: L.LEAGUE_SCORE_OPTIONS };
})()
'''))
check('스코어까지 정확 → 3점', res['g1'] == {'points': 3, 'sideCorrect': True, 'exact': True}, res['g1'])
check('승리만 맞추면 1점', res['g2'] == {'points': 1, 'sideCorrect': True, 'exact': False} and res['g5'] == {'points': 1, 'sideCorrect': True, 'exact': False}, res['g2'])
check('승리 못 맞히면 0점', res['g3'] == {'points': 0, 'sideCorrect': False, 'exact': False}, res['g3'])
check('B팀 승리 3:1 정확 적중 3점', res['g4'] == {'points': 3, 'sideCorrect': True, 'exact': True}, res['g4'])
check('종료 전 경기 / 잘못된 pick → null', res['gOpen'] is None and res['gBadPick'] is None)
check('pick 파싱', res['pOk'] == {'side': 'a', 'winnerGames': 3, 'loserGames': 2, 'score': '3:2'} and res['pBad'] is None, res['pOk'])
check('점수 표시 A/B 관점 (B 3:1 → A1:B3)', res['lineB'] == {'a': 1, 'b': 3} and res['lineA'] == {'a': 3, 'b': 0} and res['lineOpen'] is None, (res['lineB'], res['lineA']))
check('픽 라벨', res['label'] == 'B 3:2', res['label'])
check('투표 선택지 6개', res['options'] == ['a:3:0', 'a:3:1', 'a:3:2', 'b:3:0', 'b:3:1', 'b:3:2'], res['options'])
check('투표 집계 (ghost 제외 · 1:2 → 33/67)', res['cnt']['A'] == 1 and res['cnt']['B'] == 2 and res['cnt']['total'] == 3 and res['cnt']['pctA'] == 33 and res['cnt']['pctB'] == 67, res['cnt'])

res = json.loads(ev('''
(() => {
  const L = globalThis.SCLogic;
  const res = [
    { id: 'l1', status: 'closed', teamA: 't2', teamB: 't5', winner: 'b', score: '3:1' },
    { id: 'l2', status: 'closed', teamA: 't3', teamB: 't4', winner: 'a', score: '3:0' },
    { id: 'l3', status: 'closed', teamA: 't1', teamB: 't5', winner: 'a', score: '3:2' },
    { id: 'l4', status: 'closed', teamA: 't2', teamB: 't3', winner: 'b', score: '3:0' },
    { id: 'l5', status: 'closed', teamA: 't1', teamB: 't4', winner: 'b', score: '3:1' },
    { id: 'l6', status: 'closed', teamA: 't3', teamB: 't5', winner: 'a', score: '3:1' },
    { id: 'l7', status: 'closed', teamA: 't1', teamB: 't3', winner: 'b', score: '3:2' },
    { id: 'l8', status: 'closed', teamA: 't2', teamB: 't4', winner: 'a', score: '3:2' },
    { id: 'l9', status: 'closed', teamA: 't1', teamB: 't2', winner: 'a', score: '3:0' },
    { id: 'l10', status: 'open', teamA: 't4', teamB: 't5', winner: '', score: '' },
  ];
  const table = L.computeLeagueStandings(res);
  // 다득점(세트 득점) 타이브레이크: t1(gw4) vs t2(gw3), 승수·득실 동일
  const tie = L.computeLeagueStandings([
    { status: 'closed', teamA: 't1', teamB: 't5', winner: 'a', score: '3:1' },
    { status: 'closed', teamA: 't1', teamB: 't4', winner: 'b', score: '3:1' },
    { status: 'closed', teamA: 't2', teamB: 't5', winner: 'a', score: '3:0' },
    { status: 'closed', teamA: 't2', teamB: 't3', winner: 'b', score: '3:0' },
  ]);
  // 득실 타이브레이크: t1(+3) vs t2(+2), 승수 동일
  const tieDiff = L.computeLeagueStandings([
    { status: 'closed', teamA: 't1', teamB: 't4', winner: 'a', score: '3:0' },
    { status: 'closed', teamA: 't2', teamB: 't4', winner: 'a', score: '3:1' },
  ]);
  return { table, tie: tie.map(r => r.id), tieDiff: tieDiff.map(r => r.id) };
})()
'''))
table = res['table']
check('리그 순위 1~5위: t3 → t1 → t5 → t4 → t2', [r['id'] for r in table] == ['t3', 't1', 't5', 't4', 't2'], [(r['id'], r['w'], r['l'], r['diff']) for r in table])
by = {r['id']: r for r in table}
check('t3 4승 0패 · 12-3 · +9 · 4경기', by['t3']['w'] == 4 and by['t3']['l'] == 0 and by['t3']['gw'] == 12 and by['t3']['gl'] == 3 and by['t3']['diff'] == 9 and by['t3']['played'] == 4, by['t3'])
check('t1 2승 2패 · 9-8 · +1', by['t1']['w'] == 2 and by['t1']['l'] == 2 and by['t1']['gw'] == 9 and by['t1']['gl'] == 8 and by['t1']['diff'] == 1, by['t1'])
check('t2 1승 3패 · 4-11 · -7', by['t2']['w'] == 1 and by['t2']['l'] == 3 and by['t2']['gw'] == 4 and by['t2']['gl'] == 11 and by['t2']['diff'] == -7, by['t2'])
check('t5 1승 2패 6-7 -1 · t4 1승 2패 5-7 -2 (득실 순)', by['t5']['w'] == 1 and by['t5']['l'] == 2 and by['t5']['diff'] == -1 and by['t4']['w'] == 1 and by['t4']['l'] == 2 and by['t4']['diff'] == -2, (by['t5'], by['t4']))
check('순위 번호 1~5', [r['rank'] for r in table] == [1, 2, 3, 4, 5])
check('다득점 타이브레이크 (승수·득실 같으면 세트 득점 많은 t1 위)', res['tie'] == ['t3', 't4', 't1', 't2', 't5'], res['tie'])
check('세트 득실 타이브레이크 (+3 > +2)', res['tieDiff'][:2] == ['t1', 't2'] and res['tieDiff'][2:] == ['t3', 't5', 't4'], res['tieDiff'])

res = json.loads(ev('''
(() => {
  const L = globalThis.SCLogic;
  const players = L.SEED_PLAYERS.map(p => ({ id: p.code, ...p }));
  const matches = [
    { id: 'l1', status: 'closed', teamA: 't2', teamB: 't5', winner: 'b', score: '3:1',
      votes: { b_kdw: 'b:3:1', b_ksn: 'b:3:0', b_ktw: 'a:3:0', b_wsd: 'b:3:2', ghost: 'b:3:1' } },
    { id: 'l2', status: 'closed', teamA: 't3', teamB: 't4', winner: 'a', score: '3:0',
      votes: { b_kdw: 'a:3:0', b_ksn: 'a:3:0', b_ktw: 'a:3:1' } },
    { id: 'l3', status: 'open', teamA: 't1', teamB: 't5', winner: '', score: '', votes: { b_kdw: 'a:3:2', b_ijh: 'b:3:1' } },
  ];
  const board = L.computeLeagueRanking(players, matches);
  const get = (id) => board.find(r => r.id === id);
  // 0점 참여자만 있을 때 / 참여자 1명일 때 배지
  const wrongOnly = L.computeLeagueRanking(players, [
    { status: 'closed', winner: 'a', score: '3:0', votes: { b_kdw: 'b:3:0' } },
  ]);
  const oneParticipant = L.computeLeagueRanking(players, [
    { status: 'closed', winner: 'a', score: '3:0', votes: { b_kdw: 'a:3:0' } },
  ]);
  return {
    board: board.slice(0, 5), count: board.length,
    kdw: get('b_kdw'), ksn: get('b_ksn'), wsd: get('b_wsd'), ktw: get('b_ktw'), ijh: get('b_ijh'), cjh: get('b_cjh'),
    wrongTop: wrongOnly.find(r => r.id === 'b_kdw'),
    oneTop: oneParticipant.find(r => r.id === 'b_kdw'),
    oneLastCount: oneParticipant.filter(r => r.isLast).length,
  };
})()
'''))
check('랭킹 12명 전체', res['count'] == 12)
check('1위 강동원 6점 (완벽 2회 · 1점 0회 · 100% · 2경기) 👑', res['kdw']['points'] == 6 and res['kdw']['exact'] == 2 and res['kdw']['hits'] == 0 and res['kdw']['attempts'] == 2 and res['kdw']['rate'] == 1 and res['kdw']['isTop'] and res['kdw']['rank'] == 1, res['kdw'])
check('김성남 4점 (완벽 1 · 1점 1 · 100% · 2경기)', res['ksn']['points'] == 4 and res['ksn']['exact'] == 1 and res['ksn']['hits'] == 1 and res['ksn']['attempts'] == 2 and res['ksn']['rate'] == 1, res['ksn'])
check('원상돈 1점 (1점 1 · 100% · 1경기) > 김태완 1점 (1점 1 · 50% · 2경기)', res['wsd']['points'] == 1 and res['wsd']['attempts'] == 1 and res['ktw']['points'] == 1 and res['ktw']['attempts'] == 2 and res['ktw']['rate'] == 0.5 and res['wsd']['rank'] < res['ktw']['rank'], (res['wsd'], res['ktw']))
check('진행중 경기 투표는 랭킹 참여 경기수에 미포함 (임정현 0경기)', res['ijh']['attempts'] == 0 and res['ijh']['points'] == 0, res['ijh'])
check('최하위(참여자 2명 이상) = 김태완 💀', res['ktw']['isLast'] is True and res['kdw']['isLast'] is False, res['ktw'])
check('0점만 받은 참여자는 👑 없음', res['wrongTop']['attempts'] == 1 and res['wrongTop']['isTop'] is False and res['wrongTop']['isLast'] is False, res['wrongTop'])
check('참여자 1명이면 💀 없음', res['oneTop']['isTop'] is True and res['oneLastCount'] == 0, (res['oneTop'], res['oneLastCount']))
check('정렬: 강동원 → 김성남 → 원상돈 → 김태완', [r['id'] for r in res['board'][:4]] == ['b_kdw', 'b_ksn', 'b_wsd', 'b_ktw'], [r['id'] for r in res['board'][:4]])

print()
if failures:
    print('FAILED:', failures)
    sys.exit(1)
print('ALL LOGIC TESTS PASSED ✅')
