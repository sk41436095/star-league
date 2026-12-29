import { initializeApp } from 'https://www.gstatic.com/firebasejs/10.14.1/firebase-app.js';
import {
  getFirestore,
  collection,
  doc,
  addDoc,
  setDoc,
  getDoc,
  getDocs,
  deleteDoc,
  updateDoc,
  onSnapshot,
  writeBatch,
  serverTimestamp,
} from 'https://www.gstatic.com/firebasejs/10.14.1/firebase-firestore.js';

const L = window.SCLogic;
const {
  escapeHtml,
  MAP_LABEL,
  FILTER_LABEL,
  SEED_PLAYERS,
  computeStats,
  rankPlayers,
  validateNewMatch,
  formatWhen,
  rateText,
  cleanName,
  genId,
  sortPlayers,
  safeMapKey,
  MEMO_CHIPS,
  applyMemoChip,
  latestMatch,
  rematchFrom,
  LEAGUE_TEAMS,
  LEAGUE_SCORE_OPTIONS,
  validateNewLeagueMatch,
  cleanLeagueMemo,
  leagueCreatedMs,
  leagueTeamName,
  parseLeaguePick,
  leaguePickLabel,
  gradeLeaguePick,
  leagueVoteCounts,
  computeLeagueStandings,
  computeLeagueRanking,
  sortLeagueMatches,
  filterLeagueMatches,
  leagueScoreLine,
} = L;

/* ------------------------------------------------------------------ */
/* Firebase                                                            */
/* ------------------------------------------------------------------ */

const firebaseConfig = {
  apiKey: 'AIzaSyB-qmCYMxIjIsLEt6lrrhpRys8-MDziyeQ',
  authDomain: 'star-b7b6a.firebaseapp.com',
  projectId: 'star-b7b6a',
  storageBucket: 'star-b7b6a.firebasestorage.app',
  messagingSenderId: '1031720876660',
  appId: '1:1031720876660:web:edc419c28c404f11142f21',
  measurementId: 'G-TFPFRQ2XJ3',
};

const fbApp = initializeApp(firebaseConfig);
const db = getFirestore(fbApp);

const RULES_TEXT = `rules_version = '2';
// 스타 승률표 · 승부의 신 — 12인 팀리그 공용 보드 (v4 · 5팀 자유 매치 리그)
// · 로그인 없는 링크 공유 앱이라 읽기/쓰기를 팀원에게 개방합니다. (링크를 아는 사람만 접근)
// · Firestore '테스트 모드'와 달리 이 규칙은 30일 후 만료되지 않습니다.
// · Firestore 콘솔 → 규칙 탭에 전체 붙여넣고 [게시]하세요.
service cloud.firestore {
  match /databases/{database}/documents {

    function isCount(v) {
      return v is int && v >= 0 && v <= 100000;
    }

    function okText(v, maxLen) {
      return v is string && v.size() <= maxLen;
    }

    function validPlayer(d) {
      return d.name is string && d.name.size() > 0 && d.name.size() <= 20
        && d.hunter is map && isCount(d.hunter.w) && isCount(d.hunter.l)
        && d.inf is map && isCount(d.inf.w) && isCount(d.inf.l);
    }

    function validMatch(d) {
      return (d.map == 'hunter' || d.map == 'inf')
        && d.winners is list && d.winners.size() > 0 && d.winners.size() <= 30
        && d.losers is list && d.losers.size() > 0 && d.losers.size() <= 30
        && (!('memo' in d) || okText(d.memo, 120));
    }

    function validPrediction(d) {
      return (d.map == 'hunter' || d.map == 'inf')
        && d.teamA is list && d.teamA.size() > 0 && d.teamA.size() <= 30
        && d.teamB is list && d.teamB.size() > 0 && d.teamB.size() <= 30
        && (d.status == 'open' || d.status == 'closed')
        && d.votes is map && d.votes.size() <= 60
        && (!('memo' in d) || okText(d.memo, 120));
    }

    function isTeamId(v) {
      return v == 't1' || v == 't2' || v == 't3' || v == 't4' || v == 't5';
    }

    // 승부의 신 v4 · 5팀 자유 매치 경기 문서
    // teamA/teamB: 확정 5팀 ID('t1'~'t5'), winner: ''|'a'|'b', score: ''|'3:0'|'3:1'|'3:2'
    // votes: { playerId: 'a:3:0' | 'a:3:1' | 'a:3:2' | 'b:3:0' | 'b:3:1' | 'b:3:2' }
    function validLeagueMatch(d) {
      return isTeamId(d.teamA) && isTeamId(d.teamB) && d.teamA != d.teamB
        && (d.status == 'open' || d.status == 'closed')
        && (d.winner == '' || d.winner == 'a' || d.winner == 'b')
        && (d.score == '' || d.score == '3:0' || d.score == '3:1' || d.score == '3:2')
        && d.votes is map && d.votes.size() <= 60
        && (!('memo' in d) || okText(d.memo, 120));
    }

    // 선수: 추가·삭제 (초기 12명은 앱 첫 실행 시 자동 시드)
    match /players/{playerId} {
      allow read: if true;
      allow create, update: if validPlayer(request.resource.data);
      allow delete: if true;
    }

    // 경기 기록: 추가·삭제만 허용 (수정 불가)
    match /matches/{matchId} {
      allow read: if true;
      allow create: if validMatch(request.resource.data);
      allow update: if false;
      allow delete: if true;
    }

    // 승부의 신 예전 자유 예측(데이터 보존용 · v4 앱에서는 사용하지 않음)
    match /predictions/{predictionId} {
      allow read: if true;
      allow create, update: if validPrediction(request.resource.data);
      allow delete: if true;
    }

    // 승부의 신 v4 · 5팀 자유 매치 (매치가 잡힐 때마다 addDoc 으로 등록 · 횟수 제한 없음)
    // 투표·결과 확정(closed)·결과 되돌리기(open)는 update, 잘못 올린 매치는 delete 로 정리
    match /league_matches/{matchId} {
      allow read: if true;
      allow create, update: if validLeagueMatch(request.resource.data);
      allow delete: if true;
    }

    // 자동 시드 완료 표시 (중복 시드 방지용 문서: 선수 시드 1개 · league_seed 는 v3 자동 시드 기록)
    match /meta/{docId} {
      allow read: if true;
      allow create, update: if docId == 'seed' || docId == 'league_seed';
      allow delete: if false;
    }

    // 그 밖의 모든 경로는 차단
    match /{document=**} {
      allow read, write: if false;
    }
  }
}
`;

/* ------------------------------------------------------------------ */
/* State                                                               */
/* ------------------------------------------------------------------ */

const LS_MY = 'sc_my_player_v1';
const LS_INSTALL = 'sc_install_dismissed_at';
const CONSOLE_RULES_URL = 'https://console.firebase.google.com/project/star-b7b6a/firestore/rules';

function readStored(key) {
  try {
    return localStorage.getItem(key) || '';
  } catch (_) {
    return '';
  }
}
function writeStored(key, value) {
  try {
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
  } catch (_) {
    /* 저장소를 못 쓰는 브라우저(시크릿 모드 등)면 이번 세션만 유지 */
  }
}

const state = {
  players: [],
  matches: [],
  league: [],
  loaded: { players: false, matches: false, league: false },
  seeding: true,
  conn: 'connecting',
  connError: '',
  tab: 'rank',
  filter: 'all',
  expanded: new Set(),
  myId: readStored(LS_MY),
  record: { map: 'hunter', winners: [], losers: [], memo: '' },
  lastRecord: null,
  leagueView: { formOpen: false, teamA: '', teamB: '', memo: '', resultOpen: null, memoEdit: null, memoDraft: '', closedOpen: false },
  leagueSaving: false,
  playerNewName: '',
  pendingDelete: null,
  modal: null,
};

const cacheFlag = { players: null, matches: null, league: null };
let seedAttempted = false;
let deferredPrompt = null;

/* ------------------------------------------------------------------ */
/* Small helpers                                                       */
/* ------------------------------------------------------------------ */

function nowMs() {
  return Date.now();
}

function playerMap() {
  const map = {};
  state.players.forEach((p) => {
    map[p.id] = p;
  });
  return map;
}

function myPlayer() {
  return state.players.find((p) => p.id === state.myId) || null;
}

function sortedPlayers() {
  return sortPlayers(state.players);
}

function matchMs(m) {
  const t = Number(m && m.createdAtMs);
  if (Number.isFinite(t) && t > 0) return t;
  const s = m && m.createdAt && Number(m.createdAt.seconds);
  return Number.isFinite(s) ? s * 1000 : 0;
}

function namesOf(ids, snapshot) {
  const pm = playerMap();
  return (Array.isArray(ids) ? ids : []).map((id, i) => {
    if (pm[id]) return pm[id].name;
    if (snapshot && snapshot[i]) return snapshot[i];
    return '삭제된 선수';
  });
}

function nameOf(id) {
  const p = playerMap()[id];
  return p ? p.name : '삭제된 선수';
}

function friendlyError(e) {
  if (!e) return '알 수 없는 오류';
  if (e.code === 'permission-denied') return '권한이 거부됐어요 — Firestore 규칙을 확인해 주세요';
  if (e.code === 'unavailable') return '인터넷 연결이 불안정해요';
  return e.message || String(e);
}

let toastTimer = null;
function showToast(msg) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.classList.remove('show');
  }, 2900);
}

function isStandalone() {
  try {
    if (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) return true;
  } catch (_) {
    /* ignore */
  }
  return window.navigator.standalone === true;
}

function installDismissed() {
  try {
    const at = Number(localStorage.getItem(LS_INSTALL) || 0);
    return at > 0 && nowMs() - at < 7 * 24 * 60 * 60 * 1000;
  } catch (_) {
    return false;
  }
}

/* ------------------------------------------------------------------ */
/* Connection status                                                   */
/* ------------------------------------------------------------------ */

function recomputeConn() {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    state.conn = 'offline';
    return;
  }
  const vals = Object.values(cacheFlag);
  if (vals.some((v) => v === null)) state.conn = 'connecting';
  else if (vals.some((v) => v === true)) state.conn = 'offline';
  else state.conn = 'live';
}

