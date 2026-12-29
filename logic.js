/*
 * 스타 승률표 · 승부의 신 — 순수 로직 모음
 * DOM/Firebase 와 분리되어 있어 브라우저와 테스트(qjs)에서 모두 실행됩니다.
 */
(function (root) {
  'use strict';

  const MAP_KEYS = ['hunter', 'inf'];
  const MAP_LABEL = { hunter: '헌터', inf: '무한' };
  const FILTER_LABEL = { all: '종합', hunter: '헌터', inf: '무한' };
  const MEMO_CHIPS = ['점심내기', '커피내기', '복수전', '역전승', '명승부', '연습전'];

  // 2026-12-29 기준 확정 초기 전적 (무한 148/148, 헌터 287/287, 총 435/435)
  const SEED_PLAYERS = [
    { code: 'b_kdw', name: '강동원', order: 1, hunter: { w: 26, l: 32 }, inf: { w: 12, l: 12 } },
    { code: 'b_kdg', name: '강동균', order: 2, hunter: { w: 23, l: 19 }, inf: { w: 10, l: 14 } },
    { code: 'b_ksn', name: '김성남', order: 3, hunter: { w: 34, l: 21 }, inf: { w: 14, l: 15 } },
    { code: 'b_ktw', name: '김태완', order: 4, hunter: { w: 22, l: 21 }, inf: { w: 11, l: 12 } },
    { code: 'b_bdh', name: '백동협', order: 5, hunter: { w: 25, l: 33 }, inf: { w: 18, l: 15 } },
    { code: 'b_wsd', name: '원상돈', order: 6, hunter: { w: 18, l: 9 }, inf: { w: 10, l: 8 } },
    { code: 'b_ijh', name: '임정현', order: 7, hunter: { w: 26, l: 26 }, inf: { w: 16, l: 10 } },
    { code: 'b_jjh', name: '장지훈', order: 8, hunter: { w: 28, l: 21 }, inf: { w: 11, l: 16 } },
    { code: 'b_jsy', name: '정승용', order: 9, hunter: { w: 24, l: 32 }, inf: { w: 18, l: 10 } },
    { code: 'b_jes', name: '지은석', order: 10, hunter: { w: 39, l: 32 }, inf: { w: 17, l: 18 } },
    { code: 'b_jsb', name: '진성범', order: 11, hunter: { w: 15, l: 29 }, inf: { w: 9, l: 13 } },
    { code: 'b_cjh', name: '최진호', order: 12, hunter: { w: 7, l: 12 }, inf: { w: 2, l: 5 } },
  ];

  function escapeHtml(value) {
    return String(value == null ? '' : value).replace(/[&<>"'`]/g, function (ch) {
      switch (ch) {
        case '&': return '&amp;';
        case '<': return '&lt;';
        case '>': return '&gt;';
        case '"': return '&quot;';
        case "'": return '&#39;';
        case '`': return '&#96;';
        default: return ch;
      }
    });
  }

  function toCount(v) {
    const n = Number(v);
    return Number.isFinite(n) && n > 0 ? Math.floor(n) : 0;
  }

  function safeMapKey(map) {
    return map === 'inf' ? 'inf' : map === 'hunter' ? 'hunter' : null;
  }

  function rateOf(w, l) {
    const games = w + l;
    return games > 0 ? w / games : 0;
  }

  function rateText(stat) {
    if (!stat || !stat.games) return '—';
    return (stat.rate * 100).toFixed(1) + '%';
  }

  function pctText(rate) {
    if (rate == null || !Number.isFinite(rate)) return '—';
    return (rate * 100).toFixed(1) + '%';
  }

  // 선수 초기 전적 + 기록된 경기(matches)를 합쳐 현재 전적 계산
  function computeStats(players, matches) {
    const byId = {};
    (players || []).forEach(function (p) {
      const hw = toCount(p.hunter && p.hunter.w);
      const hl = toCount(p.hunter && p.hunter.l);
      const iw = toCount(p.inf && p.inf.w);
      const il = toCount(p.inf && p.inf.l);
      byId[p.id] = {
        base: {
          hunter: { w: hw, l: hl },
          inf: { w: iw, l: il },
        },
        hunter: { w: hw, l: hl },
        inf: { w: iw, l: il },
        all: { w: hw + iw, l: hl + il },
      };
    });

    let matchCount = 0;
    const matchCountByMap = { hunter: 0, inf: 0 };
    (matches || []).forEach(function (m) {
      const key = safeMapKey(m && m.map);
      if (!key) return;
      matchCount += 1;
      matchCountByMap[key] += 1;
      const winners = Array.isArray(m.winners) ? m.winners : [];
      const losers = Array.isArray(m.losers) ? m.losers : [];
      winners.forEach(function (id) {
        const row = byId[id];
        if (!row) return;
        row[key].w += 1;
        row.all.w += 1;
      });
      losers.forEach(function (id) {
        const row = byId[id];
        if (!row) return;
        row[key].l += 1;
        row.all.l += 1;
      });
    });

    const totals = {
      hunter: { w: 0, l: 0 },
      inf: { w: 0, l: 0 },
      all: { w: 0, l: 0 },
    };
    Object.keys(byId).forEach(function (id) {
      const row = byId[id];
      ['hunter', 'inf', 'all'].forEach(function (k) {
        const s = row[k];
        s.games = s.w + s.l;
        s.rate = rateOf(s.w, s.l);
        totals[k].w += s.w;
        totals[k].l += s.l;
      });
      // 상세 표시용 초기 전적에도 games/rate 부여
      ['hunter', 'inf'].forEach(function (k) {
        const b = row.base[k];
        b.games = b.w + b.l;
        b.rate = rateOf(b.w, b.l);
      });
    });
    totals.hunter.games = totals.hunter.w + totals.hunter.l;
    totals.hunter.rate = rateOf(totals.hunter.w, totals.hunter.l);
    totals.inf.games = totals.inf.w + totals.inf.l;
    totals.inf.rate = rateOf(totals.inf.w, totals.inf.l);
    totals.all.games = totals.all.w + totals.all.l;
    totals.all.rate = rateOf(totals.all.w, totals.all.l);

    return { byId: byId, totals: totals, matchCount: matchCount, matchCountByMap: matchCountByMap };
  }

  // 승률순 랭킹 (동률이면 승수 → 이름)
  function rankPlayers(players, stats, filter) {
    const key = filter === 'hunter' || filter === 'inf' ? filter : 'all';
    const rows = (players || []).map(function (p) {
      const st = stats.byId[p.id];
      const s = st ? st[key] : { w: 0, l: 0, games: 0, rate: 0 };
      return {
        id: p.id,
        name: p.name,
        player: p,
        stat: s,
        w: s.w,
        l: s.l,
        games: s.games,
        rate: s.rate,
      };
    });
    rows.sort(function (a, b) {
      return (
        b.rate - a.rate ||
        b.w - a.w ||
        String(a.name).localeCompare(String(b.name), 'ko')
      );
    });
    rows.forEach(function (r, i) {
      r.rank = i + 1;
    });
    return rows;
  }

  // 팀 평균 승률 (해당 맵 승률 기준, 0전 선수는 50%로 간주)
  function teamWinRate(ids, stats, map) {
    if (!Array.isArray(ids) || ids.length === 0) return null;
    const key = safeMapKey(map) || 'hunter';
    let sum = 0;
    ids.forEach(function (id) {
      const st = stats.byId[id];
      if (!st) {
        sum += 0.5;
        return;
      }
      const s = st[key];
      sum += s && s.games > 0 ? s.rate : 0.5;
    });
    return sum / ids.length;
  }

  // 배당 계산: 정배 +10점, 언더독 +15~25점, 호각(차이 1.5%p 미만)은 양쪽 +12점
  function calcOdds(rateA, rateB) {
    if (rateA == null || rateB == null || !Number.isFinite(rateA) || !Number.isFinite(rateB)) {
      return null;
    }
    const a = Math.max(0, Math.min(1, rateA));
    const b = Math.max(0, Math.min(1, rateB));
    const gap = Math.abs(a - b);
    if (gap < 0.015) {
      return {
        A: { points: 12, role: 'even' },
        B: { points: 12, role: 'even' },
        gap: gap,
      };
    }
    const fav = a > b ? 'A' : 'B';
    const dogPoints = Math.min(25, Math.max(15, Math.round(10 + 75 * gap)));
    return {
      A: fav === 'A' ? { points: 10, role: 'fav' } : { points: dogPoints, role: 'dog' },
      B: fav === 'B' ? { points: 10, role: 'fav' } : { points: dogPoints, role: 'dog' },
      gap: gap,
    };
  }

  function roleLabel(role) {
    if (role === 'fav') return '정배';
    if (role === 'dog') return '언더독';
    return '호각';
  }

  function voteCounts(pred, validIds) {
    const votes = (pred && pred.votes) || {};
    const a = [];
    const b = [];
    Object.keys(votes).forEach(function (id) {
      if (validIds && validIds instanceof Set && !validIds.has(id)) return;
      const side = votes[id];
      if (side === 'A') a.push(id);
      else if (side === 'B') b.push(id);
    });
    const total = a.length + b.length;
    const pctA = total ? Math.round((a.length / total) * 100) : 0;
    const pctB = total ? 100 - pctA : 0;
    return {
      A: a.length,
      B: b.length,
      total: total,
      votersA: a,
      votersB: b,
      pctA: pctA,
      pctB: pctB,
    };
  }

  // 마감된 예측의 적중/빗나감 명단
  function predictionOutcome(pred) {
    const result = pred && pred.result;
    const votes = (pred && pred.votes) || {};
    const odds = (pred && pred.odds) || {};
    const correct = [];
    const wrong = [];
    Object.keys(votes).forEach(function (id) {
      const side = votes[id];
      if (side !== 'A' && side !== 'B') return;
      if (side === result) {
        const o = odds[side];
        const points = o && Number.isFinite(Number(o.points)) ? Number(o.points) : 10;
        correct.push({ id: id, side: side, points: points });
      } else {
        wrong.push({ id: id, side: side });
      }
    });
    return { result: result, correct: correct, wrong: wrong };
  }

  // 예측왕 랭킹: 누적 포인트 → 적중률 → 최고 연속 적중 → 현재 연속 적중 → 이름
  function computeOracleRanking(players, predictions) {
    const closed = (predictions || []).filter(function (p) {
      return p && p.status === 'closed' && (p.result === 'A' || p.result === 'B');
    });
    closed.sort(function (x, y) {
      return (
        (Number(x.closedAtMs) || Number(x.createdAtMs) || 0) -
        (Number(y.closedAtMs) || Number(y.createdAtMs) || 0)
      );
    });

    const board = (players || []).map(function (p) {
      return {
        id: p.id,
        name: p.name,
        points: 0,
        hits: 0,
        misses: 0,
        attempts: 0,
        streak: 0,
        bestStreak: 0,
        rate: 0,
      };
    });
    const byId = {};
    board.forEach(function (r) {
      byId[r.id] = r;
    });

    closed.forEach(function (pred) {
      const votes = pred.votes || {};
      Object.keys(votes).forEach(function (id) {
        const row = byId[id];
        if (!row) return;
        const side = votes[id];
        if (side !== 'A' && side !== 'B') return;
        row.attempts += 1;
        if (side === pred.result) {
          const o = pred.odds && pred.odds[side];
          const pts = o && Number.isFinite(Number(o.points)) ? Number(o.points) : 10;
          row.points += pts;
          row.hits += 1;
          row.streak += 1;
          if (row.streak > row.bestStreak) row.bestStreak = row.streak;
        } else {
          row.misses += 1;
          row.streak = 0;
        }
      });
    });

    board.forEach(function (r) {
      r.rate = r.attempts ? r.hits / r.attempts : 0;
    });
    board.sort(function (a, b) {
      return (
        b.points - a.points ||
        b.rate - a.rate ||
        b.bestStreak - a.bestStreak ||
        b.streak - a.streak ||
        String(a.name).localeCompare(String(b.name), 'ko')
      );
    });
    board.forEach(function (r, i) {
      r.rank = i + 1;
    });
    return board;
  }

  function validateNewMatch(map, winners, losers) {
    if (!safeMapKey(map)) return '맵을 선택해 주세요.';
    if (!Array.isArray(winners) || winners.length === 0) return '승리팀 선수를 1명 이상 선택해 주세요.';
    if (!Array.isArray(losers) || losers.length === 0) return '패배팀 선수를 1명 이상 선택해 주세요.';
    const overlap = winners.filter(function (id) {
      return losers.indexOf(id) !== -1;
    });
    if (overlap.length) return '같은 선수를 승리팀과 패배팀에 동시에 넣을 수 없어요.';
    return '';
  }

  function validateNewPrediction(map, teamA, teamB) {
    if (!safeMapKey(map)) return '맵을 선택해 주세요.';
    if (!Array.isArray(teamA) || teamA.length === 0) return 'A팀 선수를 1명 이상 선택해 주세요.';
    if (!Array.isArray(teamB) || teamB.length === 0) return 'B팀 선수를 1명 이상 선택해 주세요.';
    const overlap = teamA.filter(function (id) {
      return teamB.indexOf(id) !== -1;
    });
    if (overlap.length) return '같은 선수를 A팀과 B팀에 동시에 넣을 수 없어요.';
    return '';
  }

  function pad2(n) {
    return (n < 10 ? '0' : '') + n;
  }

  function formatWhen(ms, nowMs) {
    const t = Number(ms);
    if (!t || !Number.isFinite(t)) return '';
    const now = nowMs == null ? Date.now() : nowMs;
    const d = new Date(t);
    const diff = now - t;
    if (diff >= 0 && diff < 60 * 1000) return '방금 전';
    if (diff >= 0 && diff < 60 * 60 * 1000) return Math.floor(diff / 60000) + '분 전';
    if (diff >= 0 && diff < 24 * 60 * 60 * 1000) return Math.floor(diff / 3600000) + '시간 전';
    if (diff >= 0 && diff < 48 * 60 * 60 * 1000) return '어제';
    const hm = pad2(d.getHours()) + ':' + pad2(d.getMinutes());
    const md = (d.getMonth() + 1) + '/' + d.getDate();
    const sameYear = new Date(now).getFullYear() === d.getFullYear();
    return (sameYear ? md : d.getFullYear() + '.' + md) + ' ' + hm;
  }

  function cleanName(raw) {
    return String(raw == null ? '' : raw).replace(/\s+/g, ' ').trim().slice(0, 16);
  }

  function genId(prefix) {
    const rand = Math.random().toString(36).slice(2, 6);
    return String(prefix || 'id_') + Date.now().toString(36) + rand;
  }

  function sortPlayers(players) {
    return (players || []).slice().sort(function (a, b) {
      const ao = Number.isFinite(Number(a.order)) ? Number(a.order) : 999;
      const bo = Number.isFinite(Number(b.order)) ? Number(b.order) : 999;
      return ao - bo || String(a.name).localeCompare(String(b.name), 'ko');
    });
  }

  // 원탭 메모 칩: 지금 메모가 같은 글자면 비우기(토글), 다르면 그 글자로 교체
  function applyMemoChip(memo, chip) {
    const cur = String(memo == null ? '' : memo).trim();
    const next = String(chip == null ? '' : chip).trim();
    if (!next) return cur;
    return cur === next ? '' : next;
  }

  // 경기 기록 시각(ms): createdAtMs 우선, 없으면 createdAt.seconds 사용
  function matchTimeMs(m) {
    const t = Number(m && m.createdAtMs);
    if (Number.isFinite(t) && t > 0) return t;
    const s = m && m.createdAt && Number(m.createdAt.seconds);
    return Number.isFinite(s) ? s * 1000 : 0;
  }

  // 가장 최근에 기록된 경기 1건 (맵이 올바른 경기만)
  function latestMatch(matches) {
    let best = null;
    let bestMs = -1;
    (matches || []).forEach(function (m) {
      if (!m || !safeMapKey(m.map)) return;
      const t = matchTimeMs(m);
      if (t > bestMs) {
        bestMs = t;
        best = m;
      }
    });
    return best;
  }

  // 최근 경기에서 리매치 폼 초안 만들기 (삭제된 선수 제외, swap=true면 승·패 뒤집기)
  function rematchFrom(match, validIds, swap) {
    if (!match) return null;
    const map = safeMapKey(match.map);
    if (!map) return null;
    const keep = function (id) {
      if (!validIds) return true;
      return typeof validIds.has === 'function' ? validIds.has(id) : validIds.indexOf(id) !== -1;
    };
    let winners = (Array.isArray(match.winners) ? match.winners : []).filter(keep);
    let losers = (Array.isArray(match.losers) ? match.losers : []).filter(keep);
    if (swap) {
      const tmp = winners;
      winners = losers;
      losers = tmp;
    }
    return { map: map, winners: winners.slice(), losers: losers.slice() };
  }

  root.SCLogic = {
    MAP_KEYS: MAP_KEYS,
    MAP_LABEL: MAP_LABEL,
    FILTER_LABEL: FILTER_LABEL,
    MEMO_CHIPS: MEMO_CHIPS,
    SEED_PLAYERS: SEED_PLAYERS,
    escapeHtml: escapeHtml,
    safeMapKey: safeMapKey,
    rateOf: rateOf,
    rateText: rateText,
    pctText: pctText,
    computeStats: computeStats,
    rankPlayers: rankPlayers,
    teamWinRate: teamWinRate,
    calcOdds: calcOdds,
    roleLabel: roleLabel,
    voteCounts: voteCounts,
    predictionOutcome: predictionOutcome,
    computeOracleRanking: computeOracleRanking,
    validateNewMatch: validateNewMatch,
    validateNewPrediction: validateNewPrediction,
    formatWhen: formatWhen,
    cleanName: cleanName,
    genId: genId,
    sortPlayers: sortPlayers,
    applyMemoChip: applyMemoChip,
    matchTimeMs: matchTimeMs,
    latestMatch: latestMatch,
    rematchFrom: rematchFrom,
  };
})(typeof window !== 'undefined' ? window : globalThis);
