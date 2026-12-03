/* 看板「问 dsh」内联对话条 —— 由 nav_common.js 自动加载，所有页面共享。
 *
 * 2026-11-19 第一次改版：右下角浮层 → 按页内联（页面的一部分，不用先意识到它的存在）。
 * 2026-11-19 第二次改版（本文件）：单次问答 → 多轮会话工作台。
 *   用户要的不是「问一句答一句」，而是「围着一个话题连续追问」：
 *   会话列表、切换后历史归位、最近 6 轮自动带入、dsh 离线排队、导出成 md。
 *
 * 三条不能破的底线：
 *   ① 工单通道仍是 state/ask/*.json（dsh 侧 fs.watch 消费），不改成 SSE/长连接；
 *   ② 对话只存 localStorage（键 njquant.ask.sessions.v1），不写 state/ 污染测试集；
 *   ③ dsh 离线时绝不丢消息：进本地排队区、明示条数，检测到在线后自动投递。
 *
 * 挂载方式：每页留 <div data-ask-slot="d"></div>，nav_common 的 PAGE_ASK_SLOT 决定用哪个；
 * 没有槽位的页面回退到 <main> 末尾，保证不会整块消失。
 */
(function () {
  'use strict';
  if (window.__njAskLoaded) return;
  window.__njAskLoaded = true;

  var STORE_KEY = 'njquant.ask.sessions.v1';
  var POLL_FAST_MS = 1500;      // 前 20 次：答得快就少等
  var POLL_SLOW_MS = 4000;      // 之后退到 4s，不刷屏
  var POLL_FAST_N = 20;
  var MAX_POLL = 75;            // 约 4~5 分钟还没有回音就停，别无限转圈
  var MAX_TURNS_KEEP = 200;     // 单会话上限，防止 localStorage 无限膨胀
  var HISTORY_FULL = 6;         // 完整带入的最近轮数
  var SUMMARY_CHARS = 60;       // 更早轮次摘要：每条截前 60 字
  var ANSWER_CLIP = 600;        // 带入 context 的单条回答上限（后端还有一道）
  var QUESTION_CLIP = 200;      // 带入 context 的单条问题上限

  var els = {};
  var mounted = false;
  var store = null;
  var state = {
    consumer: null,        // null=未知；{alive:bool,...}=已知
    statusErr: '',
    lastDeleted: null,     // {kind:'one'|'all', ...}
    flushing: false,
    pollTimer: null,
    tickTimer: null,
    statusTimer: null,
    intentDone: false,
    storageWarn: '',
    noteTimer: null
  };

  /* ── 基础设施 ────────────────────────────────────────────────────────── */

  function el(tag, cls, html) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    return e;
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function nowMs() { return Date.now(); }
  function uid(p) { return p + nowMs().toString(36) + Math.random().toString(36).slice(2, 6); }
  function clip(s, n) {
    var t = String(s == null ? '' : s).replace(/\s+/g, ' ').trim();
    return t.length <= n ? t : t.slice(0, Math.max(0, n - 1)) + '…';
  }
  function clone(o) { try { return JSON.parse(JSON.stringify(o)); } catch (e) { return null; } }
  function storage() {
    try {
      if (window.localStorage) return window.localStorage;
      if (typeof localStorage !== 'undefined') return localStorage;
    } catch (e) { /* 隐私模式 / file:// 下会抛，静默降级为不持久化 */ }
    return null;
  }
  function setTimer(fn, ms) {
    if (typeof setTimeout !== 'function') return 0;
    return setTimeout(fn, Math.max(0, ms));
  }

  var MODE_LABEL = { fast: '快判', standard: '标准', deep: '深推' };

  function fmtDur(sec) {
    var s = Math.max(0, Math.round(sec || 0));
    if (s < 60) return s + 's';
    return Math.floor(s / 60) + 'm' + (s % 60 ? (s % 60) + 's' : '');
  }

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function fmtStamp(ms) {
    var d = new Date(ms);
    return d.getFullYear() + pad(d.getMonth() + 1) + pad(d.getDate()) + '-' +
      pad(d.getHours()) + pad(d.getMinutes());
  }
  function fmtTime(ms) {
    var d = new Date(ms);
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) +
      ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
  }
  function safeName(s) {
    return String(s || '会话').replace(/[\\/:*?"<>|\s]+/g, '-').slice(0, 40) || '会话';
  }

  /* ── 会话持久化（坏数据必须能容错，坏一条不能把整块控件带崩） ──────────── */

  function newSession(title) {
    var t = nowMs();
    return {
      id: uid('s-'), title: title || '', autoTitle: true,
      createdAt: t, updatedAt: t, draft: '', skill: '', mode: '', turns: []
    };
  }

  function blankStore() {
    var s = newSession('新会话 1');
    return { v: 1, activeId: s.id, sessions: [s], queue: [] };
  }

  function normTurn(t, i) {
    if (!t || typeof t !== 'object') return null;
    var q = String(t.q == null ? '' : t.q);
    if (!q) return null;
    return {
      tid: String(t.tid || ('t-legacy-' + i)),
      q: q,
      a: String(t.a == null ? '' : t.a),
      mode: String(t.mode || ''),
      skill: String(t.skill || ''),
      askId: String(t.askId || ''),
      ts: Number(t.ts) || nowMs(),
      startedAt: Number(t.startedAt) || Number(t.ts) || nowMs(),
      doneAt: Number(t.doneAt) || 0,
      waitS: t.waitS == null ? null : Number(t.waitS),
      status: String(t.status || (t.a ? 'done' : 'pending')),
      pollN: Number(t.pollN) || 0,
      misses: 0
    };
  }

  function normalize(obj) {
    if (!obj || typeof obj !== 'object') return blankStore();
    var sessions = [];
    var raw = Array.isArray(obj.sessions) ? obj.sessions : [];
    for (var i = 0; i < raw.length; i++) {
      var s = raw[i];
      if (!s || typeof s !== 'object') continue;
      var turns = [];
      var rt = Array.isArray(s.turns) ? s.turns : [];
      for (var j = 0; j < rt.length; j++) {
        var nt = normTurn(rt[j], j);
        if (nt) turns.push(nt);
      }
      if (turns.length > MAX_TURNS_KEEP) turns = turns.slice(-MAX_TURNS_KEEP);
      var id = String(s.id || uid('s-'));
      sessions.push({
        id: id,
        title: String(s.title || '未命名会话'),
        autoTitle: s.autoTitle !== false,
        createdAt: Number(s.createdAt) || nowMs(),
        updatedAt: Number(s.updatedAt) || nowMs(),
        draft: String(s.draft || ''),
        skill: String(s.skill || ''),
        mode: String(s.mode || ''),
        turns: turns
      });
    }
    if (!sessions.length) return blankStore();

    var ids = {};
    sessions.forEach(function (s) { ids[s.id] = 1; });
    var active = String(obj.activeId || '');
    if (!ids[active]) active = sessions[0].id;

    var queue = [];
    var rq = Array.isArray(obj.queue) ? obj.queue : [];
    for (var k = 0; k < rq.length; k++) {
      var it = rq[k];
      if (!it || typeof it !== 'object' || !it.payload || !it.sid || !it.tid) continue;
      queue.push({
        tid: String(it.tid), sid: String(it.sid),
        payload: it.payload, queuedAt: Number(it.queuedAt) || nowMs()
      });
    }
    return { v: 1, activeId: active, sessions: sessions, queue: queue };
  }

  function loadStore() {
    var raw = '';
    try {
      var ls = storage();
      raw = ls ? String(ls.getItem(STORE_KEY) || '') : '';
    } catch (e) { raw = ''; }
    if (!raw) return blankStore();
    var obj;
    try {
      obj = JSON.parse(raw);
    } catch (e) {
      // 坏数据不能白屏：回退空会话，并在界面上说清楚，不删用户原值
      state.storageWarn = '本地会话数据损坏（无法解析），已按空会话启动；原数据仍留在浏览器里。';
      return blankStore();
    }
    try {
      return normalize(obj);
    } catch (e) {
      state.storageWarn = '本地会话数据格式异常，已按空会话启动。';
      return blankStore();
    }
  }

  function saveStore() {
    var ls = storage();
    if (!ls) return;
    try {
      ls.setItem(STORE_KEY, JSON.stringify(store));
    } catch (e) {
      note('本地存储写入失败（空间不足或隐私模式）：本次修改只在当前页面有效。', true);
    }
  }

  /* ── 会话操作 ────────────────────────────────────────────────────────── */

  function findSession(id) {
    for (var i = 0; i < store.sessions.length; i++) if (store.sessions[i].id === id) return store.sessions[i];
    return null;
  }
  function findTurn(s, tid) {
    if (!s) return null;
    for (var i = 0; i < s.turns.length; i++) if (s.turns[i].tid === tid) return s.turns[i];
    return null;
  }
  // 「有答案」= 真的答过。排队被清空的 turn 也带 a（那是提示文案），不能算进上下文
  function isAnswered(t) { return !!(t && t.a && t.status !== 'canceled'); }
  function activeSession() {
    var s = findSession(store.activeId);
    if (s) return s;
    if (!store.sessions.length) store.sessions.push(newSession('新会话 1'));
    store.activeId = store.sessions[0].id;
    return store.sessions[0];
  }
  function nextDefaultTitle() {
    var n = store.sessions.length + 1;
    return '新会话 ' + n;
  }

  function newSessionAction() {
    var cur = activeSession();
    cur.draft = els.q ? String(els.q.value || '') : cur.draft;
    var s = newSession(nextDefaultTitle());
    s.skill = cur.skill || '';
    s.mode = cur.mode || '';
    store.sessions.push(s);
    store.activeId = s.id;
    saveStore();
    if (els.q) els.q.value = '';
    paintAll();
    note('已新建「' + s.title + '」');
  }

  function switchSession(id) {
    if (id === store.activeId) return;
    var cur = activeSession();
    cur.draft = els.q ? String(els.q.value || '') : cur.draft;
    var s = findSession(id);
    if (!s) return;
    store.activeId = s.id;
    saveStore();
    restoreInputs(s);
    paintAll();
  }

  function restoreInputs(s) {
    if (!s) return;
    if (els.q) els.q.value = s.draft || '';
    if (els.skill && s.skill) els.skill.value = s.skill;
    if (els.mode && s.mode) els.mode.value = s.mode;
    paintModeTip();
  }

  function renameActive(title) {
    var s = activeSession();
    var t = String(title == null ? '' : title).trim();
    if (!t) { note('会话名不能为空', true); return false; }
    s.title = t.slice(0, 40);
    s.autoTitle = false;
    s.updatedAt = nowMs();
    saveStore();
    paintAll();
    note('已重命名为「' + s.title + '」');
    return true;
  }

  function deleteActive() {
    var s = activeSession();
    var idx = store.sessions.indexOf(s);
    state.lastDeleted = { kind: 'one', session: clone(s), index: idx, activeId: store.activeId };
    store.sessions.splice(idx, 1);
    var auto = false;
    if (!store.sessions.length) {
      store.sessions.push(newSession('新会话 1'));
      auto = true;
    }
    state.lastDeleted.autoCreated = auto;
    store.activeId = store.sessions[Math.min(idx, store.sessions.length - 1)].id;
    saveStore();
    restoreInputs(activeSession());
    paintAll();
    note('已删除「' + s.title + '」，可撤销');
  }

  function clearAll() {
    state.lastDeleted = {
      kind: 'all', sessions: clone(store.sessions), activeId: store.activeId, autoCreated: true
    };
    store.sessions = [newSession('新会话 1')];
    store.activeId = store.sessions[0].id;
    saveStore();
    restoreInputs(store.sessions[0]);
    paintAll();
    note('已清空全部会话，可撤销');
  }

  function undoDelete() {
    if (!state.lastDeleted) { note('没有可撤销的删除', true); return; }
    var d = clone(state.lastDeleted);
    if (!d) { state.lastDeleted = null; paintAll(); return; }
    // 删除/清空后若自动补了一个空壳会话，撤销时先把它撤掉，否则会凭空多一个
    if (d.autoCreated && store.sessions.length === 1 &&
        !store.sessions[0].turns.length && store.sessions[0].autoTitle) {
      store.sessions = [];
    }
    if (d.kind === 'one' && d.session) {
      var idx = Math.max(0, Math.min(d.index == null ? store.sessions.length : d.index, store.sessions.length));
      store.sessions.splice(idx, 0, d.session);
      store.activeId = d.session.id;
      note('已恢复「' + d.session.title + '」');
    } else if (d.kind === 'all' && d.sessions && d.sessions.length) {
      store.sessions = d.sessions;
      store.activeId = d.activeId || d.sessions[0].id;
      note('已恢复 ' + d.sessions.length + ' 个会话');
    }
    state.lastDeleted = null;
    saveStore();
    restoreInputs(activeSession());
    paintAll();
    schedulePoll();   // 恢复的会话里若还有在途工单，轮询也要一起接回来
  }

  /* ── 通道状态与离线排队 ──────────────────────────────────────────────── */

  function httpReason(status) {
    if (status === 404) return '接口不存在（HTTP 404）—— 看板服务没有提供 /api/ask，可能是旧版本，重启服务后再试';
    if (status === 500) return '服务内部错误（HTTP 500）—— 看板服务异常，查一下 logs/ 里的服务日志';
    if (status === 0) return '看板服务无响应 —— 8877 端口可能没起来，或服务刚重启';
    return '看板接口返回异常（HTTP ' + status + '）';
  }

  function readable(err) {
    var m = String((err && err.message) || err || '未知错误');
    if (/Failed to fetch|NetworkError|Load failed/i.test(m)) {
      return '看板服务无响应 —— 8877 端口可能没起来，或服务刚重启';
    }
    if (/HTTP \d{3}/.test(m)) return m;
    return m;
  }

  function isOffline() { return !!(state.consumer && state.consumer.alive === false); }
  function isOnline() { return !!(state.consumer && state.consumer.alive === true); }

  function paintConsumer(c, errMsg) {
    if (!els.ctx) return;
    var base = (location.pathname || '/') + ' · ';
    if (errMsg) {
      els.ctx.textContent = base + '通道状态读取失败：' + errMsg;
      els.ctx.style.color = 'var(--sem-warn)';
      return;
    }
    if (!c) {
      els.ctx.textContent = base + '通道状态未知（点「刷新通道状态」）';
      els.ctx.style.color = 'var(--t3)';
      return;
    }
    if (c.alive) {
      els.ctx.textContent = base + 'dsh 在线 · ' + (c.mode === 'poll' ? '轮巡兜底' : '事件驱动') +
        (c.handled == null ? '' : ' · 已处理 ' + c.handled);
      els.ctx.style.color = '';
    } else {
      els.ctx.textContent = base + 'dsh 离线 · 工单会排队，不会丢';
      els.ctx.style.color = 'var(--sem-warn)';
    }
  }

  function refreshStatus(manual) {
    return fetch('/api/ask?limit=1').then(function (r) {
      if (!r.ok) throw new Error(httpReason(r.status));
      return r.json();
    }).then(function (d) {
      var doc = d.data || d;
      state.statusErr = '';
      if (!state.intentDone) {
        applyIntent(doc);
        state.intentDone = true;
      }
      state.consumer = (doc && doc.summary && doc.summary.consumer) || null;
      paintConsumer(state.consumer);
      paintQueue();
      if (isOnline()) flushQueue();
      if (manual) note('通道状态已刷新：' + (isOnline() ? 'dsh 在线' : 'dsh 离线，提问会排队'));
    }).catch(function (err) {
      state.consumer = null;
      state.statusErr = readable(err);
      paintConsumer(null, state.statusErr);
      paintQueue();
      if (manual) note('刷新失败：' + state.statusErr, true);
    });
  }

  function applyIntent(doc) {
    var rows = (doc && doc.intents) || [];
    var key = window.__njAskSlot || '';
    var hit = null;
    for (var i = 0; i < rows.length; i++) if (rows[i].intent === key) { hit = rows[i]; break; }
    if (!hit) return;
    var s = activeSession();
    if (!s.skill) s.skill = hit.skill;
    if (!s.mode) s.mode = hit.mode;
    if (els.skill) els.skill.value = s.skill;
    if (els.mode) els.mode.value = s.mode;
    if (els.modeTip) els.modeTip.setAttribute('data-why', hit.why || '');
    paintModeTip();
    saveStore();
  }

  function enqueue(s, turn, payload) {
    for (var i = 0; i < store.queue.length; i++) {
      if (store.queue[i].tid === turn.tid) return;   // 同一条只排一次，绝不重复投递
    }
    store.queue.push({
      tid: turn.tid, sid: s.id,
      payload: payload, queuedAt: nowMs()
    });
    saveStore();
  }

  function deliver(s, turn, payload) {
    turn.status = 'sending';
    paintAll();
    return fetch('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }).then(function (r) {
      if (!r.ok) throw new Error(httpReason(r.status));
      return r.json();
    }).then(function (d) {
      var t = d.data || d;
      turn.askId = String((t && t.id) || '');
      turn.status = 'pending';
      turn.startedAt = nowMs();
      turn.pollN = 0;
      turn.misses = 0;
      s.updatedAt = nowMs();
      saveStore();
      paintAll();
      schedulePoll();
    }).catch(function (err) {
      var msg = readable(err);
      turn.status = 'queued';
      enqueue(s, turn, payload);
      paintAll();
      note('提交未送达：' + msg + '。已加入排队（' + store.queue.length + ' 条），恢复后自动投递', true);
    });
  }

  function flushQueue() {
    if (state.flushing) return;
    if (!isOnline()) return;
    if (!store.queue.length) { paintQueue(); return; }
    state.flushing = true;

    (function step() {
      if (!store.queue.length) {
        state.flushing = false;
        saveStore();
        paintAll();
        return;
      }
      var item = store.queue[0];
      var s = findSession(item.sid);
      var turn = findTurn(s, item.tid);
      if (!turn) {
        // 会话被用户删了，排队项没有落点：丢弃并明示，不静默积压
        store.queue.shift();
        saveStore();
        paintQueue();
        note('一条排队提问所属的会话已被删除，已跳过。', true);
        return step();
      }
      turn.status = 'sending';
      paintAll();
      fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(item.payload)
      }).then(function (r) {
        if (!r.ok) throw new Error(httpReason(r.status));
        return r.json();
      }).then(function (d) {
        var t = d.data || d;
        turn.askId = String((t && t.id) || '');
        turn.status = 'pending';
        turn.startedAt = nowMs();
        turn.pollN = 0;
        store.queue.shift();
        saveStore();
        paintAll();
        schedulePoll();
        step();   // 严格按 FIFO 一条条投，不并发，避免"不重"变成"多投"
      }).catch(function (err) {
        turn.status = 'queued';
        state.flushing = false;
        saveStore();
        paintAll();
        note('排队投递失败：' + readable(err) + '（仍保留 ' + store.queue.length + ' 条，稍后重试）', true);
      });
    })();
  }

  /* ── 提交与轮询 ──────────────────────────────────────────────────────── */

  function buildPayload(s, question, mode, skill, prevDone, ordinal) {
    var done = prevDone || [];
    var recent = done.slice(-HISTORY_FULL);
    var older = [];
    done.slice(0, Math.max(0, done.length - HISTORY_FULL)).forEach(function (t, i) {
      older.push('[第' + (i + 1) + '轮] 问：' + clip(t.q, SUMMARY_CHARS) +
        ' → 答：' + clip(t.a, SUMMARY_CHARS));
    });
    var history = recent.map(function (t, i) {
      return {
        n: done.length - recent.length + i + 1,
        q: clip(t.q, QUESTION_CLIP),
        a: clip(t.a, ANSWER_CLIP)
      };
    });
    var turnNo = ordinal || (done.length + 1);

    var filters = {};
    try {
      var p = new URLSearchParams(location.search);
      p.forEach(function (v, k) { filters[k] = v; });
    } catch (e) { /* 老浏览器没有 URLSearchParams，不带筛选条件即可 */ }

    return {
      question: question,
      skill: skill,
      // 意图决定默认技能/档位，档位是本次显式选择——两者都不能在最后一公里丢
      intent: window.__njAskSlot || '',
      mode: mode,
      session_id: s.id,
      turn: turnNo,
      history: history,
      older: older,
      context: {
        page: location.pathname,
        title: document.title,
        mode: mode,
        session_id: s.id,
        turn: turnNo,
        history_total: done.length,
        history: history,
        older: older,
        filters: filters
      }
    };
  }

  function submit() {
    var s = activeSession();
    var q = String(els.q ? els.q.value : '').trim();
    if (!q) { if (els.q) els.q.focus(); return; }

    var mode = els.mode ? (els.mode.value || 'standard') : 'standard';
    var skill = els.skill ? (els.skill.value || 'ask') : 'ask';
    var prevDone = s.turns.filter(isAnswered);

    var turn = {
      tid: uid('t-'), q: q, a: '', mode: mode, skill: skill, askId: '',
      ts: nowMs(), startedAt: nowMs(), doneAt: 0, waitS: null,
      status: 'sending', pollN: 0, misses: 0
    };
    s.turns.push(turn);
    if (s.turns.length > MAX_TURNS_KEEP) s.turns = s.turns.slice(-MAX_TURNS_KEEP);
    if (s.autoTitle) {
      s.title = clip(q, 20) || s.title || '新会话';
      s.autoTitle = false;
    }
    s.updatedAt = nowMs();
    s.draft = '';
    s.skill = skill;
    s.mode = mode;
    if (els.q) els.q.value = '';

    var payload = buildPayload(s, q, mode, skill, prevDone, s.turns.length);
    // 稳定 id：排队重投时后端据此幂等，响应丢了也不会变成两张工单
    payload.client_id = turn.tid;
    saveStore();
    paintAll();

    if (isOffline()) {
      turn.status = 'queued';
      enqueue(s, turn, payload);
      paintAll();
      note('dsh 离线，已加入排队（' + store.queue.length + ' 条），上线后自动投递');
      return;
    }
    deliver(s, turn, payload);
  }

  function pendingTurns() {
    var out = [];
    store.sessions.forEach(function (s) {
      s.turns.forEach(function (t) {
        if (!t.a && t.askId && (t.status === 'pending' || t.status === 'sending')) {
          out.push({ s: s, t: t });
        }
      });
    });
    return out;
  }

  function schedulePoll() {
    if (state.pollTimer) return;
    var list = pendingTurns();
    if (!list.length) return;
    var fast = false;
    for (var i = 0; i < list.length; i++) if ((list[i].t.pollN || 0) < POLL_FAST_N) { fast = true; break; }
    state.pollTimer = setTimer(function () {
      state.pollTimer = null;
      pollOnce();
    }, fast ? POLL_FAST_MS : POLL_SLOW_MS);
  }

  function pollOnce() {
    var list = pendingTurns();
    if (!list.length) { paintAll(); return; }

    var jobs = [];
    list.forEach(function (it) {
      var t = it.t;
      t.pollN = (t.pollN || 0) + 1;
      if (t.pollN > MAX_POLL) {
        t.status = 'timeout';
        t.a = '等了 5 分钟没有回音：dsh 侧可能没开着，或插件里的工单消费者没起来。\n' +
          '工单已落盘，dsh 一上线会立刻排空——不会丢，只是慢。';
        t.doneAt = nowMs();
        return;
      }
      jobs.push(fetch('/api/ask?id=' + encodeURIComponent(t.askId)).then(function (r) {
        if (!r.ok) throw new Error(httpReason(r.status));
        return r.json();
      }).then(function (d) {
        var tk = d.data || d;
        if (tk && tk.answer) {
          t.a = String(tk.answer);
          t.status = tk.status === 'failed' ? 'failed' : 'done';
          t.waitS = tk.waiting_seconds == null
            ? Math.round((nowMs() - t.startedAt) / 1000)
            : Number(tk.waiting_seconds);
          t.doneAt = nowMs();
        } else {
          t.misses = 0;
        }
      }).catch(function (err) {
        t.misses = (t.misses || 0) + 1;
        if (t.misses >= 5) {
          t.status = 'failed';
          t.a = '查询工单失败：' + readable(err) + '。工单可能已被清理，或看板服务重启过，可重新提问。';
          t.doneAt = nowMs();
        }
      }));
    });

    Promise.all(jobs).then(function () {
      saveStore();
      paintAll();
      schedulePoll();
    });
  }

  /* ── 视图 ────────────────────────────────────────────────────────────── */

  function paintTitle() {
    var s = activeSession();
    if (els.title) els.title.textContent = s.title || '未命名会话';
  }

  function paintSessions() {
    if (!els.sessions) return;
    var box = els.sessions;
    box.innerHTML = '';
    store.sessions.forEach(function (s) {
      var b = el('button', 'nj-sess' + (s.id === store.activeId ? ' nj-sess--on' : ''));
      b.type = 'button';
      var name = el('span', 'nj-sess-name');
      name.textContent = s.title || '未命名会话';
      var meta = el('span', 'nj-sess-meta');
      var done = s.turns.filter(isAnswered).length;
      meta.textContent = done ? done + ' 轮' : '空';
      b.appendChild(name);
      b.appendChild(meta);
      b.addEventListener('click', function () { switchSession(s.id); });
      box.appendChild(b);
    });
  }

  function paintQueue() {
    if (!els.queue) return;
    var n = store.queue.length;
    if (!n) { els.queue.hidden = true; els.queue.textContent = ''; return; }
    els.queue.hidden = false;
    if (isOnline()) {
      els.queue.textContent = '正在投递排队中的 ' + n + ' 条…';
    } else if (isOffline()) {
      els.queue.textContent = 'dsh 离线，' + n + ' 条排队中，上线后自动投递';
    } else {
      els.queue.textContent = n + ' 条待投递（通道状态未知，恢复后自动投递）';
    }
  }

  function paintCurrent() {
    if (!els.current) return;
    var s = activeSession();
    var t = null;
    for (var i = s.turns.length - 1; i >= 0; i--) {
      var x = s.turns[i];
      if (!x.a && (x.status === 'pending' || x.status === 'sending' || x.status === 'queued')) { t = x; break; }
    }
    if (!t) { els.current.textContent = '当前任务 · 空闲'; return; }
    var sec = Math.round((nowMs() - (t.startedAt || t.ts)) / 1000);
    if (t.askId) {
      els.current.textContent = '当前任务 · 工单 ' + t.askId + ' · 已等待 ' + fmtDur(sec);
    } else if (t.status === 'queued') {
      els.current.textContent = '当前任务 · 排队中（未投递）· 已等待 ' + fmtDur(sec);
    } else {
      els.current.textContent = '当前任务 · 提交中 · 已等待 ' + fmtDur(sec);
    }
  }

  function paintRecent() {
    if (!els.recent) return;
    var done = [];
    store.sessions.forEach(function (s) {
      s.turns.forEach(function (t) {
        if (isAnswered(t)) done.push({ t: t, s: s, at: t.doneAt || t.ts });
      });
    });
    done.sort(function (a, b) { return b.at - a.at; });
    els.recent.innerHTML = '';
    var head = el('div', 'nj-ask-sec-label');
    head.textContent = '最近完成';
    els.recent.appendChild(head);
    if (!done.length) {
      var none = el('div', 'nj-ask-mini');
      none.textContent = '还没有已完成的问答。';
      els.recent.appendChild(none);
      return;
    }
    done.slice(0, 3).forEach(function (r) {
      var row = el('div', 'nj-ask-mini');
      var dur = r.t.waitS == null ? '' : ' · ' + fmtDur(r.t.waitS);
      row.textContent = clip(r.t.q, 20) + dur;
      els.recent.appendChild(row);
    });
  }

  function paintLog() {
    if (!els.log) return;
    var s = activeSession();
    if (!s.turns.length) {
      els.log.hidden = true;
      els.log.innerHTML = '';
      if (els.empty) els.empty.hidden = false;
      return;
    }
    if (els.empty) els.empty.hidden = true;
    els.log.hidden = false;
    els.log.innerHTML = '';

    s.turns.forEach(function (t, i) {
      var wrap = el('div', 'nj-ask-turn');
      var qh = el('div', 'nj-ask-turn-qh');
      qh.textContent = '你 · 第 ' + (i + 1) + ' 轮';
      var qb = el('div', 'nj-ask-turn-q');
      qb.textContent = t.q;
      wrap.appendChild(qh);
      wrap.appendChild(qb);

      var ah = el('div', 'nj-ask-turn-ah');
      if (t.a) {
        var tag = MODE_LABEL[t.mode] || t.mode || '';
        var failed = t.status === 'failed' || t.status === 'timeout';
        ah.textContent = (t.status === 'canceled' ? '未投递' : 'dsh' + (tag ? ' · ' + tag : '')) +
          (t.waitS == null ? '' : ' · ' + fmtDur(t.waitS)) +
          (t.status === 'failed' ? ' · 失败' : t.status === 'timeout' ? ' · 超时' : '');
        var ab = el('div', 'nj-ask-turn-a' + (failed || t.status === 'canceled' ? ' nj-ask-warn' : ''));
        ab.textContent = t.a;
        wrap.appendChild(ah);
        wrap.appendChild(ab);
      } else if (t.status === 'queued') {
        ah.textContent = 'dsh · 已排队';
        var qa = el('div', 'nj-ask-mini');
        qa.textContent = 'dsh 离线，这条消息在排队区，上线后自动投递，不会丢。';
        wrap.appendChild(ah);
        wrap.appendChild(qa);
      } else {
        ah.textContent = 'dsh · 等待中';
        var wa = el('div', 'nj-ask-mini');
        wa.textContent = '工单已入队（' + (t.askId || '待分配 id') + '），事件驱动消费，通常几秒内开始处理。';
        wrap.appendChild(ah);
        wrap.appendChild(wa);
      }
      els.log.appendChild(wrap);
    });
    if (typeof els.log.scrollTop === 'number') {
      try { els.log.scrollTop = els.log.scrollHeight || 0; } catch (e) { /* 忽略 */ }
    }
  }

  function paintUndo() {
    if (els.undo) els.undo.disabled = !state.lastDeleted;
  }

  function paintModeTip() {
    if (!els.modeTip || !els.mode) return;
    var m = els.mode.value || 'standard';
    var why = els.modeTip.getAttribute('data-why') || '';
    els.modeTip.innerHTML = '档位：<b>' + esc(MODE_LABEL[m] || m) + '</b>' + (why ? ' · ' + esc(why) : '');
  }

  function paintAll() {
    paintTitle();
    paintSessions();
    paintQueue();
    paintCurrent();
    paintRecent();
    paintLog();
    paintUndo();
  }

  function note(msg, isWarn) {
    if (!els.note) return;
    els.note.textContent = msg || '';
    els.note.className = 'nj-ask-note' + (isWarn ? ' nj-ask-warn' : '');
    if (state.noteTimer && typeof clearTimeout === 'function') clearTimeout(state.noteTimer);
    state.noteTimer = setTimer(function () {
      if (els.note) els.note.textContent = state.storageWarn || '';
    }, 6000);
  }

  /* ── 导出 ────────────────────────────────────────────────────────────── */

  function buildMarkdown(s) {
    s = s || activeSession();
    var lines = [];
    lines.push('# ' + (s.title || '未命名会话'));
    lines.push('');
    lines.push('- 会话 ID：' + s.id);
    lines.push('- 导出时间：' + fmtTime(nowMs()));
    lines.push('- 轮数：' + s.turns.length);
    lines.push('');
    s.turns.forEach(function (t, i) {
      lines.push('## 第 ' + (i + 1) + ' 轮');
      lines.push('');
      lines.push('**问**：' + t.q);
      lines.push('');
      if (t.a && t.status !== 'canceled') {
        var tag = MODE_LABEL[t.mode] || t.mode || '';
        lines.push('**答**' + (tag ? '（' + tag + (t.waitS == null ? '' : ' · ' + fmtDur(t.waitS)) + '）' : '') + '：');
        lines.push('');
        lines.push(t.a);
      } else {
        lines.push('**答**：（' + (t.status === 'queued' ? '排队中，尚未投递'
          : t.status === 'canceled' ? '排队已清空，未提交' : '尚未回复') + '）');
      }
      lines.push('');
    });
    if (store.queue.length) {
      lines.push('> 另有 ' + store.queue.length + ' 条排队中的提问未包含在本文件。');
    }
    return lines.join('\n');
  }

  function exportMd() {
    var s = activeSession();
    var md = buildMarkdown(s);
    var name = '纳佳-dsh-' + safeName(s.title) + '-' + fmtStamp(nowMs()) + '.md';
    try {
      if (typeof Blob === 'undefined' || typeof URL === 'undefined' || !URL.createObjectURL) {
        throw new Error('当前浏览器不支持文件下载（可用「复制」手工保存）');
      }
      var blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = name;
      if (document.body && document.body.appendChild) document.body.appendChild(a);
      a.click();
      setTimer(function () {
        try { URL.revokeObjectURL(url); } catch (e) { /* 忽略 */ }
        if (a.parentNode && a.parentNode.removeChild) a.parentNode.removeChild(a);
      }, 1000);
      note('已导出：' + name);
    } catch (e) {
      note('导出失败：' + ((e && e.message) || e), true);
    }
  }

  /* ── 样式与挂载 ──────────────────────────────────────────────────────── */

  function css() {
    if (document.getElementById('nj-ask-css')) return;
    var s = el('style');
    s.id = 'nj-ask-css';
    s.textContent = [
      '.nj-ask{display:block;margin:14px 0 6px;border:1px solid var(--line2);',
      'border-radius:12px;background:var(--card2);overflow:hidden}',
      '.nj-ask-h{display:flex;align-items:center;gap:8px;padding:9px 13px;',
      'border-bottom:1px solid var(--line);font-size:12px;color:var(--t2)}',
      '.nj-ask-h b{color:var(--t1);font-weight:500}',
      '.nj-ask-dot{width:7px;height:7px;border-radius:50%;background:var(--acc);flex:0 0 auto}',
      '.nj-ask-title{color:var(--t1);font-size:12px;padding:1px 7px;border-radius:999px;',
      'border:1px solid var(--line2);max-width:220px;overflow:hidden;',
      'text-overflow:ellipsis;white-space:nowrap}',
      '.nj-ask-ctx{margin-left:auto;font-size:11px;color:var(--t3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
      '.nj-ask-tools{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:7px 13px;',
      'border-bottom:1px solid var(--line)}',
      '.nj-ask-tools button{font-size:11px;padding:3px 9px;border-radius:5px;cursor:pointer;',
      'border:1px solid var(--line2);background:transparent;color:var(--t2)}',
      '.nj-ask-tools button:hover{border-color:var(--acc);color:var(--acc)}',
      '.nj-ask-tools button[disabled]{opacity:.4;cursor:not-allowed}',
      '.nj-ask-note{font-size:11px;color:var(--t3);margin-left:auto;max-width:52%;',
      'overflow:hidden;text-overflow:ellipsis;white-space:nowrap}',
      '.nj-ask-queue{font-size:11px;padding:6px 13px;color:var(--sem-warn);',
      'background:var(--warn-a10);border-bottom:1px solid var(--line)}',
      '.nj-ask-main{display:grid;grid-template-columns:190px minmax(0,1fr) minmax(0,1.15fr)}',
      '@media (max-width:980px){.nj-ask-main{grid-template-columns:1fr}',
      '.nj-ask-sessions-wrap,.nj-ask-in{border-right:0;border-bottom:1px solid var(--line)}}',
      '.nj-ask-sessions-wrap{padding:10px 11px;border-right:1px solid var(--line);min-width:0}',
      '.nj-ask-sec{display:flex;align-items:center;justify-content:space-between;font-size:11px;',
      'color:var(--t3);margin-bottom:7px}',
      '.nj-ask-sec button{font-size:11px;padding:2px 7px;border-radius:5px;cursor:pointer;',
      'border:1px solid var(--line2);background:transparent;color:var(--t2)}',
      '.nj-ask-sessions{max-height:190px;overflow:auto;margin-bottom:8px}',
      '.nj-sess{display:flex;align-items:center;gap:6px;width:100%;box-sizing:border-box;',
      'padding:5px 7px;margin-bottom:3px;border-radius:6px;cursor:pointer;text-align:left;',
      'border:1px solid transparent;background:transparent;color:var(--t2);font-size:12px}',
      '.nj-sess:hover{background:var(--head,var(--card2))}',
      '.nj-sess--on{border-color:var(--acc-line);background:var(--acc-a08);',
      'color:var(--t1)}',
      '.nj-sess-name{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}',
      '.nj-sess-meta{font-size:10px;color:var(--t3);flex:0 0 auto}',
      '.nj-ask-sec-acts{display:flex;flex-wrap:wrap;gap:5px}',
      '.nj-ask-sec-acts button{font-size:10px;padding:2px 6px;border-radius:5px;cursor:pointer;',
      'border:1px solid var(--line2);background:transparent;color:var(--t2)}',
      '.nj-ask-sec-acts button[disabled]{opacity:.4;cursor:not-allowed}',
      '.nj-ask-rename{width:100%;box-sizing:border-box;margin-top:6px;padding:4px 6px;border-radius:5px;',
      'border:1px solid var(--acc);background:var(--head,var(--card2));',
      'color:var(--t1);font-size:12px}',
      '.nj-ask-in{padding:11px 13px;border-right:1px solid var(--line);min-width:0}',
      '.nj-ask-ans{padding:11px 13px;min-width:0}',
      '#nj-ask-skill,#nj-ask-mode{width:100%;box-sizing:border-box;margin-bottom:8px;padding:6px 8px;',
      'border-radius:6px;border:1px solid var(--line2);',
      'background:var(--head,var(--card2));color:var(--t1);font-size:12px}',
      '.nj-ask-row{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:8px;margin-bottom:8px}',
      '.nj-ask-row #nj-ask-skill,.nj-ask-row #nj-ask-mode{margin-bottom:0}',
      '.nj-ask-mode-tip{font-size:11px;color:var(--t3);margin:-2px 0 8px;line-height:1.5}',
      '.nj-ask-mode-tip b{color:var(--acc);font-weight:500}',
      '#nj-ask-q{width:100%;box-sizing:border-box;min-height:72px;resize:vertical;padding:9px 10px;',
      'border-radius:8px;border:1px solid var(--line2);background:var(--head,var(--card2));',
      'color:var(--t1);font-size:12px;line-height:1.6;font-family:inherit}',
      '#nj-ask-q:focus{outline:none;border-color:var(--acc)}',
      '.nj-ask-f{display:flex;align-items:center;gap:8px;margin-top:9px;flex-wrap:wrap}',
      '#nj-ask-go{padding:6px 14px;border-radius:6px;border:1px solid var(--acc);',
      'background:transparent;color:var(--acc);font-size:12px;cursor:pointer}',
      '#nj-ask-go[disabled]{opacity:.45;cursor:not-allowed}',
      '.nj-ask-hint{font-size:11px;color:var(--t3)}',
      '.nj-ask-task{font-size:11px;color:var(--t2);padding:5px 8px;border-radius:6px;',
      'background:var(--head,var(--card2));margin-bottom:8px}',
      '.nj-ask-recent{margin-bottom:8px}',
      '.nj-ask-sec-label{font-size:11px;color:var(--t3);margin-bottom:4px}',
      '.nj-ask-mini{font-size:11px;color:var(--t3);line-height:1.55}',
      '.nj-ask-log{font-size:12px;line-height:1.65;color:var(--t2);max-height:300px;overflow:auto}',
      '.nj-ask-turn{padding:8px 0;border-top:1px dashed var(--line)}',
      '.nj-ask-turn:first-child{border-top:0;padding-top:0}',
      '.nj-ask-turn-qh,.nj-ask-turn-ah{font-size:10px;color:var(--t3);margin-bottom:3px}',
      '.nj-ask-turn-q{color:var(--t1);white-space:pre-wrap;word-break:break-word;margin-bottom:6px}',
      '.nj-ask-turn-a{white-space:pre-wrap;word-break:break-word}',
      '.nj-ask-empty{font-size:12px;color:var(--t3);line-height:1.7}',
      '.nj-ask-warn{color:var(--sem-warn)}'
    ].join('');
    document.head.appendChild(s);
  }

  function slotFor(slotKey) {
    if (slotKey) {
      var s = document.querySelector('[data-ask-slot="' + slotKey + '"]');
      if (s) return s;
    }
    var any = document.querySelector('[data-ask-slot]');
    if (any) return any;
    var m = document.querySelector('main');
    if (m) return m;
    return document.body;
  }

  function build() {
    if (mounted) return;
    mounted = true;
    css();

    var slotKey = window.__njAskSlot || '';
    var host = slotFor(slotKey);

    els.root = el('div', 'nj-ask nj-ask--inline');
    els.root.innerHTML =
      '<div class="nj-ask-h">' +
        '<span class="nj-ask-dot"></span><b>问 dsh</b>' +
        '<span class="nj-ask-title" id="nj-ask-title">新会话</span>' +
        '<span class="nj-ask-ctx" id="nj-ask-ctx">已带入本页上下文</span>' +
      '</div>' +
      '<div class="nj-ask-tools">' +
        '<button id="nj-ask-refresh" type="button" title="重新读取 dsh 消费者心跳">刷新通道状态</button>' +
        '<button id="nj-ask-clearq" type="button" title="只清空本地排队区，不删会话历史">清空排队</button>' +
        '<button id="nj-ask-export" type="button" title="把当前会话导出为 Markdown 文件">导出会话 .md</button>' +
        '<span class="nj-ask-note" id="nj-ask-note"></span>' +
      '</div>' +
      '<div class="nj-ask-queue" id="nj-ask-queue" hidden></div>' +
      '<div class="nj-ask-main">' +
        '<aside class="nj-ask-sessions-wrap">' +
          '<div class="nj-ask-sec"><span>会话</span>' +
            '<button id="nj-ask-new" type="button">+ 新建</button></div>' +
          '<div class="nj-ask-sessions" id="nj-ask-sessions"></div>' +
          '<div class="nj-ask-sec-acts">' +
            '<button id="nj-ask-rename" type="button">重命名</button>' +
            '<button id="nj-ask-del" type="button">删除所选</button>' +
            '<button id="nj-ask-undo" type="button" disabled>撤销删除</button>' +
            '<button id="nj-ask-clearall" type="button">清空全部</button>' +
          '</div>' +
          '<input id="nj-ask-rename-input" class="nj-ask-rename" placeholder="新会话名，Enter 保存，Esc 取消" hidden />' +
        '</aside>' +
        '<section class="nj-ask-in">' +
          '<div class="nj-ask-row">' +
            '<select id="nj-ask-skill" title="选择由哪个 agent 处理：不同技能用不同会话，上下文互不污染">' +
              '<option value="ask">自由问答</option>' +
              '<option value="brief">总览研判</option>' +
              '<option value="hypothesize">因子挖掘</option>' +
              '<option value="tdx2dsl">公式翻译</option>' +
              '<option value="nl2strategy">策略转译</option>' +
            '</select>' +
            '<select id="nj-ask-mode" title="思考档位：本页有默认值，可临时改。快判=只要结论；深推=要证据链与连锁影响">' +
              '<option value="fast">快判</option>' +
              '<option value="standard">标准</option>' +
              '<option value="deep">深推</option>' +
            '</select>' +
          '</div>' +
          '<div class="nj-ask-mode-tip" id="nj-ask-mode-tip">档位：<b>标准</b></div>' +
          '<textarea id="nj-ask-q" placeholder="例如：候选池只有 20 只，是闸门太严还是数据缺失？"></textarea>' +
          '<div class="nj-ask-f">' +
            '<button id="nj-ask-go" type="button">提交</button>' +
            '<span class="nj-ask-hint" id="nj-ask-state">Enter 换行 · Ctrl+Enter 提交 · 同一会话自动带最近 6 轮</span>' +
          '</div>' +
        '</section>' +
        '<section class="nj-ask-ans">' +
          '<div class="nj-ask-task" id="nj-ask-current">当前任务 · 空闲</div>' +
          '<div class="nj-ask-recent" id="nj-ask-recent"></div>' +
          '<div class="nj-ask-log" id="nj-ask-log" hidden></div>' +
          '<div class="nj-ask-empty" id="nj-ask-empty">' +
            '回答会显示在这里。dsh 在线时通常几秒内出结果；dsh 没开也不会丢，消息会进排队区，上线后自动投递。' +
          '</div>' +
        '</section>' +
      '</div>';

    host.appendChild(els.root);

    els.q = document.getElementById('nj-ask-q');
    els.skill = document.getElementById('nj-ask-skill');
    els.mode = document.getElementById('nj-ask-mode');
    els.modeTip = document.getElementById('nj-ask-mode-tip');
    els.go = document.getElementById('nj-ask-go');
    els.log = document.getElementById('nj-ask-log');
    els.empty = document.getElementById('nj-ask-empty');
    els.state = document.getElementById('nj-ask-state');
    els.ctx = document.getElementById('nj-ask-ctx');
    els.title = document.getElementById('nj-ask-title');
    els.sessions = document.getElementById('nj-ask-sessions');
    els.queue = document.getElementById('nj-ask-queue');
    els.note = document.getElementById('nj-ask-note');
    els.current = document.getElementById('nj-ask-current');
    els.recent = document.getElementById('nj-ask-recent');
    els.undo = document.getElementById('nj-ask-undo');
    els.renameInput = document.getElementById('nj-ask-rename-input');

    restoreInputs(activeSession());
    els.go.addEventListener('click', submit);
    els.q.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) submit();
    });
    els.q.addEventListener('input', function () {
      var s = activeSession();
      s.draft = String(els.q.value || '');
      // 输入时别每一键都序列化整个 store，停手 400ms 再落盘
      if (state.draftTimer && typeof clearTimeout === 'function') clearTimeout(state.draftTimer);
      state.draftTimer = setTimer(saveStore, 400);
    });
    els.mode.addEventListener('change', function () {
      var s = activeSession();
      s.mode = els.mode.value;
      s.skill = els.skill.value;
      saveStore();
      paintModeTip();
    });
    els.skill.addEventListener('change', function () {
      var s = activeSession();
      s.skill = els.skill.value;
      saveStore();
    });

    document.getElementById('nj-ask-new').addEventListener('click', newSessionAction);
    document.getElementById('nj-ask-del').addEventListener('click', deleteActive);
    document.getElementById('nj-ask-clearall').addEventListener('click', clearAll);
    els.undo.addEventListener('click', undoDelete);
    document.getElementById('nj-ask-rename').addEventListener('click', function () {
      showRename();
    });
    document.getElementById('nj-ask-refresh').addEventListener('click', function () { refreshStatus(true); });
    document.getElementById('nj-ask-clearq').addEventListener('click', clearQueue);
    document.getElementById('nj-ask-export').addEventListener('click', exportMd);

    els.renameInput.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') commitRename();
      else if (e.key === 'Escape') cancelRename();
    });

    paintAll();
    if (state.storageWarn) note(state.storageWarn, true);

    // 本页该用哪个技能/档位由后端 INTENTS 表决定（前端不各写一份映射）；
    // 同时拿一次通道健康度，抬头就能看出 dsh 在不在处理工单。
    refreshStatus(false);

    // 状态 20 秒刷一次：dsh 上线后排队要能自动投递，用户不必手点
    if (typeof setInterval === 'function') {
      state.statusTimer = setInterval(function () { refreshStatus(false); }, 20000);
      state.tickTimer = setInterval(function () {
        if (pendingTurns().length || store.queue.length) {
          paintCurrent();
          paintRecent();
        }
      }, 1000);
    }
    // 刷新页面后，之前没等到答案的工单要接着轮询，不能让它们在界面上永远「等待中」
    schedulePoll();
  }

  function showRename() {
    if (!els.renameInput) return;
    var s = activeSession();
    els.renameInput.hidden = false;
    els.renameInput.value = s.title || '';
    if (els.renameInput.focus) els.renameInput.focus();
    if (els.renameInput.select) els.renameInput.select();
  }
  function commitRename() {
    if (!els.renameInput) return;
    var v = String(els.renameInput.value || '').trim();
    els.renameInput.hidden = true;
    if (v) renameActive(v);
  }
  function cancelRename() {
    if (els.renameInput) els.renameInput.hidden = true;
  }

  function clearQueue() {
    if (!store.queue.length) { note('排队区已经是空的'); return; }
    var n = store.queue.length;
    store.queue.forEach(function (item) {
      var s = findSession(item.sid);
      var t = findTurn(s, item.tid);
      if (t && !t.a) {
        t.status = 'canceled';
        t.a = '排队已清空，本条未提交给 dsh。';
        t.doneAt = nowMs();
      }
    });
    store.queue = [];
    saveStore();
    paintAll();
    note('已清空排队（' + n + ' 条），相关提问标记为未提交');
  }

  /* ── 自检钩子（只读状态 + 与按钮同义的函数，不参与业务逻辑） ──────────── */
  window.__njAskTest = {
    store: function () { return store; },
    status: function () { return { consumer: state.consumer, err: state.statusErr, lastDeleted: !!state.lastDeleted, flushing: state.flushing }; },
    active: function () { return activeSession(); },
    turns: function () { return activeSession().turns; },
    newSession: newSessionAction,
    switchTo: switchSession,
    rename: renameActive,
    del: deleteActive,
    clearAll: clearAll,
    undo: undoDelete,
    submit: submit,
    refresh: refreshStatus,
    flushQueue: flushQueue,
    markdown: function () { return buildMarkdown(activeSession()); },
    pending: function () { return pendingTurns().length; },
    poll: pollOnce,
    text: function (id) {
      var e = document.getElementById(id);
      if (!e) return '';
      var own = String(e.textContent == null ? '' : e.textContent);
      if (own) return own;
      var parts = [];
      (e.children || []).forEach(function (c) {
        if (c && c.textContent) parts.push(String(c.textContent));
      });
      return parts.join(' ');
    }
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { store = loadStore(); build(); });
  } else {
    store = loadStore();
    build();
  }
})();