function updateChrome() {
  const pill = document.getElementById('connPill');
  const text = document.getElementById('connText');
  const banner = document.getElementById('connBanner');
  const info = { connecting: ['wait', '연결 중…'], live: ['live', '실시간 연결'], offline: ['off', '오프라인'], error: ['err', '연결 오류'] }[state.conn] || ['wait', '연결 중…'];
  if (pill) pill.className = 'conn-pill ' + info[0];
  if (text) text.textContent = info[1];

  if (banner) {
    let msg = '';
    let cls = '';
    if (state.conn === 'offline') {
      msg = '📡 오프라인 상태예요. 이 기기에 저장된 데이터를 보여주고 있고, 연결되면 자동으로 동기화됩니다.';
      cls = 'warn';
    } else if (state.conn === 'error') {
      msg = '⚠️ ' + (state.connError || 'Firestore 연결에 실패했어요.');
      cls = 'err';
    }
    if (msg) {
      banner.hidden = false;
      banner.className = 'conn-banner ' + cls;
      banner.innerHTML =
        escapeHtml(msg) +
        (state.conn === 'error'
          ? ` <a class="banner-link" href="${escapeHtml(CONSOLE_RULES_URL)}" target="_blank" rel="noopener noreferrer">규칙 열기 ↗</a>`
          : '');
    } else {
      banner.hidden = true;
      banner.innerHTML = '';
      banner.className = 'conn-banner';
    }
  }

  document.querySelectorAll('.nav-btn').forEach((btn) => {
    const active = btn.dataset.tab === state.tab;
    btn.classList.toggle('active', active);
    if (active) btn.setAttribute('aria-current', 'page');
    else btn.removeAttribute('aria-current');
  });

  renderInstallBanner();
}

function renderInstallBanner() {
  const el = document.getElementById('installBanner');
  if (!el) return;
  if (isStandalone() || installDismissed()) {
    el.innerHTML = '';
    return;
  }
  if (deferredPrompt) {
    el.innerHTML = `<div class="install-banner">
      <div class="ib-text"><strong>📲 홈 화면에 추가</strong><span>한 번 설치하면 진짜 앱처럼 열려요</span></div>
      <div class="ib-actions">
        <button type="button" class="btn small primary" data-action="install-app">설치</button>
        <button type="button" class="ib-close" data-action="dismiss-install" aria-label="설치 안내 닫기">✕</button>
      </div>
    </div>`;
  } else {
    el.innerHTML = `<div class="install-banner subtle">
      <div class="ib-text"><strong>📲 앱처럼 쓰기</strong><span>크롬 메뉴 ⋮ (아이폰은 공유) → <b>홈 화면에 추가</b></span></div>
      <div class="ib-actions">
        <button type="button" class="ib-close" data-action="dismiss-install" aria-label="설치 안내 닫기">✕</button>
      </div>
    </div>`;
  }
}

/* ------------------------------------------------------------------ */
/* Render — rank tab                                                   */
/* ------------------------------------------------------------------ */

function segHtml(items, activeKey, action) {
  return items
    .map((it) => {
      const key = it[0];
      const label = it[1];
      const on = key === activeKey;
      return `<button type="button" class="seg-btn${on ? ' active' : ''}" data-action="${escapeHtml(action)}" data-map="${escapeHtml(key)}" aria-pressed="${on}">${escapeHtml(label)}</button>`;
    })
    .join('');
}

function detailGridHtml(st) {
  const s = st || {};
  const all = s.all || { w: 0, l: 0, games: 0, rate: 0 };
  const hunter = s.hunter || { w: 0, l: 0, games: 0, rate: 0 };
  const inf = s.inf || { w: 0, l: 0, games: 0, rate: 0 };
  return `<div class="detail-grid">
    <div class="detail-cell"><span class="k">종합</span><strong>${rateText(all)}</strong><span class="wl">${all.w}승 ${all.l}패</span></div>
    <div class="detail-cell hunter"><span class="k">헌터</span><strong>${rateText(hunter)}</strong><span class="wl">${hunter.w}승 ${hunter.l}패</span></div>
    <div class="detail-cell inf"><span class="k">무한</span><strong>${rateText(inf)}</strong><span class="wl">${inf.w}승 ${inf.l}패</span></div>
  </div>`;
}

function podiumCardHtml(r, me) {
  const expanded = state.expanded.has(r.id);
  const place = r.rank === 1 ? 'first' : r.rank === 2 ? 'second' : 'third';
  const medal = r.rank === 1 ? '👑' : r.rank === 2 ? '🥈' : '🥉';
  const label = `${r.rank}위`;
  const meTag = r.id === me ? '<span class="me-tag">나</span>' : '';
  return `<button type="button" class="podium-card ${place}${expanded ? ' open' : ''}" data-action="toggle-player" data-id="${escapeHtml(r.id)}" aria-expanded="${expanded}" aria-label="${label} ${escapeHtml(r.name)} 승률 ${escapeHtml(rateText(r.stat))}">
    <span class="podium-medal" aria-hidden="true">${medal}</span>
    <span class="podium-name">${escapeHtml(r.name)}${meTag}</span>
    <span class="podium-rate">${rateText(r.stat)}</span>
    <span class="podium-wl">${r.w}승 ${r.l}패</span>
    <span class="podium-base" aria-hidden="true">${label}</span>
  </button>`;
}

function renderRank() {
  if (!state.players.length) return renderEmptyPlayers();

  const S = computeStats(state.players, state.matches);
  const filter = state.filter === 'hunter' || state.filter === 'inf' ? state.filter : 'all';
  const rows = rankPlayers(state.players, S, filter);
  const me = state.myId;
  const filterTitle = filter === 'all' ? '종합 순위 (무한 + 헌터)' : `${FILTER_LABEL[filter]} 순위`;

  const top3 = rows.slice(0, 3);
  const rest = rows.slice(3);
  // 시상대 배치: 왼쪽 2위 → 가운데 1위 → 오른쪽 3위
  const podiumOrder = [top3[1], top3[0], top3[2]].filter(Boolean);
  const podiumHtml = `<div class="podium${top3.length < 3 ? ' few' : ''}" aria-label="${escapeHtml(filterTitle)} TOP 3 시상대">
    ${podiumOrder.map((r) => podiumCardHtml(r, me)).join('')}
  </div>`;
  const podiumDetailHtml = top3
    .filter((r) => state.expanded.has(r.id))
    .map((r) => {
      const medal = r.rank === 1 ? '👑' : r.rank === 2 ? '🥈' : '🥉';
      return `<div class="podium-detail">
        <div class="podium-detail-head">${medal} ${escapeHtml(r.name)} 상세 성적</div>
        ${detailGridHtml(S.byId[r.id])}
      </div>`;
    })
    .join('');

  const items = rest
    .map((r) => {
      const expanded = state.expanded.has(r.id);
      const st = S.byId[r.id] || {};
      const barW = Math.max(0, Math.min(100, r.rate * 100)).toFixed(1);
      const meTag = r.id === me ? '<span class="me-tag">나</span>' : '';
      const detail = expanded ? `<div class="rank-detail">${detailGridHtml(st)}</div>` : '';
      return `<li class="rank-item${expanded ? ' open' : ''}">
        <button type="button" class="rank-row" data-action="toggle-player" data-id="${escapeHtml(r.id)}" aria-expanded="${expanded}">
          <span class="rank-badge">${r.rank}</span>
          <span class="rank-main">
            <span class="rank-name">${escapeHtml(r.name)}${meTag}</span>
            <span class="rank-sub">${r.w}승 ${r.l}패 · ${r.games}전</span>
          </span>
          <span class="rank-rate">${rateText(r.stat)}<span class="caret" aria-hidden="true">▾</span></span>
        </button>
        <div class="bar ${filter}"><span style="width:${barW}%"></span></div>
        ${detail}
      </li>`;
    })
    .join('');

  const checkRow = (label, key, cls) => {
    const t = S.totals[key];
    const ok = t.w === t.l;
    const diff = t.w - t.l;
    return `<div class="check-row">
      <span class="map-tag ${cls}">${label}</span>
      <span class="check-nums">${t.w}승 ${t.l}패</span>
      <span class="check-state ${ok ? 'ok' : 'bad'}">${ok ? '✓ 일치' : `⚠️ 차이 ${diff > 0 ? '+' : ''}${diff}승`}</span>
    </div>`;
  };

  const sortedMatches = state.matches.slice().sort((a, b) => matchMs(b) - matchMs(a));
  const shown = sortedMatches.slice(0, 20);
  const matchList = shown.length
    ? shown.map(renderMatchItem).join('')
    : '<li class="empty-li">아직 기록된 경기가 없어요. <b>경기 기록</b> 탭에서 첫 경기를 올려 보세요!</li>';

  return `<section class="tab-page" aria-label="순위표">
    <div class="seg seg-3" role="group" aria-label="종목 필터">
      ${['all', 'hunter', 'inf']
        .map((k) => {
          const on = k === filter;
          return `<button type="button" class="seg-btn${on ? ' active' : ''}" data-action="filter" data-filter="${k}" aria-pressed="${on}">${FILTER_LABEL[k]}</button>`;
        })
        .join('')}
    </div>

    <button type="button" class="quick-record-btn" data-action="tab" data-tab="record">
      <span class="qr-text">
        <span class="qr-main">⚡ 빠른 경기 기록</span>
        <span class="qr-sub">로그인 없이 누구나 · 3초 컷 입력</span>
      </span>
      <span class="qr-go" aria-hidden="true">→</span>
    </button>

    <div class="card leaderboard">
      <div class="card-head">
        <h2>${filterTitle}</h2>
        <span class="sub">${rows.length}명 · 승률순</span>
      </div>
      ${podiumHtml}
      ${podiumDetailHtml}
      ${podiumDetailHtml ? '' : '<p class="tiny podium-hint">포디움 카드를 탭하면 종합·헌터·무한 상세 성적이 열려요.</p>'}
      <ul class="rank-list">${items}</ul>
    </div>

    <div class="card checksum">
      <div class="card-head">
        <h2>합계 검산</h2>
        <span class="sub">초기 전적 2026-12-29 기준 · 기록된 경기 ${S.matchCount}건 반영</span>
      </div>
      ${checkRow('헌터', 'hunter', 'hunter')}
      ${checkRow('무한', 'inf', 'inf')}
      <div class="check-sep"></div>
      ${checkRow('종합', 'all', 'all')}
      <p class="tiny checksum-note">전체 선수의 승리 합과 패배 합이 같으면 정상이에요. 경기를 추가·삭제하면 바로 다시 계산됩니다.</p>
    </div>

    <div class="card recent">
      <div class="card-head">
        <h2>최근 경기</h2>
        <span class="sub">${state.matches.length}건${sortedMatches.length > 20 ? ' · 최근 20건 표시' : ''}</span>
      </div>
      <ul class="match-list">${matchList}</ul>
    </div>
  </section>`;
}

