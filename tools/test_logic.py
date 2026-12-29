#!/usr/bin/env python3
"""logic.js 검증 스크립트 (python3 tools/test_logic.py)

- 초기 12명 데이터 합계 검증: 무한 148/148, 헌터 287/287, 종합 435/435
- 전적 계산 / 랭킹 / 배당 / 투표 집계 / 예측왕 랭킹 / 입력 검증 단위 테스트
QuickJS(pip install quickjs)가 필요합니다.
"""
import json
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

print('7) Service Worker 캐시 버전 v2')
sw_src = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
check('CACHE_NAME = star-league-shell-v2', "const CACHE_NAME = 'star-league-shell-v2';" in sw_src)

print()
if failures:
    print('FAILED:', failures)
    sys.exit(1)
print('ALL LOGIC TESTS PASSED ✅')