function renderMatchItem(m) {
  const mapKey = m.map === 'inf' ? 'inf' : 'hunter';
  const wNames = namesOf(m.winners, m.winnerNames);
  const lNames = namesOf(m.losers, m.loserNames);
  const pending = isPending('match', m.id);
  const isOracle = m.source === 'prediction';
  const delBtn = isOracle
    ? '<span class="src-tag">🔮 승부의 신</span>'
    : `<button type="button" class="del-btn${pending ? ' armed' : ''}" data-action="delete-match" data-id="${escapeHtml(m.id)}">${pending ? '한 번 더 탭!' : '삭제'}</button>`;
  const memo = m.memo ? `<div class="match-memo">${escapeHtml(m.memo)}</div>` : '';
  return `<li class="match-item">
    <div class="match-top">
      <span class="map-tag ${mapKey}">${MAP_LABEL[mapKey]}</span>
      <span class="match-when">${escapeHtml(formatWhen(matchMs(m)))}</span>
      ${delBtn}
    </div>
    <div class="match-line">
      <span class="win-names">${escapeHtml(wNames.join(', '))}</span>
      <span class="match-vs">승</span>
      <span class="lose-names">${escapeHtml(lNames.join(', '))}</span>
    </div>
    ${memo}
  </li>`;
}

function renderEmptyPlayers() {
  if (state.seeding && state.conn !== 'error') {
    return `<section class="tab-page"><div class="loading"><span class="spinner"></span><p>전적 데이터를 준비하고 있어요…</p></div></section>`;
  }
  return `<section class="tab-page">
    <div class="card empty-card">
      <div class="empty-ico">👥</div>
      <h2>아직 선수 데이터가 없어요</h2>
      <p class="tiny">인터넷 연결을 확인한 뒤 새로고침하거나, <b>선수 관리</b> 탭에서 선수를 추가해 보세요.</p>
      <button type="button" class="btn" data-action="tab" data-tab="players">선수 관리로 가기</button>
    </div>
  </section>`;
}

function renderFatal() {
  return `<section class="tab-page">
    <div class="card empty-card error-card">
      <div class="empty-ico">⚠️</div>
      <h2>Firestore에 연결할 수 없어요</h2>
      <p class="tiny">${escapeHtml(state.connError || '네트워크 상태를 확인해 주세요.')}</p>
      <p class="tiny">Firestore '테스트 모드'가 만료됐다면 규칙을 다시 게시해야 해요. <b>선수 관리</b> 탭 아래의 보안 규칙 안내를 확인해 주세요.</p>
      <div class="empty-actions">
        <button type="button" class="btn" data-action="tab" data-tab="players">보안 규칙 보기</button>
        <a class="btn ghost" href="${escapeHtml(CONSOLE_RULES_URL)}" target="_blank" rel="noopener noreferrer">Firebase 콘솔 ↗</a>
      </div>
    </div>
  </section>`;
}

/* ------------------------------------------------------------------ */
/* Render — record tab                                                 */
/* ------------------------------------------------------------------ */

function latestKnownMatch() {
  const fromDb = latestMatch(state.matches);
  const local = state.lastRecord;
  const dbMs = fromDb ? matchMs(fromDb) : 0;
  if (local && local.at >= dbMs) {
    return { map: local.map, winners: local.winners.slice(), losers: local.losers.slice() };
  }
  if (fromDb) {
    return {
      map: fromDb.map,
      winners: Array.isArray(fromDb.winners) ? fromDb.winners.slice() : [],
      losers: Array.isArray(fromDb.losers) ? fromDb.losers.slice() : [],
    };
  }
  return null;
}

function renderRecord() {
  if (!state.players.length) return renderEmptyPlayers();
  const S = computeStats(state.players, state.matches);
  const r = state.record;
  const mapKey = r.map === 'inf' ? 'inf' : 'hunter';
  const err = validateNewMatch(mapKey, r.winners, r.losers);
  const valid = !err;
  const players = sortedPlayers();

  const chips = (team) =>
    players
      .map((p) => {
        const mine = team === 'winners' ? r.winners : r.losers;
        const other = team === 'winners' ? r.losers : r.winners;
        const sel = mine.indexOf(p.id) !== -1;
        const inOther = other.indexOf(p.id) !== -1;
        const st = S.byId[p.id] ? S.byId[p.id][mapKey] : { w: 0, l: 0, games: 0, rate: 0 };
        const cls = ['pchip', sel ? ('on ' + (team === 'winners' ? 'win' : 'lose')) : '', inOther ? 'other' : ''].join(' ').replace(/\s+/g, ' ').trim();
        return `<button type="button" class="${cls}" data-action="toggle-record-pick" data-team="${team}" data-id="${escapeHtml(p.id)}" aria-pressed="${sel}">
          <span class="pchip-name">${escapeHtml(p.name)}</span>
          <span class="pchip-meta">${st.w}-${st.l} · ${rateText(st)}</span>
        </button>`;
      })
      .join('');

  let preview = `<span class="pv-hint">${escapeHtml(err)}</span>`;
  if (valid) {
    const wNames = namesOf(r.winners).join(', ');
    const lNames = namesOf(r.losers).join(', ');
    preview = `<div class="pv-side"><span class="pv-label win">🏆 승리 ${r.winners.length}명</span><span class="pv-names">${escapeHtml(wNames)}</span></div>
      <div class="pv-side"><span class="pv-label lose">💀 패배 ${r.losers.length}명</span><span class="pv-names">${escapeHtml(lNames)}</span></div>`;
  }

  const last = latestKnownMatch();
  const lastMap = last ? safeMapKey(last.map) : null;
  const lastW = last ? namesOf(last.winners) : [];
  const lastL = last ? namesOf(last.losers) : [];
  const lastLine =
    last && lastMap
      ? `${MAP_LABEL[lastMap]} · 🏆 ${escapeHtml(lastW.join(', ') || '—')} vs 💀 ${escapeHtml(lastL.join(', ') || '—')}`
      : '아직 기록된 경기가 없어요';
  const canSwap = r.winners.length > 0 || r.losers.length > 0 || !!last;
  const wSummary = r.winners.length ? namesOf(r.winners).join(', ') : '선택 없음';
  const lSummary = r.losers.length ? namesOf(r.losers).join(', ') : '선택 없음';

  const memoChipHtml = MEMO_CHIPS.map((chip) => {
    const on = String(r.memo || '').trim() === chip;
    return `<button type="button" class="memo-chip${on ? ' on' : ''}" data-action="memo-chip" data-chip="${escapeHtml(chip)}" aria-pressed="${on}">${escapeHtml(chip)}</button>`;
  }).join('');

  return `<section class="tab-page" aria-label="경기 기록">
    <div class="open-badge" role="note">🔓 로그인·권한 제한 없이 팀원 누구나 바로 기록·수정·삭제할 수 있어요</div>

    <div class="card record-card">
      <div class="card-head">
        <h2>⚔️ 새 경기 기록</h2>
        <span class="sub">저장하면 12명 화면에 즉시 반영!</span>
      </div>

      <div class="pick-summary" aria-live="polite">
        <div class="ps-side win">
          <span class="ps-label">🏆 승리팀</span>
          <span class="ps-count">${r.winners.length}<small>명</small></span>
          <span class="ps-names${r.winners.length ? '' : ' empty'}">${escapeHtml(wSummary)}</span>
        </div>
        <div class="ps-side lose">
          <span class="ps-label">💀 패배팀</span>
          <span class="ps-count">${r.losers.length}<small>명</small></span>
          <span class="ps-names${r.losers.length ? '' : ' empty'}">${escapeHtml(lSummary)}</span>
        </div>
      </div>

      <div class="rematch-box${last ? '' : ' empty'}">
        <div class="rematch-head">
          <span class="rematch-title">🔁 리매치 빠른 채우기</span>
          <span class="rematch-last">${lastLine}</span>
        </div>
        <div class="rematch-btns">
          <button type="button" class="btn rematch-btn" data-action="rematch-load"${last ? '' : ' disabled'}>↩ 방금 멤버 그대로</button>
          <button type="button" class="btn rematch-btn" data-action="rematch-swap"${canSwap ? '' : ' disabled'}>⇄ 승·패 뒤집기</button>
        </div>
      </div>

      <div class="field-label">맵 선택</div>
      <div class="seg" role="group" aria-label="맵 선택">${segHtml([['hunter', '헌터'], ['inf', '무한']], mapKey, 'set-record-map')}</div>

      <div class="field-label win">🏆 승리팀 선수 <span class="count big-count">${r.winners.length}명</span></div>
      <div class="chips">${chips('winners')}</div>

      <div class="field-label lose">💀 패배팀 선수 <span class="count big-count">${r.losers.length}명</span></div>
      <div class="chips">${chips('losers')}</div>

      <label class="field-label" for="recordMemo">한줄 메모 (선택) <span class="memo-quick-hint">원탭 칩</span></label>
      <div class="memo-chips" role="group" aria-label="메모 원탭 칩">${memoChipHtml}</div>
      <input id="recordMemo" class="input" type="text" maxlength="80" autocomplete="off" placeholder="예: 점심내기 3:3 · 박 터뜨리기" value="${escapeHtml(r.memo)}">

      <div class="save-preview${valid ? ' ready' : ''}">${preview}</div>
      <button type="button" class="btn primary big full" data-action="save-record"${valid ? '' : ' disabled'}>✅ 경기 저장</button>
    </div>

    <div class="card tip-card">
      <p class="tiny">💡 <b>리매치 3초 컷!</b> 방금 끝난 판과 멤버가 같으면 <b>↩ 방금 멤버 그대로</b>, 승패가 뒤바뀌면 <b>⇄ 승·패 뒤집기</b> 한 번이면 끝나요.</p>
      <p class="tiny">💡 <b>팀전도 한 번에!</b> 3:3 팀전이면 승리팀 3명, 패배팀 3명을 각각 탭해 한 경기로 저장하세요.</p>
      <p class="tiny">💡 다른 팀에 이미 고른 선수를 탭하면 그 팀으로 <b>자동 이동</b>합니다.</p>
      <p class="tiny">💡 잘못 기록한 경기는 <b>순위표 탭 → 최근 경기</b>에서 두 번 탭해서 삭제할 수 있어요. 5팀 풀리그(3선승) 결과는 <b>승부의 신</b> 탭에 따로 기록되고, 개인 맵별 전적에는 자동 합산되지 않아요.</p>
    </div>
  </section>`;
}

/* ------------------------------------------------------------------ */
/* Render — oracle tab (v4: 5팀 자유 매치 리그 · 그날그날 바로 등록)       */
/* ------------------------------------------------------------------ */

function leagueValidIds() {
  return new Set(state.players.map((p) => p.id));
}

function leagueOrderIndex(id) {
  const i = state.players.findIndex((p) => p.id === id);
  return i === -1 ? 999 : i;
}

function leagueVotersHtml(match) {
  const validIds = leagueValidIds();
  const cnt = leagueVoteCounts(match, validIds);
  const list = cnt.list.slice().sort((a, b) => leagueOrderIndex(a.id) - leagueOrderIndex(b.id));
  if (!list.length) return '<span class="voter-none">아직 아무도 예측하지 않았어요</span>';
  const closed = match.status === 'closed';
  return list
    .map((v) => {
      const name = nameOf(v.id);
      const g = closed ? gradeLeaguePick(v.pick, match) : null;
      const cls = ['voter-chip', v.side];
      let gradeHtml = '';
      if (g) {
        cls.push('graded', g.points === 3 ? 'g3' : g.points === 1 ? 'g1' : 'g0');
        const gText = g.points === 3 ? '+3 🎯' : g.points === 1 ? '+1 ✓' : '0';
        gradeHtml = `<b class="grade">${gText}</b>`;
      }
      return `<span class="${cls.join(' ')}">${escapeHtml(name)}: ${escapeHtml(v.score)}${gradeHtml}</span>`;
    })
    .join('');
}

function leagueVoteBoxHtml(match) {
  const validIds = leagueValidIds();
  const cnt = leagueVoteCounts(match, validIds);
  const aW = Math.max(0, Math.min(100, cnt.pctA));
  const bW = 100 - aW;
  return `<div class="vote-box league-vote-box">
    <div class="vote-head">
      <span class="vote-title">🗳️ 실시간 예측 현황</span>
      <span class="vote-total">총 ${cnt.total}표</span>
    </div>
    <div class="vote-bar" role="img" aria-label="A팀 ${cnt.pctA}%, B팀 ${cnt.pctB}%">
      <span class="vote-fill a" style="width:${cnt.total ? aW : 0}%"></span>
      <span class="vote-fill b" style="width:${cnt.total ? bW : 0}%"></span>
    </div>
    <div class="vote-counts">
      <span class="vc a">A ${cnt.A}표 · ${cnt.pctA}%</span>
      <span class="vc b">${cnt.pctB}% · ${cnt.B}표 B</span>
    </div>
    <div class="voters league-voters">${leagueVotersHtml(match)}</div>
  </div>`;
}

function leagueScoreButtonsHtml(match, action, mine) {
  const sideRow = (side) => {
    const teamId = side === 'a' ? match.teamA : match.teamB;
    const label = side === 'a' ? 'A' : 'B';
    const btns = LEAGUE_SCORE_OPTIONS.filter((pick) => pick.indexOf(side + ':') === 0)
      .map((pick) => {
        const p = parseLeaguePick(pick);
        const on = action === 'league-vote' && mine === pick;
        return `<button type="button" class="score-btn ${side}${on ? ' on' : ''}" data-action="${action}" data-match="${escapeHtml(match.id)}" data-pick="${escapeHtml(pick)}" aria-pressed="${on}" aria-label="${label}팀 ${escapeHtml(leagueTeamName(teamId))} ${p.score} 승리">${p.score}${on ? ' ✓' : ''}</button>`;
      })
      .join('');
    return `<div class="score-group ${side}">
      <div class="score-group-label ${side}"><b>${label}</b> · ${escapeHtml(leagueTeamName(teamId))} 승리</div>
      <div class="score-row">${btns}</div>
    </div>`;
  };
  return `<div class="score-picker">${sideRow('a')}${sideRow('b')}</div>`;
}

function leagueVoteControlsHtml(match) {
  if (match.status === 'closed') return '';
  const me = myPlayer();
  const mine = me ? (match.votes || {})[me.id] || '' : '';
  let hint;
  if (!me) hint = '🙋 <b>내 이름</b>을 선택하면 바로 투표할 수 있어요.';
  else if (mine) hint = `현재 내 예측: <b class="${mine.indexOf('a') === 0 ? 'a' : 'b'}">${escapeHtml(leaguePickLabel(mine))}</b> · 결과 확정 전까지 언제든 바꿀 수 있어요.`;
  else hint = `${escapeHtml(me.name)}의 예측 — 6개 중 하나를 원탭! 확정 전까지 변경 가능해요.`;
  return `<div class="my-vote league-vote">
    <div class="my-vote-head">
      <span class="my-vote-label">🗳️ ${me ? `<b>${escapeHtml(me.name)}</b>의 예측` : '예측 투표'}</span>
    </div>
    ${leagueScoreButtonsHtml(match, 'league-vote', mine)}
    <p class="tiny vote-hint">${hint}</p>
  </div>`;
}

function leagueResultPanelHtml(match) {
  if (match.status === 'closed') return '';
  const open = state.leagueView.resultOpen === match.id;
  const btn = `<button type="button" class="btn ghost full league-result-toggle" data-action="league-result-toggle" data-match="${escapeHtml(match.id)}" aria-expanded="${open}">${open ? '▲ 결과 입력 닫기' : '🏁 결과 입력'}</button>`;
  if (!open) return btn;
  return `${btn}
  <div class="result-panel">
    <p class="tiny">실제 결과를 선택하면 확인창이 뜨고, 확정 즉시 <b>투표자 전원이 3점/1점/0점으로 자동 채점</b>돼요. 누구나 입력할 수 있어요.</p>
    ${leagueScoreButtonsHtml(match, 'league-result', '')}
  </div>`;
}

function leagueMemoEditorHtml(match) {
  const id = escapeHtml(match.id);
  return `<div class="league-memo-edit">
    <input id="leagueMemoInput" class="input" type="text" maxlength="80" autocomplete="off" placeholder="예: 오늘 20시 · 1차전" value="${escapeHtml(state.leagueView.memoDraft)}">
    <div class="league-memo-btns">
      <button type="button" class="btn small primary" data-action="league-memo-save" data-match="${id}">저장</button>
      <button type="button" class="btn small ghost" data-action="league-memo-cancel">취소</button>
    </div>
  </div>`;
}

function leagueMemoLineHtml(match) {
  const memo = String(match.memo || '').trim();
  return memo ? `<div class="league-memo">📝 ${escapeHtml(memo)}</div>` : '';
}

function renderOpenLeagueCard(match) {
  const id = escapeHtml(match.id);
  const aName = leagueTeamName(match.teamA);
  const bName = leagueTeamName(match.teamB);
  const cnt = leagueVoteCounts(match, leagueValidIds());
  const when = formatWhen(leagueCreatedMs(match));
  const pending = isPending('league', match.id);
  const memo = String(match.memo || '').trim();
  return `<article class="card league-card open" data-match="${id}">
    <div class="league-card-head">
      <span class="league-state open">예측중</span>
      ${when ? `<span class="league-when">🕒 ${escapeHtml(when)}</span>` : ''}
      <button type="button" class="del-btn league-del${pending ? ' armed' : ''}" data-action="league-delete" data-match="${id}">${pending ? '한 번 더 탭!' : '삭제'}</button>
    </div>
    ${leagueMemoLineHtml(match)}
    <div class="league-face">
      <div class="lf-team a">
        <span class="lf-tag a">A</span>
        <span class="lf-name">${escapeHtml(aName)}</span>
      </div>
      <span class="lf-center">VS</span>
      <div class="lf-team b">
        <span class="lf-tag b">B</span>
        <span class="lf-name">${escapeHtml(bName)}</span>
      </div>
    </div>
    ${leagueVoteBoxHtml(match)}
    ${leagueVoteControlsHtml(match)}
    ${leagueResultPanelHtml(match)}
    <div class="league-foot">
      <div class="league-foot-row">
        <span class="tiny">결과가 확정되면 자동 채점돼요 · 예측 ${cnt.total}표</span>
        <button type="button" class="link-btn" data-action="league-memo-edit" data-match="${id}">✏️ ${memo ? '메모 수정' : '메모 추가'}</button>
      </div>
      ${state.leagueView.memoEdit === match.id ? leagueMemoEditorHtml(match) : ''}
    </div>
  </article>`;
}

function renderClosedLeagueCard(match) {
  const id = escapeHtml(match.id);
  const sc = leagueScoreLine(match);
  const aName = leagueTeamName(match.teamA);
  const bName = leagueTeamName(match.teamB);
  const winA = match.winner === 'a';
  const winB = match.winner === 'b';
  const cnt = leagueVoteCounts(match, leagueValidIds());
  const when = formatWhen(leagueCreatedMs(match));
  const memo = String(match.memo || '').trim();
  return `<article class="card league-card closed" data-match="${id}">
    <div class="league-card-head">
      <span class="league-state closed">완료 ${escapeHtml(match.score || '')}</span>
      ${when ? `<span class="league-when">🕒 ${escapeHtml(when)}</span>` : ''}
    </div>
    ${leagueMemoLineHtml(match)}
    <div class="league-face">
      <div class="lf-team a${winA ? ' win' : ''}">
        <span class="lf-tag a">A</span>
        <span class="lf-name">${escapeHtml(aName)}</span>
        ${sc ? `<span class="lf-score">${sc.a}</span>` : ''}
      </div>
      <span class="lf-center">${sc ? ':' : 'VS'}</span>
      <div class="lf-team b${winB ? ' win' : ''}">
        <span class="lf-tag b">B</span>
        <span class="lf-name">${escapeHtml(bName)}</span>
        ${sc ? `<span class="lf-score">${sc.b}</span>` : ''}
      </div>
    </div>
    ${leagueVoteBoxHtml(match)}
    <div class="league-foot">
      <div class="league-foot-row">
        <span class="tiny">채점 완료 · 예측 ${cnt.total}표</span>
        <button type="button" class="link-btn" data-action="league-reopen" data-match="${id}">↩ 결과 되돌리기</button>
      </div>
      <div class="league-foot-row">
        <button type="button" class="link-btn" data-action="league-memo-edit" data-match="${id}">✏️ ${memo ? '메모 수정' : '메모 추가'}</button>
      </div>
      ${state.leagueView.memoEdit === match.id ? leagueMemoEditorHtml(match) : ''}
    </div>
  </article>`;
}

function renderLeagueMeBar() {
  const me = myPlayer();
  if (!me) {
    const opts = sortedPlayers()
      .map((p) => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)}</option>`)
      .join('');
    return `<div class="card my-vote empty league-me-bar">
      <label class="my-vote-label" for="leagueMyName">🙋 투표할 내 이름을 선택하세요</label>
      <select id="leagueMyName" class="select" data-change="set-my-player" aria-label="내 이름 선택">
        <option value="">— 내 이름 선택 —</option>
        ${opts}
      </select>
    </div>`;
  }
  return `<div class="league-me-set">
    <span>🙋 <b>${escapeHtml(me.name)}</b>으로 예측 중</span>
    <button type="button" class="link-btn" data-action="tab" data-tab="players">이름 변경</button>
  </div>`;
}

function renderLeagueStandings() {
  const rows = computeLeagueStandings(state.league);
  const body = rows
    .map((r) => {
      const lead = r.rank === 1 && r.played > 0;
      const diffText = r.diff > 0 ? '+' + r.diff : String(r.diff);
      const dCls = r.diff > 0 ? 'dplus' : r.diff < 0 ? 'dminus' : 'dzero';
      return `<div class="league-trow${lead ? ' lead' : ''}">
        <span class="lg-rank${lead ? ' crown' : ''}">${lead ? '👑' : r.rank}</span>
        <span class="lg-team">${escapeHtml(r.name)}</span>
        <span class="lg-num w">${r.w}</span>
        <span class="lg-num l">${r.l}</span>
        <span class="lg-num sets">${r.gw}-${r.gl}<small class="${dCls}">(${diffText})</small></span>
        <span class="lg-num played">${r.played}</span>
      </div>`;
    })
    .join('');
  return `<div class="card league-standings">
    <div class="card-head">
      <h2>🏆 5팀 리그 순위표</h2>
      <span class="sub">승수 → 세트득실</span>
    </div>
    <div class="league-table" role="table" aria-label="5팀 리그 순위표">
      <div class="league-thead" role="row">
        <span>#</span><span>팀</span><span>승</span><span>패</span><span>세트득실</span><span>경기</span>
      </div>
      ${body}
    </div>
  </div>`;
}

function renderLeagueRanking() {
  const board = computeLeagueRanking(state.players, state.league);
  const participants = board.filter((r) => r.attempts > 0).length;
  if (!participants) {
    return `<div class="card oracle-rank league-rank compact">
      <div class="card-head">
        <h2>👑 승부의 신 랭킹</h2>
      </div>
      <p class="rank-locked">첫 매치 결과를 확정하면 예측왕 순위가 열려요!</p>
    </div>`;
  }
  const rows = board
    .map((r) => {
      const rateStr = r.attempts ? Math.round(r.rate * 100) + '%' : '—';
      const badge = r.isTop ? '👑' : r.rank;
      return `<li class="oracle-row${r.isTop ? ' top' : ''}${r.isLast ? ' last' : ''}">
        <span class="rank-badge${r.isTop ? ' crown' : ''}">${badge}</span>
        <div class="oracle-main">
          <div class="oracle-name">${escapeHtml(r.name)}${r.id === state.myId ? '<span class="me-tag">나</span>' : ''}${r.isTop ? '<span class="title-tag">승부의 신</span>' : ''}${r.isLast ? '<span class="title-tag dead">꼴찌</span>' : ''}</div>
          <div class="oracle-sub">완벽 3점 <b>${r.exact}회</b> · 승리 1점 <b>${r.hits}회</b> · 적중률 ${rateStr} · 참여 ${r.attempts}경기</div>
        </div>
        <div class="oracle-pts"><strong>${r.points}</strong><span>점</span></div>
      </li>`;
    })
    .join('');
  return `<div class="card oracle-rank league-rank">
    <div class="card-head">
      <h2>👑 승부의 신 랭킹</h2>
      <span class="sub">총점 → 완벽 적중 → 적중률</span>
    </div>
    <ul class="oracle-list">${rows || '<li class="empty-li">선수가 없어요.</li>'}</ul>
    <p class="tiny checksum-note">${participants >= 2 ? '1위 👑 승부의 신 · 최하위 💀 꼴찌 배지는 종료된 경기에 참여한 사람이 2명 이상일 때 표시돼요.' : '종료된 경기에 예측하면 점수와 순위가 쌓이기 시작해요.'} 동점이면 완벽 적중 → 승리 적중 → 적중률 순.</p>
  </div>`;
}

function leagueTeamChipsHtml(side, selected, excludeId) {
  return LEAGUE_TEAMS.filter((t) => t.id !== excludeId)
    .map((t) => {
      const on = t.id === selected;
      return `<button type="button" class="team-chip ${side}${on ? ' on' : ''}" data-action="league-pick-team" data-side="${side}" data-team="${escapeHtml(t.id)}" aria-pressed="${on}">${escapeHtml(t.name)}</button>`;
    })
    .join('');
}

function renderLeagueNewForm(err) {
  const v = state.leagueView;
  const aName = leagueTeamName(v.teamA);
  const bName = leagueTeamName(v.teamB);
  const preview =
    v.teamA && v.teamB
      ? `<div class="league-new-preview"><span class="a">A · ${escapeHtml(aName)}</span><b>VS</b><span class="b">B · ${escapeHtml(bName)}</span></div>`
      : '';
  return `<div class="card league-new-form">
    <div class="lnf-row">
      <div class="field-label a">팀A <span class="tiny">파랑</span></div>
      <div class="team-chips">${leagueTeamChipsHtml('a', v.teamA, '')}</div>
    </div>
    <div class="lnf-row">
      <div class="field-label b">팀B <span class="tiny">빨강</span></div>
      ${v.teamA ? `<div class="team-chips">${leagueTeamChipsHtml('b', v.teamB, v.teamA)}</div>` : '<p class="tiny team-hint">팀A를 먼저 고르면 나머지 4팀 중에서 고를 수 있어요.</p>'}
    </div>
    <label class="field-label" for="leagueNewMemo">일시 · 메모 (선택)</label>
    <input id="leagueNewMemo" class="input" type="text" maxlength="80" autocomplete="off" placeholder="예: 오늘 20시 · 1차전" value="${escapeHtml(v.memo)}">
    ${preview}
    <p class="tiny lnf-hint">${escapeHtml(err || '준비 완료! ⚔️ 매치 등록을 누르면 바로 열려요 · 횟수 제한 없음')}</p>
    <button type="button" class="btn primary big full" data-action="league-create"${err ? ' disabled' : ''}>⚔️ 매치 등록</button>
  </div>`;
}

function renderLeagueClosedAccordion(closedList) {
  const open = !!state.leagueView.closedOpen;
  const n = closedList.length;
  const body = n
    ? closedList.map(renderClosedLeagueCard).join('')
    : '<div class="card empty-card small"><p class="tiny">아직 완료된 매치가 없어요. 진행중인 매치의 결과를 입력하면 여기에 쌓여요!</p></div>';
  return `<div class="league-closed">
    <button type="button" class="closed-acc-btn" data-action="league-closed-toggle" aria-expanded="${open}" aria-controls="leagueClosedBody">
      <span class="closed-acc-title">✅ 완료된 매치 <span class="pill">${n}경기</span></span>
      <span class="closed-acc-caret" aria-hidden="true">${open ? '▲' : '▼'}</span>
    </button>
    ${open ? `<div id="leagueClosedBody" class="closed-acc-body">${body}</div>` : ''}
  </div>`;
}

function renderOracle() {
  if (!state.players.length) return renderEmptyPlayers();
  const v = state.leagueView;
  const all = sortLeagueMatches(state.league);
  const openList = all.filter((m) => m.status !== 'closed');
  const closedList = all.filter((m) => m.status === 'closed');
  const newErr = validateNewLeagueMatch(v.teamA, v.teamB);
  const openCards = openList.length
    ? openList.map(renderOpenLeagueCard).join('')
    : `<div class="card empty-card small league-empty">
        <div class="empty-ico">⚔️</div>
        <p class="tiny">아직 열린 매치가 없어요. 위 '+ 새 매치 열기'로 오늘 대진을 등록해 보세요!</p>
      </div>`;

  return `<section class="tab-page" aria-label="승부의 신">
    <div class="oracle-hero">
      <div class="oracle-hero-ico">🔮</div>
      <div class="oracle-hero-text">
        <h2>승부의 신 · 5팀 리그</h2>
        <p class="tiny">매치가 잡힐 때마다 그날그날 바로 등록하고, 6개 스코어 중 하나를 원탭 예측!</p>
      </div>
    </div>

    <div class="oracle-badges">
      <span class="open-badge oracle" role="note">🔓 로그인 없이 누구나 가능</span>
      <span class="rule-badge-bar" role="note">승리만 +1 · 스코어까지 +3 · 오답 0</span>
    </div>

    ${renderLeagueStandings()}

    ${renderLeagueRanking()}

    <div class="league-new-wrap">
      <button type="button" class="btn primary big full league-new-btn" data-action="league-new-toggle" aria-expanded="${v.formOpen}">${v.formOpen ? '✕ 새 매치 닫기' : '+ 새 매치 열기'}</button>
      ${v.formOpen ? renderLeagueNewForm(newErr) : ''}
    </div>

    <div class="section-title"><span>⚔️ 진행중인 매치</span><span class="pill">${openList.length}</span></div>
    ${openList.length ? renderLeagueMeBar() : ''}
    ${openCards}

    ${renderLeagueClosedAccordion(closedList)}
  </section>`;
}

/* ------------------------------------------------------------------ */
/* Render — players tab                                                */
/* ------------------------------------------------------------------ */

function renderPlayers() {
  const S = computeStats(state.players, state.matches);
  const me = myPlayer();
  const players = sortedPlayers();
  const opts = players
    .map((p) => `<option value="${escapeHtml(p.id)}"${p.id === state.myId ? ' selected' : ''}>${escapeHtml(p.name)}${p.id === state.myId ? ' (나)' : ''}</option>`)
    .join('');

  const list = players.length
    ? players
        .map((p) => {
          const st = S.byId[p.id] || { all: { w: 0, l: 0, games: 0, rate: 0 } };
          const all = st.all;
          return `<li class="player-item">
            <div class="player-main">
              <div class="player-name">${escapeHtml(p.name)}${p.id === state.myId ? '<span class="me-tag">나</span>' : ''}</div>
              <div class="tiny">${escapeHtml(p.code || p.id)} · 종합 ${all.w}승 ${all.l}패 (${rateText(all)})</div>
            </div>
            <button type="button" class="del-btn" data-action="delete-player" data-id="${escapeHtml(p.id)}">삭제</button>
          </li>`;
        })
        .join('')
    : '<li class="empty-li">등록된 선수가 없어요. 아래에서 추가해 보세요.</li>';

  return `<section class="tab-page" aria-label="선수 관리">
    <div class="card myname-card">
      <div class="card-head">
        <h2>🙋 내 기기 이름 설정</h2>
      </div>
      <p class="tiny">승부의 신에서 투표할 때 <b>본인 이름이 자동 선택</b>돼요. 이 기기에만 저장되고 다른 사람에게는 보이지 않아요.</p>
      <select class="select big" data-change="set-my-player" aria-label="내 이름 설정">
        <option value="">— 선택 안 함 —</option>
        ${opts}
      </select>
      <div class="my-current">${me ? `현재 내 이름: <b>${escapeHtml(me.name)}</b>` : '아직 선택하지 않았어요'}</div>
    </div>

    <div class="card">
      <div class="card-head">
        <h2>➕ 선수 추가</h2>
        <span class="sub">총 ${players.length}명</span>
      </div>
      <form class="add-player-form" data-form="add-player" autocomplete="off">
        <input id="newPlayerName" class="input" type="text" maxlength="16" placeholder="새 선수 이름 (최대 16자)" value="${escapeHtml(state.playerNewName)}">
        <button class="btn primary" type="submit">추가</button>
      </form>
      <p class="tiny">새 선수는 0승 0패에서 시작해요. 초기 전적을 바꾸려면 Firebase 콘솔에서 수정하면 됩니다.</p>
    </div>

    <div class="card">
      <div class="card-head">
        <h2>👥 선수 목록</h2>
        <span class="sub">${players.length}명</span>
      </div>
      <ul class="player-list">${list}</ul>
    </div>

    <div class="card rules-card">
      <div class="card-head">
        <h2>🛡️ Firestore 보안 규칙</h2>
      </div>
      <p class="tiny">Firestore <b>'테스트 모드'는 30일(약 2027-01-28) 후 만료</b>돼서 그 뒤에는 앱이 멈춰요. 아래 규칙을 콘솔에 게시하면 <b>계속 무료로</b> 동작합니다.</p>
      <ol class="rule-steps">
        <li><a href="${escapeHtml(CONSOLE_RULES_URL)}" target="_blank" rel="noopener noreferrer">Firebase 콘솔 → Firestore → 규칙</a> 열기</li>
        <li>아래 내용 전체를 복사해서 붙여넣기</li>
        <li><b>게시</b> 누르기 (만료일 안에 한 번만!)</li>
      </ol>
      <pre class="rules-pre" id="rulesPre" tabindex="0">${escapeHtml(RULES_TEXT)}</pre>
      <button type="button" class="btn full" data-action="copy-rules">📋 규칙 전체 복사</button>
      <p class="tiny">같은 내용이 배포 폴더의 <b>firestore.rules</b> 파일에도 들어 있어요. 규칙은 '링크를 아는 팀원 모두가 읽고 쓰기 가능'한 공용 보드 방식이라, 링크는 팀 밖으로 공유하지 마세요.</p>
    </div>
  </section>`;
}

/* ------------------------------------------------------------------ */
/* Render — root                                                       */
/* ------------------------------------------------------------------ */

function render() {
  updateChrome();
  const view = document.getElementById('view');
  if (!view) return;

  let html;
  if (state.conn === 'error' && !state.players.length) {
    html = renderFatal();
  } else if (!state.loaded.players) {
    html = `<section class="tab-page"><div class="loading"><span class="spinner"></span><p>전적 불러오는 중…</p></div></section>`;
  } else if (state.tab === 'record') {
    html = renderRecord();
  } else if (state.tab === 'oracle') {
    html = renderOracle();
  } else if (state.tab === 'players') {
    html = renderPlayers();
  } else {
    html = renderRank();
  }

  const active = document.activeElement;
  const focusId = active && active.id ? active.id : null;
  view.innerHTML = html;
  if (focusId) {
    const again = document.getElementById(focusId);
    if (again && typeof again.focus === 'function' && again !== active) {
      // 값 입력 중이던 칸이 리렌더로 사라졌다면 포커스 복원 (커서는 끝으로)
      again.focus();
      if (typeof again.setSelectionRange === 'function' && typeof again.value === 'string') {
        try {
          again.setSelectionRange(again.value.length, again.value.length);
        } catch (_) {
          /* ignore */
        }
      }
    }
  }
}

function renderModal() {
  const root = document.getElementById('modalRoot');
  if (!root) return;
  if (!state.modal) {
    root.innerHTML = '';
    root.classList.remove('open');
    document.body.classList.remove('modal-open');
    return;
  }
  const m = state.modal;
  root.innerHTML = `<div class="modal-backdrop" data-action="modal-cancel"></div>
    <div class="modal-sheet" role="dialog" aria-modal="true" aria-label="${escapeHtml(m.title)}">
      <h3 class="modal-title">${escapeHtml(m.title)}</h3>
      <div class="modal-body">${m.bodyHtml}</div>
      <div class="modal-actions">
        <button type="button" class="btn ghost" data-action="modal-cancel">취소</button>
        <button type="button" class="btn ${m.danger ? 'danger' : 'primary'}" data-action="modal-ok">${escapeHtml(m.confirmText || '확인')}</button>
      </div>
    </div>`;
  root.classList.add('open');
  document.body.classList.add('modal-open');
}

function openConfirm(opts) {
  state.modal = {
    title: opts.title || '확인',
    bodyHtml: opts.bodyHtml || '',
    confirmText: opts.confirmText || '확인',
    danger: !!opts.danger,
    onConfirm: opts.onConfirm || null,
  };
  renderModal();
}

function closeModal() {
  state.modal = null;
  renderModal();
}

/* ------------------------------------------------------------------ */
/* Actions                                                             */
/* ------------------------------------------------------------------ */

function isPending(kind, id) {
  return !!(state.pendingDelete && state.pendingDelete.kind === kind && state.pendingDelete.id === id);
}

let pendingTimer = null;
function armDelete(kind, id) {
  state.pendingDelete = { kind, id };
  render();
  clearTimeout(pendingTimer);
  pendingTimer = setTimeout(() => {
    if (state.pendingDelete && state.pendingDelete.kind === kind && state.pendingDelete.id === id) {
      state.pendingDelete = null;
      render();
    }
  }, 3200);
}

function setMyPlayer(id) {
  const next = id && state.players.some((p) => p.id === id) ? id : '';
  state.myId = next;
  writeStored(LS_MY, next);
  const p = myPlayer();
  showToast(p ? `🙋 내 이름을 ${p.name}(으)로 설정했어요!` : '내 이름 설정을 해제했어요');
  render();
}

function saveRecord() {
  const r = state.record;
  const mapKey = safeMapKey(r.map);
  const err = validateNewMatch(mapKey, r.winners, r.losers);
  if (err) {
    showToast('⚠️ ' + err);
    return;
  }
  const pm = playerMap();
  const winners = r.winners.slice();
  const losers = r.losers.slice();
  const payload = {
    map: mapKey,
    winners,
    losers,
    winnerNames: winners.map((id) => (pm[id] ? pm[id].name : '삭제된 선수')),
    loserNames: losers.map((id) => (pm[id] ? pm[id].name : '삭제된 선수')),
    memo: String(r.memo || '').trim().slice(0, 80),
    source: 'manual',
    createdAt: serverTimestamp(),
    createdAtMs: Date.now(),
  };
  const localRec = { map: mapKey, winners: winners.slice(), losers: losers.slice(), at: Date.now() };
  state.lastRecord = localRec;
  state.record.winners = [];
  state.record.losers = [];
  state.record.memo = '';
  render();
  addDoc(collection(db, 'matches'), payload)
    .then(() => showToast(`✅ ${MAP_LABEL[mapKey]} 경기 저장 완료! ↩ 방금 멤버 그대로 1탭으로 바로 다음 판`))
    .catch((e) => {
      if (state.lastRecord === localRec) {
        state.lastRecord = null;
        render();
      }
      showToast('❌ 저장 실패: ' + friendlyError(e));
    });
}

/* ------------------------------------------------------------------ */
/* v4 승부의 신 5팀 자유 매치 actions                                   */
/* ------------------------------------------------------------------ */

async function createLeagueMatch() {
  if (state.leagueSaving) return;
  const v = state.leagueView;
  const err = validateNewLeagueMatch(v.teamA, v.teamB);
  if (err) {
    showToast('⚠️ ' + err);
    return;
  }
  const payload = {
    teamA: v.teamA,
    teamB: v.teamB,
    memo: cleanLeagueMemo(v.memo),
    status: 'open',
    winner: '',
    score: '',
    votes: {},
    createdAt: serverTimestamp(),
    createdAtMs: Date.now(),
  };
  state.leagueSaving = true;
  try {
    await addDoc(collection(db, 'league_matches'), payload);
    v.teamA = '';
    v.teamB = '';
    v.memo = '';
    v.formOpen = false;
    render();
    showToast(`⚔️ 새 매치를 열었어요! ${leagueTeamName(payload.teamA)} vs ${leagueTeamName(payload.teamB)}`);
  } catch (e) {
    showToast('❌ 매치 등록 실패: ' + friendlyError(e));
  } finally {
    state.leagueSaving = false;
  }
}

function deleteLeagueMatch(matchId) {
  deleteDoc(doc(db, 'league_matches', matchId))
    .then(() => showToast('🗑️ 매치를 삭제했어요'))
    .catch((e) => showToast('❌ 삭제 실패: ' + friendlyError(e)));
}

async function leagueVote(matchId, pick) {
  const me = myPlayer();
  if (!me) {
    showToast('🙋 먼저 내 이름을 선택해 주세요');
    return;
  }
  const match = state.league.find((m) => m.id === matchId);
  if (!match || match.status === 'closed') {
    showToast('이미 결과가 확정된 경기예요');
    return;
  }
  const p = parseLeaguePick(pick);
  if (!p) return;
  try {
    await updateDoc(doc(db, 'league_matches', matchId), { ['votes.' + me.id]: pick });
    showToast(`🗳️ ${me.name} → ${leaguePickLabel(pick)} 예측!`);
  } catch (e) {
    showToast('❌ 투표 실패: ' + friendlyError(e));
  }
}

function askLeagueResult(match, pick) {
  const p = parseLeaguePick(pick);
  if (!p) return;
  const winnerName = leagueTeamName(p.side === 'a' ? match.teamA : match.teamB);
  const loserName = leagueTeamName(p.side === 'a' ? match.teamB : match.teamA);
  const validIds = leagueValidIds();
  const votes = match.votes || {};
  let exact = 0;
  let hit = 0;
  let miss = 0;
  Object.keys(votes).forEach((id) => {
    if (!validIds.has(id)) return;
    const g = gradeLeaguePick(votes[id], { status: 'closed', winner: p.side, score: p.score });
    if (!g) return;
    if (g.points === 3) exact += 1;
    else if (g.points === 1) hit += 1;
    else miss += 1;
  });
  const total = exact + hit + miss;
  openConfirm({
    title: `🏁 ${winnerName} ${p.score} 승리로 확정할까요?`,
    bodyHtml: `<p class="modal-lead"><b>${escapeHtml(leagueTeamName(match.teamA))} vs ${escapeHtml(leagueTeamName(match.teamB))}</b>${match.memo ? ` · 📝 ${escapeHtml(match.memo)}` : ''}</p>
      <div class="modal-box">
        <div class="mb-row win">🏆 ${escapeHtml(winnerName)} ${p.score} 승</div>
        <div class="mb-row lose">💀 ${escapeHtml(loserName)}</div>
      </div>
      <p class="tiny">${total ? `투표자 ${total}명 자동 채점 — 완벽 적중 ${exact}명 <b>+3점 🎯</b> · 승리 적중 ${hit}명 <b>+1점 ✓</b> · 오답 ${miss}명 0점` : '아직 투표자가 없어요. 결과만 확정됩니다.'}</p>
      <p class="tiny">확정 즉시 ① 리그 순위표 ② 승부의 신 랭킹이 업데이트돼요. 잘못 입력했으면 <b>'결과 되돌리기'</b>로 되돌릴 수 있어요.</p>
      <p class="tiny">※ 개인 맵별 전적('경기 기록')에는 자동 합산되지 않아요.</p>`,
    confirmText: '결과 확정',
    danger: false,
    onConfirm: () => closeLeagueMatch(match.id, p.side, p.score),
  });
}

async function closeLeagueMatch(matchId, winner, score) {
  const match = state.league.find((m) => m.id === matchId);
  if (!match || match.status === 'closed') {
    showToast('이미 결과가 확정된 경기예요');
    return;
  }
  try {
    await updateDoc(doc(db, 'league_matches', matchId), {
      status: 'closed',
      winner,
      score,
      closedAt: serverTimestamp(),
      closedAtMs: Date.now(),
    });
    state.leagueView.resultOpen = null;
    render();
    showToast(`🏁 결과 확정! ${leagueTeamName(winner === 'a' ? match.teamA : match.teamB)} ${score} 승 — 자동 채점 완료`);
  } catch (e) {
    showToast('❌ 결과 저장 실패: ' + friendlyError(e));
  }
}

function askLeagueReopen(match) {
  const sc = leagueScoreLine(match);
  const winnerName = leagueTeamName(match.winner === 'a' ? match.teamA : match.teamB);
  openConfirm({
    title: '↩ 결과를 되돌릴까요?',
    bodyHtml: `<p><b>${escapeHtml(leagueTeamName(match.teamA))} vs ${escapeHtml(leagueTeamName(match.teamB))}</b> 경기를 다시 <b>진행중(예측중)</b>으로 재오픈합니다.</p>
      <p class="tiny">입력했던 결과${sc ? ` (${escapeHtml(winnerName)} ${escapeHtml(match.score)} 승)` : ''}와 채점·순위표 반영이 사라지고, 남아 있는 투표로 다시 예측을 바꿀 수 있어요.</p>`,
    confirmText: '재오픈',
    danger: true,
    onConfirm: () => reopenLeagueMatch(match.id),
  });
}

async function reopenLeagueMatch(matchId) {
  try {
    await updateDoc(doc(db, 'league_matches', matchId), {
      status: 'open',
      winner: '',
      score: '',
      closedAtMs: 0,
    });
    showToast('↩ 경기를 재오픈했어요. 다시 예측·결과 입력이 가능해요');
  } catch (e) {
    showToast('❌ 재오픈 실패: ' + friendlyError(e));
  }
}

async function saveLeagueMemo(matchId) {
  const memo = cleanLeagueMemo(state.leagueView.memoDraft);
  try {
    await updateDoc(doc(db, 'league_matches', matchId), { memo });
    state.leagueView.memoEdit = null;
    state.leagueView.memoDraft = '';
    render();
    showToast(memo ? '📝 메모를 저장했어요' : '📝 메모를 지웠어요');
  } catch (e) {
    showToast('❌ 메모 저장 실패: ' + friendlyError(e));
  }
}

function deleteMatch(matchId) {
  deleteDoc(doc(db, 'matches', matchId))
    .then(() => showToast('🗑️ 경기 기록을 삭제했어요'))
    .catch((e) => showToast('❌ 삭제 실패: ' + friendlyError(e)));
}

function askDeletePlayer(p) {
  const cnt = state.matches.filter((m) => (m.winners || []).indexOf(p.id) !== -1 || (m.losers || []).indexOf(p.id) !== -1).length;
  const h = p.hunter || { w: 0, l: 0 };
  const i = p.inf || { w: 0, l: 0 };
  openConfirm({
    title: `👤 ${p.name} 선수를 삭제할까요?`,
    bodyHtml: `<p><b>${escapeHtml(p.name)}</b> 선수의 기본 전적(헌터 ${h.w}-${h.l} · 무한 ${i.w}-${i.l})과 이후 기록·예측 투표가 랭킹에서 사라집니다.</p>
      <p class="tiny">이 선수가 포함된 기록된 경기 ${cnt}건은 남지만, 이 선수의 승패에는 더 이상 계산되지 않아요.${state.myId === p.id ? '<br><b>이 기기의 "내 이름"으로 설정된 선수예요. 삭제하면 내 이름 설정도 해제됩니다.</b>' : ''}</p>`,
    confirmText: '삭제',
    danger: true,
    onConfirm: () => deletePlayer(p.id),
  });
}

async function deletePlayer(id) {
  await deleteDoc(doc(db, 'players', id));
  if (state.myId === id) {
    state.myId = '';
    writeStored(LS_MY, '');
  }
  showToast('선수 삭제 완료');
}

async function addPlayer() {
  const name = cleanName(state.playerNewName);
  if (!name) {
    showToast('이름을 입력해 주세요');
    return;
  }
  if (state.players.some((p) => p.name === name)) {
    showToast('같은 이름의 선수가 이미 있어요');
    return;
  }
  const id = genId('u_');
  const maxOrder = state.players.reduce((m, p) => Math.max(m, Number(p.order) || 0), 0);
  state.playerNewName = '';
  render();
  try {
    await setDoc(doc(db, 'players', id), {
      name,
      code: id,
      order: maxOrder + 1,
      hunter: { w: 0, l: 0 },
      inf: { w: 0, l: 0 },
      createdAt: serverTimestamp(),
      createdAtMs: Date.now(),
    });
    showToast(`✅ ${name} 선수 추가 완료!`);
  } catch (e) {
    showToast('❌ 선수 추가 실패: ' + friendlyError(e));
  }
}

async function copyRules() {
  const text = RULES_TEXT;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.top = '-1000px';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand('copy');
      document.body.removeChild(ta);
      if (!ok) throw new Error('copy failed');
    }
    showToast('📋 규칙 복사 완료! 콘솔 규칙 탭에 붙여넣고 [게시]하세요');
  } catch (_) {
    showToast('복사 실패 — 규칙 박스를 길게 눌러 직접 복사해 주세요');
  }
}

async function promptInstall() {
  if (!deferredPrompt) return;
  try {
    deferredPrompt.prompt();
    await deferredPrompt.userChoice;
  } catch (_) {
    /* ignore */
  }
  deferredPrompt = null;
  renderInstallBanner();
}

/* ------------------------------------------------------------------ */
/* Event handlers                                                      */
/* ------------------------------------------------------------------ */

async function handleClick(e) {
  const el = e.target.closest ? e.target.closest('[data-action]') : null;
  if (!el) return;
  const action = el.dataset.action;

  switch (action) {
    case 'tab': {
      const tab = el.dataset.tab;
      if (!tab) break;
      state.tab = tab;
      state.pendingDelete = null;
      render();
      window.scrollTo(0, 0);
      break;
    }
    case 'filter': {
      const f = el.dataset.filter;
      if (f === 'all' || f === 'hunter' || f === 'inf') {
        state.filter = f;
        render();
      }
      break;
    }
    case 'toggle-player': {
      const id = el.dataset.id;
      if (!id) break;
      if (state.expanded.has(id)) state.expanded.delete(id);
      else state.expanded.add(id);
      render();
      break;
    }
    case 'set-record-map': {
      const m = safeMapKey(el.dataset.map);
      if (m) {
        state.record.map = m;
        render();
      }
      break;
    }
    case 'rematch-load': {
      const last = latestKnownMatch();
      if (!last) {
        showToast('불러올 최근 경기가 없어요');
        break;
      }
      const validIds = new Set(state.players.map((p) => p.id));
      const plan = rematchFrom(last, validIds, false);
      if (!plan) {
        showToast('최근 경기를 불러올 수 없어요');
        break;
      }
      state.record.map = plan.map;
      state.record.winners = plan.winners;
      state.record.losers = plan.losers;
      render();
      showToast('↩ 방금 멤버 그대로 불러왔어요!');
      break;
    }
    case 'rematch-swap': {
      if (state.record.winners.length > 0 || state.record.losers.length > 0) {
        const w = state.record.winners;
        state.record.winners = state.record.losers;
        state.record.losers = w;
        render();
        showToast('⇄ 승리팀 ↔ 패배팀을 뒤집었어요!');
        break;
      }
      const last = latestKnownMatch();
      if (!last) {
        showToast('뒤집을 선택이나 최근 경기가 없어요');
        break;
      }
      const validIds = new Set(state.players.map((p) => p.id));
      const plan = rematchFrom(last, validIds, true);
      if (!plan) {
        showToast('최근 경기를 불러올 수 없어요');
        break;
      }
      state.record.map = plan.map;
      state.record.winners = plan.winners;
      state.record.losers = plan.losers;
      render();
      showToast('⇄ 방금 경기를 승·패 뒤집어 불러왔어요!');
      break;
    }
    case 'memo-chip': {
      const chip = el.dataset.chip || '';
      state.record.memo = applyMemoChip(state.record.memo, chip);
      render();
      break;
    }
    case 'toggle-record-pick': {
      const id = el.dataset.id;
      const team = el.dataset.team;
      if (!id || (team !== 'winners' && team !== 'losers')) break;
      const mineKey = team;
      const otherKey = team === 'winners' ? 'losers' : 'winners';
      const mine = state.record[mineKey];
      const others = state.record[otherKey];
      const inMine = mine.indexOf(id);
      if (inMine !== -1) {
        mine.splice(inMine, 1);
      } else {
        const inOther = others.indexOf(id);
        if (inOther !== -1) others.splice(inOther, 1);
        mine.push(id);
      }
      render();
      break;
    }
    case 'save-record': {
      saveRecord();
      break;
    }
    case 'league-new-toggle': {
      state.leagueView.formOpen = !state.leagueView.formOpen;
      render();
      break;
    }
    case 'league-pick-team': {
      const side = el.dataset.side;
      const team = el.dataset.team;
      if (side !== 'a' && side !== 'b') break;
      if (!LEAGUE_TEAMS.some((t) => t.id === team)) break;
      const v = state.leagueView;
      if (side === 'b' && team === v.teamA) {
        showToast('같은 팀은 맞붙을 수 없어요');
        break;
      }
      if (side === 'a') {
        v.teamA = v.teamA === team ? '' : team;
        if (v.teamB === v.teamA) v.teamB = '';
      } else {
        v.teamB = v.teamB === team ? '' : team;
      }
      render();
      break;
    }
    case 'league-create': {
      createLeagueMatch();
      break;
    }
    case 'league-delete': {
      const mid = el.dataset.match;
      const match = state.league.find((m) => m.id === mid);
      if (!match) break;
      if (match.status === 'closed') {
        showToast('완료된 매치는 결과를 되돌린 뒤 삭제할 수 있어요');
        break;
      }
      if (isPending('league', mid)) {
        state.pendingDelete = null;
        render();
        deleteLeagueMatch(mid);
      } else {
        armDelete('league', mid);
      }
      break;
    }
    case 'league-closed-toggle': {
      state.leagueView.closedOpen = !state.leagueView.closedOpen;
      render();
      break;
    }
    case 'league-vote': {
      const mid = el.dataset.match;
      const pick = el.dataset.pick;
      if (mid && pick) leagueVote(mid, pick);
      break;
    }
    case 'league-result-toggle': {
      const mid = el.dataset.match;
      if (!mid) break;
      state.leagueView.resultOpen = state.leagueView.resultOpen === mid ? null : mid;
      render();
      break;
    }
    case 'league-result': {
      const mid = el.dataset.match;
      const pick = el.dataset.pick;
      const match = state.league.find((m) => m.id === mid);
      if (match && match.status !== 'closed') askLeagueResult(match, pick);
      break;
    }
    case 'league-reopen': {
      const mid = el.dataset.match;
      const match = state.league.find((m) => m.id === mid);
      if (match) askLeagueReopen(match);
      break;
    }
    case 'league-memo-edit': {
      const mid = el.dataset.match;
      const match = state.league.find((m) => m.id === mid);
      if (!match) break;
      state.leagueView.memoEdit = mid;
      state.leagueView.memoDraft = String(match.memo || '');
      render();
      break;
    }
    case 'league-memo-cancel': {
      state.leagueView.memoEdit = null;
      state.leagueView.memoDraft = '';
      render();
      break;
    }
    case 'league-memo-save': {
      const mid = el.dataset.match;
      if (mid) saveLeagueMemo(mid);
      break;
    }
    case 'delete-match': {
      const mid = el.dataset.id;
      if (!mid) break;
      if (isPending('match', mid)) {
        state.pendingDelete = null;
        render();
        deleteMatch(mid);
      } else {
        armDelete('match', mid);
      }
      break;
    }
    case 'delete-player': {
      const id = el.dataset.id;
      const p = state.players.find((x) => x.id === id);
      if (p) askDeletePlayer(p);
      break;
    }
    case 'copy-rules': {
      copyRules();
      break;
    }
    case 'install-app': {
      promptInstall();
      break;
    }
    case 'dismiss-install': {
      try {
        localStorage.setItem(LS_INSTALL, String(Date.now()));
      } catch (_) {
        /* ignore */
      }
      renderInstallBanner();
      break;
    }
    case 'modal-cancel': {
      closeModal();
      break;
    }
    case 'modal-ok': {
      const m = state.modal;
      if (!m) break;
      closeModal();
      if (typeof m.onConfirm === 'function') {
        Promise.resolve()
          .then(() => m.onConfirm())
          .catch((err) => showToast('❌ 실패: ' + friendlyError(err)));
      }
      break;
    }
    default:
      break;
  }
}

function handleInput(e) {
  const t = e.target;
  if (!t || !t.id) return;
  if (t.id === 'recordMemo') state.record.memo = t.value;
  else if (t.id === 'leagueMemoInput') state.leagueView.memoDraft = t.value;
  else if (t.id === 'leagueNewMemo') state.leagueView.memo = t.value;
  else if (t.id === 'newPlayerName') state.playerNewName = t.value;
}

function handleChange(e) {
  const t = e.target;
  if (t && t.dataset && t.dataset.change === 'set-my-player') {
    setMyPlayer(t.value);
  }
}

function handleSubmit(e) {
  const form = e.target;
  if (form && form.dataset && form.dataset.form === 'add-player') {
    e.preventDefault();
    addPlayer();
  }
}

/* ------------------------------------------------------------------ */
/* Firestore sync + seeding                                            */
/* ------------------------------------------------------------------ */

function onSnap(name, snap) {
  cacheFlag[name] = snap.metadata.fromCache;
  if (state.conn === 'error') state.conn = 'connecting';
  state.connError = '';
  state.loaded[name] = true;
  recomputeConn();
  render();
}

function onSnapError(name, err) {
  console.error('[Firestore:' + name + ']', err);
  state.loaded[name] = true;
  if (err && err.code === 'unavailable') {
    cacheFlag[name] = true;
    state.conn = 'offline';
  } else {
    state.conn = 'error';
    state.connError =
      err && err.code === 'permission-denied'
        ? 'Firestore 규칙이 읽기를 거부했어요. 선수 관리 탭에서 규칙을 복사해 콘솔에 게시해 주세요.'
        : (err && err.message) || 'Firestore 연결에 실패했어요.';
  }
  render();
}

function subscribeAll() {
  onSnapshot(
    collection(db, 'players'),
    { includeMetadataChanges: true },
    (snap) => {
      state.players = sortPlayers(snap.docs.map((d) => Object.assign({ id: d.id }, d.data())));
      onSnap('players', snap);
    },
    (err) => onSnapError('players', err)
  );
  onSnapshot(
    collection(db, 'matches'),
    { includeMetadataChanges: true },
    (snap) => {
      state.matches = snap.docs.map((d) => Object.assign({ id: d.id }, d.data()));
      onSnap('matches', snap);
    },
    (err) => onSnapError('matches', err)
  );
  onSnapshot(
    collection(db, 'league_matches'),
    { includeMetadataChanges: true },
    (snap) => {
      state.league = sortLeagueMatches(snap.docs.map((d) => Object.assign({ id: d.id }, d.data())));
      onSnap('league', snap);
    },
    (err) => onSnapError('league', err)
  );
}

async function ensureSeed() {
  if (seedAttempted) return;
  if (typeof navigator !== 'undefined' && navigator.onLine === false) return;
  seedAttempted = true;
  try {
    const metaRef = doc(db, 'meta', 'seed');
    const metaSnap = await getDoc(metaRef);
    if (metaSnap.exists()) return;

    const playersSnap = await getDocs(collection(db, 'players'));
    const batch = writeBatch(db);
    const now = Date.now();
    if (playersSnap.empty) {
      SEED_PLAYERS.forEach((p) => {
        batch.set(
          doc(db, 'players', p.code),
          {
            name: p.name,
            code: p.code,
            order: p.order,
            hunter: { w: p.hunter.w, l: p.hunter.l },
            inf: { w: p.inf.w, l: p.inf.l },
            createdAt: serverTimestamp(),
            createdAtMs: now,
          },
          { merge: true }
        );
      });
      batch.set(metaRef, { count: SEED_PLAYERS.length, version: 1, seededAt: serverTimestamp(), seededAtMs: now });
    } else {
      batch.set(metaRef, { count: playersSnap.size, version: 1, adoptedExisting: true, seededAt: serverTimestamp(), seededAtMs: now });
    }
    await batch.commit();
  } catch (e) {
    seedAttempted = false;
    console.warn('[seed]', e);
    if (e && e.code === 'permission-denied' && !state.players.length) {
      state.conn = 'error';
      state.connError = 'Firestore 규칙이 시드 작성을 거부했어요. 선수 관리 탭에서 규칙을 복사해 콘솔에 게시해 주세요.';
      render();
    }
  }
}

/* ------------------------------------------------------------------ */
/* Boot                                                                */
/* ------------------------------------------------------------------ */

function bindGlobalEvents() {
  document.addEventListener('click', handleClick);
  document.addEventListener('input', handleInput);
  document.addEventListener('change', handleChange);
  document.addEventListener('submit', handleSubmit);

  window.addEventListener('online', () => {
    seedAttempted = false;
    ensureSeed().finally(() => {
      state.seeding = false;
      render();
    });
    recomputeConn();
    render();
  });
  window.addEventListener('offline', () => {
    state.conn = 'offline';
    render();
  });

  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    renderInstallBanner();
  });
  window.addEventListener('appinstalled', () => {
    deferredPrompt = null;
    showToast('📲 홈 화면에 추가 완료! 이제 앱처럼 열 수 있어요');
    renderInstallBanner();
  });
}

function registerSW() {
  if (!('serviceWorker' in navigator)) return;
  if (location.protocol !== 'https:' && location.protocol !== 'http:') return;
  navigator.serviceWorker.register('./sw.js').catch((err) => {
    console.warn('[SW] 등록 실패', err);
  });
}

function boot() {
  bindGlobalEvents();
  render();
  registerSW();
  subscribeAll();
  ensureSeed().finally(() => {
    state.seeding = false;
    render();
  });
}

boot();
