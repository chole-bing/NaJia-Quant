
(function () {
  'use strict';

  var state = { cfg: null, activeTab: null, preview: null };

  function $(id) { return document.getElementById(id); }

  /* ---------------- ①②面板 ---------------- */
  function loadConfig() {
    $('d-panels').innerHTML = UI.loadingHtml('加载参数');
    $('d-tabs').innerHTML = '';
    UI.api('/api/d/config').then(function (d) {
      state.cfg = d;
      $('d-tlow').textContent = 't_low ' + (d.t_low_disp || '暂无');
      $('d-updated').textContent = '更新于 ' + (d.updated_at || '暂无');
      if (d.f_dry_run) {
        $('d-banner').innerHTML = '<div class="banner banner--info"><div class="banner__body">' +
          '<div class="banner__title">F 因子处于 dry 期</div>' +
          '照常计算、照常告警，但折减在写进 S_final 前被强制成 1.0——下面每个因子都会写「本应触发多少，当前 dry 不生效」。' +
          '</div></div>';
      } else {
        $('d-banner').innerHTML = '';
      }
      renderTabs(d.groups || []);
    }).catch(function (e) {
      UI.renderError($('d-panels'), e, loadConfig, { title: '参数加载失败' });
    });
  }

  function renderTabs(groups) {
    var want = UI.hash.get('tab');
    var idx = 0;
    if (want) {
      for (var i = 0; i < groups.length; i++) if (groups[i].key === want) idx = i;
    }
    state.activeTab = groups.length ? groups[idx].key : null;
    // HR-69：17 个组名横排一行会挤成「标题位置混乱」，改成每行两个，向参数台看齐。
    var tabBox = $('d-tabs');
    tabBox.style.display = 'grid';
    tabBox.style.gridTemplateColumns = 'repeat(2, minmax(0, 1fr))';
    tabBox.style.gap = '4px';
    tabBox.style.borderBottom = '0';
    tabBox.innerHTML = groups.map(function (g, i) {
      return '<button class="tab" role="tab" data-act="tab" data-tab="' + UI.esc(g.key) + '"' +
        (g.key === state.activeTab ? ' aria-selected="true"' : '') + '>' + UI.esc(g.title) + '</button>';
    }).join('');
    $('d-panels').innerHTML = groups.map(function (g) {
      return '<div data-group="' + UI.esc(g.key) + '"' + (g.key === state.activeTab ? '' : ' hidden') + '>' +
        (g.desc ? '<div class="small muted" style="margin-bottom:10px">' + UI.esc(g.desc) + '</div>' : '') +
        '<div class="form-grid">' + (g.params || []).map(renderParam).join('') + '</div></div>';
    }).join('');
    validate();
  }

  /* HR-69：后端 p.explain 已带「含义/配合/改了会怎样/连锁」+ 决策依据，
     旧版只读 p.help 一行，所以老板看到的是「存储 0–1，界面显示分数」这种看不懂的话。 */
  function explainHtml(p) {
    var ex = p.explain || {};
    if (ex.missing) {
      return '<div class="small muted">说明缺失：param_docs.json 没有 ' +
        UI.esc(p._src || p.path || p.key) + ' 条目（不编说明）。</div>';
    }
    var pairs = (ex.pairs_with || []).map(function (k) {
      return '<code>' + UI.esc(k) + '</code>';
    }).join('、') || '—';
    var ref = p.decision_ref ||
      (p.decision_basis && (p.decision_basis.ref || p.decision_basis.source)) || '';
    var h = '';
    if (ex.meaning) h += '<div style="margin:3px 0"><b>大白话·管什么</b>：' + UI.esc(ex.meaning) + '</div>';
    h += '<div style="margin:3px 0"><b>跟谁配合</b>：' + pairs + '</div>';
    if (ex.final_effect) h += '<div style="margin:3px 0"><b>改了会怎样</b>：' + UI.esc(ex.final_effect) + '</div>';
    if (ex.chain) h += '<div style="margin:3px 0"><b>连锁影响</b>：' + UI.esc(ex.chain) + '</div>';
    if (ref) h += '<div style="margin:3px 0"><b>决策依据</b>：' + UI.esc(ref) + '</div>';
    return h || '<div class="small muted">说明表有条目但字段为空。</div>';
  }

  function renderParam(p) {
    var id = 'dp-' + p.key;
    var input;
    if (typeof p.value === 'boolean') {
      input = '<input id="' + id + '" type="checkbox" data-param-input="' + p.key + '"' + (p.value ? ' checked' : '') + '>';
    } else if (typeof p.value === 'number') {
      input = '<input id="' + id + '" type="number" data-param-input="' + p.key + '" value="' + p.value + '"' +
        (p.min !== undefined && p.min !== null ? ' min="' + p.min + '"' : '') +
        (p.max !== undefined && p.max !== null ? ' max="' + p.max + '"' : '') +
        (p.step ? ' step="' + p.step + '"' : ' step="any"') + '>';
    } else {
      input = '<input id="' + id + '" type="text" data-param-input="' + p.key + '" value="' + UI.esc(p.value) + '">';
    }
    var tier = p.tier === 'fixed'
      ? '<span class="tag tag--line">✓ 已定</span>'
      : '<span class="tag">⚠ 建议</span>';
    var cur = (p.disp && String(p.disp) !== String(p.value)) ? '<span class="pill-note">当前 ' + UI.esc(p.disp) + '</span>' : '';
    return '<div class="field" data-param="' + p.key + '">' +
      '<label for="' + id + '">' + UI.esc(p.label) + ' ' + tier + '</label>' +
      '<div class="row">' + input + cur + '</div>' +
      (p.help ? '<span class="hint">' + UI.esc(p.help) + '</span>' : '') +
      '<details style="margin-top:6px"><summary class="small muted" style="cursor:pointer">' +
      '这个参数管什么 / 改了会怎样（点开看人话解释）</summary>' +
      '<div class="small" style="margin-top:6px;line-height:1.6">' + explainHtml(p) + '</div></details>' +
      '<span class="field-msg"></span></div>';
  }

  function readParams() {
    var out = {};
    var nodes = document.querySelectorAll('[data-param-input]');
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i];
      var k = n.getAttribute('data-param-input');
      if (n.type === 'checkbox') out[k] = n.checked;
      else if (n.type === 'number') out[k] = (n.value === '' ? null : Number(n.value));
      else out[k] = n.value;
    }
    return out;
  }

  /* ② 前端即时校验（后端会再校验一遍） */
  function paramMeta(key) {
    var gs = (state.cfg && state.cfg.groups) || [];
    for (var i = 0; i < gs.length; i++) {
      var ps = gs[i].params || [];
      for (var j = 0; j < ps.length; j++) if (ps[j].key === key) return ps[j];
    }
    return null;
  }

  function validate() {
    var v = readParams();
    var errs = {};
    var w = [v.w_l0, v.w_l1, v.w_l2, v.w_l3];
    for (var i = 0; i < 3; i++) {
      if (typeof w[i] === 'number' && typeof w[i + 1] === 'number' && w[i] < w[i + 1]) {
        errs['w_l' + (i + 1)] = '层级权重倒挂：必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3（' + w[i] + ' < ' + w[i + 1] + '）';
      }
    }
    if (typeof v.max_symbol_pos === 'number') {
      // 2026-12-03 修：这里曾写死 0.20，而老板 A5 已授权解锁（range 0.05–1.0，
      // 运行时由 base×λ÷N 覆盖）。写死的后果不是「校验更严」，是**参数台整体不可保存**：
      // 配置现值 0.5 一加载就判不合规，保存按钮永久禁用。现按参数声明的区间判。
      var mp = paramMeta('max_symbol_pos');
      if (mp && mp.max !== undefined && mp.max !== null) {
        if (v.max_symbol_pos > mp.max + 1e-12) {
          errs.max_symbol_pos = '单标的上限不得超过 ' + mp.max + '（参数声明区间；运行时还会被 base×λ÷N 覆盖）';
        }
      } else if (v.max_symbol_pos > 0.20) {
        errs.max_symbol_pos = '单标的上限不得超过 0.20（= 20%），否则破坏 10 万本金的风险约束';
      }
    }
    if (typeof v.min_order_amount === 'number' && v.min_order_amount < 2000) {
      errs.min_order_amount = '最小发单金额低于 2000 元会让 Top-5 微调全部被抑制（宪法 §2 第 10 项）';
    }
    var bad = Object.keys(errs);
    var nodes = document.querySelectorAll('[data-param]');
    for (var j = 0; j < nodes.length; j++) {
      var key = nodes[j].getAttribute('data-param');
      var msg = nodes[j].querySelector('.field-msg');
      if (errs[key]) {
        nodes[j].classList.add('is-invalid');
        if (msg) msg.textContent = errs[key];
      } else {
        nodes[j].classList.remove('is-invalid');
        if (msg) msg.textContent = '';
      }
    }
    var saveBtn = document.querySelector('[data-act="save"]');
    if (saveBtn) saveBtn.disabled = bad.length > 0;
    $('d-save-hint').textContent = bad.length
      ? ('有 ' + bad.length + ' 项不合规，保存已禁用：' + bad.join(' / '))
      : '拖动或输入只改显示；点「保存」才落盘并记账。';
    return errs;
  }

  /* ③ 保存 */
  function save() {
    var errs = validate();
    if (Object.keys(errs).length) {
      UI.toast('参数不合规，未保存', 'danger');
      return;
    }
    $('d-save-out').innerHTML = UI.loadingHtml('保存中');
    UI.api('/api/d/config', { method: 'POST', body: readParams() }).then(function (d) {
      if (d && d.ok === false) {
        // 服务端校验（前端放过去了也要拦）
        $('d-save-out').innerHTML = '<div class="banner banner--danger"><div class="banner__body">' +
          '<div class="banner__title">服务端拒绝：' + UI.esc(d.error_code) + '</div><ul class="small">' +
          (d.errors || []).map(function (x) {
            return '<li><b class="mono">' + UI.esc(x.field) + '</b>：' + UI.esc(x.message) + '</li>';
          }).join('') + '</ul></div></div>';
        (d.errors || []).forEach(function (x) {
          var f = document.querySelector('[data-param="' + x.field + '"]');
          if (f) {
            f.classList.add('is-invalid');
            var m = f.querySelector('.field-msg');
            if (m) m.textContent = x.message;
          }
        });
        return;
      }
      $('d-save-out').innerHTML = '<div class="banner banner--ok"><div class="banner__body">' +
        '<div class="banner__title">已保存 · trial ' + UI.dash(d.trial_id) + ' · ' + UI.dash(d.applied_at) + '</div>' +
        '<div class="small" style="margin-top:6px"><b>影响范围</b></div><ul class="small">' +
        (d.impacts || []).map(function (x) {
          return '<li>第 ' + x.step + ' 步：' + UI.esc(x.text) + '</li>';
        }).join('') + '</ul>' +
        '<div class="pill-note" style="margin-top:6px">' + UI.dash(d.note) + '</div></div></div>';
      UI.toast('参数已保存并记账', 'ok');
      loadConfig();
    }).catch(function (e) {
      UI.renderError($('d-save-out'), e, save, { title: '保存失败' });
    });
  }

  /* ④ 预览 */
  function preview() {
    $('d-preview-out').innerHTML = UI.loadingHtml('生成拆解');
    UI.api('/api/d/preview', { method: 'POST', body: readParams() }).then(function (d) {
      var rows = (d.orders || []).map(function (r) {
        return '<tr>' +
          '<td><b>' + UI.esc(r.name) + '</b><div class="pill-note mono">' + UI.esc(r.symbol) + '</div></td>' +
          '<td class="num mono-num">' + UI.dash(r.price_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(r.s0_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(r.e_score_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(r.watch_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(r.f_total_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(r.s_final_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(r.w_target_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(r.w_capped_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(r.qty_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(r.amount_disp) + '</td>' +
          '<td>' + (r.emitted ? '发单' : '<span class="tag tag--line">未发单</span>') + '</td>' +
          '<td class="small muted">' + UI.dash(r.suppressed_reason) + '</td>' +
          '<td><span class="tag tag--line">' + UI.dash(r.verdict_label) + '</span></td>' +
          '</tr>';
      }).join('');
      $('d-preview-right').innerHTML = '<span class="tag tag--line">门槛 ' + UI.dash(d.t_low_disp) + '</span>';
      $('d-preview-out').innerHTML =
        '<div class="table-wrap"><table class="table table--tight"><thead><tr>' +
        '<th>标的</th><th class="num">价格</th><th class="num">S₀</th><th class="num">事件</th>' +
        '<th class="num">观察</th><th class="num">F</th><th class="num">S_final</th>' +
        '<th class="num">w_target</th><th class="num">w_capped</th><th class="num">qty</th>' +
        '<th class="num">amount</th><th>发单</th><th>未发单原因</th><th>verdict</th>' +
        '</tr></thead><tbody>' + rows + '</tbody></table></div>' +
        '<div class="small muted" style="margin-top:10px">' + UI.dash(d.chain_note) + '</div>';

      var panel = (d.f_panel || []).map(function (f) {
        return '<div class="card card--muted"><div class="card__body card__body--tight">' +
          '<div class="row"><b>' + UI.esc(f.label) + '</b>' +
          (f.dry ? '<span class="badge badge--pending">dry</span>' : '<span class="badge badge--official">生效</span>') +
          '</div>' +
          '<div class="small t2" style="margin-top:6px">' + UI.esc(f.note) + '</div>' +
          '<div class="pill-note">' + UI.dash(f.sub) + '</div></div></div>';
      }).join('');
      $('d-fpanel').innerHTML = '<div class="small muted" style="margin-bottom:8px">F 因子面板</div>' +
        '<div class="grid grid--4">' + panel + '</div>';
    }).catch(function (e) {
      UI.renderError($('d-preview-out'), e, preview, { title: '预览失败' });
    });
  }

  /* ⑤ 指令 */
  function orders() {
    $('d-orders-out').innerHTML = UI.loadingHtml('读取指令');
    UI.api('/api/d/orders').then(function (d) {
      var rows = (d.orders || []).map(function (o) {
        return '<tr><td><b>' + UI.esc(o.name) + '</b><div class="pill-note mono">' + UI.esc(o.symbol) + '</div></td>' +
          '<td><span class="tag tag--line">' + UI.dash(o.side_label) + '</span></td>' +
          '<td class="num mono-num">' + UI.dash(o.price_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(o.qty_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(o.amount_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(o.w_capped_disp) + '</td></tr>';
      }).join('');
      var sup = (d.suppressed || []).map(function (s) {
        return '<tr><td><b>' + UI.esc(s.name) + '</b><div class="pill-note mono">' + UI.esc(s.symbol) + '</div></td>' +
          '<td><span class="tag tag--line">' + UI.dash(s.side_label) + '</span></td>' +
          '<td class="num mono-num">' + UI.dash(s.qty_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(s.amount_disp) + '</td>' +
          '<td class="small">' + UI.dash(s.reason_text || s.suppressed_reason) + '</td></tr>';
      }).join('');
      $('d-orders-right').innerHTML = '<span class="tag tag--line">发单 ' + UI.dash(d.emitted_count_disp) +
        ' / 未发单 ' + UI.dash(d.suppressed_count_disp) + '</span>';
      $('d-orders-out').innerHTML =
        '<div class="row"><span class="pill-note">日期 ' + UI.dash(d.as_of) + ' · 生成于 ' + UI.dash(d.generated_at) +
        ' · 合计 ' + UI.dash(d.total_amount_disp) + '</span></div>' +
        '<div class="table-wrap" style="margin-top:10px"><table class="table table--tight"><thead><tr>' +
        '<th>标的</th><th>方向</th><th class="num">价格</th><th class="num">手数</th>' +
        '<th class="num">金额</th><th class="num">权重</th></tr></thead><tbody>' + (rows || '<tr><td colspan="6" class="muted">没有可发单的指令</td></tr>') +
        '</tbody></table></div>' +
        '<div class="small muted" style="margin-top:14px;margin-bottom:6px">未发单原因栏</div>' +
        '<div class="table-wrap"><table class="table table--tight"><thead><tr>' +
        '<th>标的</th><th>方向</th><th class="num">手数</th><th class="num">金额</th><th>原因</th>' +
        '</tr></thead><tbody>' + (sup || '<tr><td colspan="5" class="muted">没有未发单标的</td></tr>') + '</tbody></table></div>' +
        '<div class="pill-note" style="margin-top:8px">' + UI.dash(d.note) + '</div>';
    }).catch(function (e) {
      UI.renderError($('d-orders-out'), e, orders, { title: '指令加载失败' });
    });
  }

  /* ⑥ 冲突 */
  function conflicts() {
    $('d-conflicts-out').innerHTML = UI.loadingHtml('读取冲突');
    UI.api('/api/d/conflicts').then(function (d) {
      var rows = (d.conflicts || []).map(function (c) {
        var acts = (c.allowed_actions || []).map(function (a) {
          return '<span class="tag tag--line">' + UI.esc(a) + '</span>';
        }).join(' ');
        return '<tr><td class="mono">' + UI.esc(c.id) + '</td>' +
          '<td><b>' + UI.esc(c.name) + '</b><div class="pill-note mono">' + UI.esc(c.symbol) + '</div></td>' +
          '<td class="small">' + UI.esc(c.channel_a) + '</td>' +
          '<td class="small">' + UI.esc(c.channel_b) + '</td>' +
          '<td class="num mono-num">' + UI.dash(c.a_score_disp) + '</td>' +
          '<td class="num mono-num">' + UI.dash(c.b_score_disp) + '</td>' +
          '<td><span class="tag tag--line">' + UI.dash(c.verdict_label) + '</span></td>' +
          '<td>' + acts + '</td>' +
          '<td class="small muted">' + UI.dash(c.note) + '</td></tr>';
      }).join('');
      $('d-conflicts-out').innerHTML =
        '<div class="banner"><div class="banner__body">' +
        '<div class="banner__title">裁决只出分数，不出方向：' + UI.dash(d.count_disp) + ' 条冲突</div>' +
        '界面不提供「买入/卖出」按钮——方向由 D 侧九步链算，人只在冲突里打分。跨日或批量冲突一律拒绝裁决。' +
        '</div></div>' +
        '<div class="table-wrap" style="margin-top:12px"><table class="table table--tight"><thead><tr>' +
        '<th>编号</th><th>标的</th><th>通道 A</th><th>通道 B</th><th class="num">A 分</th>' +
        '<th class="num">B 分</th><th>verdict</th><th>允许动作</th><th>说明</th>' +
        '</tr></thead><tbody>' + (rows || '<tr><td colspan="9" class="muted">今日没有冲突</td></tr>') +
        '</tbody></table></div>';
    }).catch(function (e) {
      UI.renderError($('d-conflicts-out'), e, conflicts, { title: '冲突加载失败' });
    });
  }

  /* ⑦ 清仓 */
  function liquidate() {
    var previewRows = (state.preview && state.preview.orders) || [];
    var emitted = previewRows.filter(function (r) { return r.emitted; });
    var scopeHtml = emitted.length
      ? emitted.map(function (r) {
        return UI.esc(r.name) + '（' + UI.esc(r.symbol) + '）' + UI.dash(r.qty_disp) + ' 股 / ' + UI.dash(r.amount_disp);
      }).join('<br>')
      : '全部持仓（预览尚未生成，按服务端账本为准）· 不可撤销';
    UI.confirmDanger({
      title: '强制清仓确认',
      warning: '此操作不可撤销：会生成全部持仓的卖出指令清单，并写入 trial 账本。',
      scopeHtml: scopeHtml,
      scopeOptions: [
        { value: 'all', label: '全部持仓' },
        { value: 'preview', label: '仅预览中已发单的标的' }
      ],
      needReason: true
    }).then(function (r) {
      if (!r.confirmed) {
        UI.toast('已取消清仓', 'warn');
        return;
      }
      $('d-liquidate-out').innerHTML = UI.loadingHtml('执行中');
      UI.api('/api/d/liquidate', {
        method: 'POST',
        body: { confirm: r.typed, scope: r.scope, reason: r.reason }
      }).then(function (d) {
        if (d && d.ok === false) {
          $('d-liquidate-out').innerHTML = '<div class="banner banner--danger"><div class="banner__body">' +
            '<div class="banner__title">已拒绝：' + UI.esc(d.error_code) + '</div><ul class="small">' +
            (d.errors || []).map(function (x) { return '<li>' + UI.esc(x.message) + '</li>'; }).join('') +
            '</ul></div></div>';
          return;
        }
        var rows = (d.impact || []).map(function (i) {
          return '<tr><td class="mono">' + UI.esc(i.symbol) + '</td><td class="num mono-num">' + UI.dash(i.qty_disp) +
            '</td><td class="num mono-num">' + UI.dash(i.amount_disp) + '</td></tr>';
        }).join('');
        $('d-liquidate-out').innerHTML = '<div class="banner banner--danger"><div class="banner__body">' +
          '<div class="banner__title">已生成清仓指令（不可撤销）· ' + UI.dash(d.confirmed_at) + '</div>' +
          UI.esc(d.message) + '</div></div>' +
          '<div class="table-wrap" style="margin-top:10px"><table class="table table--tight">' +
          '<thead><tr><th>标的</th><th class="num">股数</th><th class="num">金额</th></tr></thead><tbody>' +
          rows + '</tbody></table></div>';
        UI.toast('清仓指令已生成（人工执行）', 'danger');
      }).catch(function (e) {
        UI.renderError($('d-liquidate-out'), e, liquidate, { title: '清仓失败' });
      });
    });
  }

  /* ⑤ 限制 · 计划 · 分析 */
  function pctOf(x) { return (x === null || x === undefined || isNaN(x)) ? '—' : (x * 100).toFixed(2) + '%'; }
  function moneyOf(x) {
    if (x === null || x === undefined || isNaN(x)) return '—';
    return '¥' + Number(x).toLocaleString('zh-CN', { maximumFractionDigits: 2 });
  }

  function limits() {
    var box = $('d-limits-out');
    box.innerHTML = UI.loadingHtml('读取限制与计划');
    UI.api('/api/d/orders').then(function (d) {
      var L = d.limits;
      if (!L) {
        box.innerHTML = '<div class="banner banner--warn"><div class="banner__body">' +
          '<div class="banner__title">没有限制快照，无法展示「为什么这么买」</div>' +
          UI.esc(d.limits_missing || '缺 limits_*.json') +
          '<div class="small t2" style="margin-top:6px">这不是页面坏了：是 d 侧还没落盘。' +
          '先跑 <span class="mono">python -m d.pipeline</span> 或任一次 run_day。</div></div></div>';
        $('d-limits-right').innerHTML = '';
        return;
      }

      var ch = L.broker || {};
      var chMissing = (ch.missing || []).map(function (m) { return '<li>' + UI.esc(m) + '</li>'; }).join('');
      var chHtml = '<div class="banner ' + (ch.live ? 'banner--danger' : 'banner--info') + '">' +
        '<div class="banner__body"><div class="banner__title">交易通道：' + UI.esc(ch.label || ch.channel || '未知') + '</div>' +
        '<div class="small">' + UI.esc(ch.note || '') + '</div>' +
        '<div class="pill-note" style="margin-top:6px">channel=' + UI.esc(ch.channel) +
        ' · live=' + UI.esc(String(ch.live)) + ' · execution=' + UI.esc(ch.execution) +
        ' · 已配置=' + UI.esc(String(ch.configured)) + '</div>' +
        (chMissing ? '<ul class="small" style="margin-top:6px">' + chMissing + '</ul>' : '') +
        '</div></div>';

      var lim = L.limits || {};
      var hard = lim.hard || {};
      var eff = lim.effective || {};
      var th = L.throttle || {};
      var acc = L.account || {};
      var cells = [
        ['档位', th.level ? (th.level + ' · ' + (th.label || '')) : '未开启', th.basis || '—'],
        ['档位系数 λ', th.lambda === undefined ? '—' : th.lambda, '满仓基准 ' + (th.full_exposure_base === undefined ? '—' : th.full_exposure_base)],
        ['可生效总敞口', pctOf(eff.max_industry_pos), '硬顶 ' + pctOf(hard.max_industry_pos) +
          '；容差带生效时等于当前敞口（不再追目标）'],
        ['单票上限', pctOf(eff.max_symbol_pos), 'base × λ ÷ N' + (th.holdings_n === undefined ? '' : ('=' + th.holdings_n))],
        ['账户总资产', moneyOf(acc.total_asset), '可用现金 ' + moneyOf(acc.cash_left)],
        ['当前敞口', UI.esc(acc.current_exposure_disp || '未知'),
          '容差带的比较基准：目标与它差 <2pp 就不动仓']
      ];
      var limRows = cells.map(function (c) {
        return '<tr><td><b>' + UI.esc(c[0]) + '</b></td><td class="num mono-num">' + UI.esc(String(c[1])) +
          '</td><td class="small t2">' + UI.esc(String(c[2])) + '</td></tr>';
      }).join('');

      var trunc = lim.truncated;
      var truncHtml = trunc ? ('<div class="banner banner--warn" style="margin-top:12px"><div class="banner__body">' +
        '<div class="banner__title">档位被硬顶截断：意图 ' + pctOf(trunc.intended) + ' → 实际 ' + pctOf(trunc.applied) + '</div>' +
        UI.esc(trunc.note) + '</div></div>') : '';

      var le = L.ladder_effect || {};
      var leRows = (le.rows || []).map(function (r) {
        return '<tr><td><b>' + UI.esc(r.level) + '</b></td><td>' + UI.esc(r.label) + '</td>' +
          '<td class="num mono-num">' + r['lambda'] + '</td>' +
          '<td class="num mono-num">' + pctOf(r.intended_exposure) + '</td>' +
          '<td class="num mono-num">' + pctOf(r.applied_exposure) + '</td>' +
          '<td class="num mono-num">' + pctOf(r.symbol_cap) + '</td>' +
          '<td>' + (r.truncated ? '<span class="tag tag--line">被截断</span>' : '—') + '</td></tr>';
      }).join('');
      var leHtml = le.available ? (
        '<div class="small muted" style="margin-top:14px;margin-bottom:6px">档位阶梯对照（四档各自投多少钱）</div>' +
        (le.ladder_effective === false ? ('<div class="banner banner--warn" style="margin-bottom:8px"><div class="banner__body">' +
          '<div class="banner__title">四档总敞口完全相同：档位并未真的降低「总共投多少钱」</div>' +
          UI.esc(le.reason || '') + '</div></div>') : '') +
        '<div class="table-wrap"><table class="table table--tight"><thead><tr>' +
        '<th>档位</th><th>标签</th><th class="num">λ</th><th class="num">意图敞口</th>' +
        '<th class="num">实际敞口</th><th class="num">单票上限</th><th>截断</th>' +
        '</tr></thead><tbody>' + leRows + '</tbody></table></div>') :
        ('<div class="pill-note" style="margin-top:10px">' + UI.esc(le.reason || '档位未开启') + '</div>');

      var pl = L.plan || {};
      var sup = pl.suppressed_by_reason || {};
      var supRows = Object.keys(sup).map(function (k) {
        return '<tr><td class="mono">' + UI.esc(k) + '</td><td class="num mono-num">' + sup[k] + '</td></tr>';
      }).join('') || '<tr><td colspan="2" class="muted">无未发单记录</td></tr>';
      var sells = (d.sells || []).map(function (s) {
        return '<tr><td class="mono">' + UI.esc(s.symbol) + '</td><td>' + UI.esc(s.side) +
          '</td><td class="num mono-num">' + UI.dash(s.qty) + '</td>' +
          '<td class="num mono-num">' + moneyOf(s.amount) + '</td>' +
          '<td class="small">' + UI.esc(s.note || '') + '</td></tr>';
      }).join('') || '<tr><td colspan="5" class="muted">无卖单（' + UI.esc(d.sells_note || '') + '）</td></tr>';

      var planHtml = '<div class="small muted" style="margin-top:14px;margin-bottom:6px">今日计划</div>' +
        '<div class="grid grid--4">' +
        '<div class="card card--muted"><div class="card__body card__body--tight"><div class="small t2">买单</div>' +
        '<div class="mono-num"><b>' + UI.dash(pl.buy_count) + '</b> 笔 · ' + moneyOf(pl.buy_amount) + '</div></div></div>' +
        '<div class="card card--muted"><div class="card__body card__body--tight"><div class="small t2">卖单（主动调仓）</div>' +
        '<div class="mono-num"><b>' + UI.dash(pl.sell_count) + '</b> 笔 · ' + moneyOf(pl.sell_amount) + '</div></div></div>' +
        '<div class="card card--muted"><div class="card__body card__body--tight"><div class="small t2">交给通道</div>' +
        '<div class="mono-num"><b>' + UI.dash(pl.ticket_count) + '</b> 笔</div></div></div>' +
        '<div class="card card--muted"><div class="card__body card__body--tight"><div class="small t2">Top-N 截断</div>' +
        '<div class="mono-num">' + UI.dash(pl.top_n) + '</div></div></div>' +
        '</div>' +
        '<div class="small muted" style="margin-top:10px;margin-bottom:6px">未发单原因分布</div>' +
        '<div class="table-wrap"><table class="table table--tight"><thead><tr><th>原因</th><th class="num">条数</th>' +
        '</tr></thead><tbody>' + supRows + '</tbody></table></div>' +
        '<div class="small muted" style="margin-top:10px;margin-bottom:6px">卖单明细</div>' +
        '<div class="table-wrap"><table class="table table--tight"><thead><tr><th>标的</th><th>方向</th>' +
        '<th class="num">数量</th><th class="num">金额</th><th>说明</th></tr></thead><tbody>' + sells + '</tbody></table></div>';

      var anaRows = (L.analysis || []).map(function (a) {
        return '<tr><td><b>' + UI.esc(a.key) + '</b></td><td class="mono-num">' + UI.esc(String(a.value)) +
          '</td><td class="small t2">' + UI.esc(a.why || '') + '</td></tr>';
      }).join('');

      $('d-limits-right').innerHTML = '<span class="tag tag--line">快照 ' + UI.esc(L.as_of || '—') +
        ' · 生成 ' + UI.esc(String(L.generated_at || '—').replace('T', ' ').slice(11, 16)) + '</span>';
      box.innerHTML = chHtml +
        '<div class="table-wrap" style="margin-top:12px"><table class="table table--tight"><thead><tr>' +
        '<th>项目</th><th class="num">取值</th><th>说明</th></tr></thead><tbody>' + limRows +
        '</tbody></table></div>' + truncHtml + leHtml + planHtml +
        '<div class="small muted" style="margin-top:14px;margin-bottom:6px">分析依据（逐条可查）</div>' +
        '<div class="table-wrap"><table class="table table--tight"><thead><tr>' +
        '<th>项目</th><th class="num">取值</th><th>为什么是这个值</th></tr></thead><tbody>' + anaRows +
        '</tbody></table></div>' +
        '<div class="pill-note" style="margin-top:10px">' + UI.esc(pl.note || '') + '</div>';
    }).catch(function (e) {
      UI.renderError(box, e, limits, { title: '限制与计划加载失败' });
    });
  }

  /* 事件 */
  document.addEventListener('click', function (ev) {
    var el = ev.target.closest ? ev.target.closest('[data-act]') : null;
    if (!el || el.disabled) return;
    var act = el.getAttribute('data-act');
    if (act === 'tab') {
      ev.preventDefault();
      var k = el.getAttribute('data-tab');
      state.activeTab = k;
      UI.hash.set('tab', k);
      var tabs = document.querySelectorAll('[data-act="tab"]');
      for (var i = 0; i < tabs.length; i++) tabs[i].setAttribute('aria-selected',
        tabs[i].getAttribute('data-tab') === k ? 'true' : 'false');
      var panels = document.querySelectorAll('[data-group]');
      for (var j = 0; j < panels.length; j++) panels[j].hidden = (panels[j].getAttribute('data-group') !== k);
      return;
    }
    if (act === 'save') { ev.preventDefault(); save(); }
    else if (act === 'reload') { ev.preventDefault(); loadConfig(); }
    else if (act === 'preview') { ev.preventDefault(); preview(); }
    else if (act === 'orders') { ev.preventDefault(); orders(); }
    else if (act === 'limits') { ev.preventDefault(); limits(); }
    else if (act === 'conflicts') { ev.preventDefault(); conflicts(); }
    else if (act === 'liquidate') { ev.preventDefault(); liquidate(); }
  });

  document.addEventListener('input', function (ev) {
    var t = ev.target;
    if (t && t.getAttribute && t.getAttribute('data-param-input')) validate();
  });
  document.addEventListener('change', function (ev) {
    var t = ev.target;
    if (t && t.getAttribute && t.getAttribute('data-param-input')) validate();
  });


  /* ---------------- HR-103 敞口档位实测 ---------------- */
  function renderExposure(d) {
    if (!d.ok) {
      $('d-exp-right').textContent = '不可用';
      $('d-exp').innerHTML = '<div class="empty">' + UI.esc(d.message || '实测数据不可用') + '</div>';
      return;
    }
    $('d-exp-right').innerHTML = '<span class="pill-note">' + d.days_observed + ' 个交易日 · ' +
      UI.esc(d.observed_from) + ' ~ ' + UI.esc(d.observed_to) + '</span>';
    function table(mode, label) {
      var v = d.modes[mode + '_verdict'] || {};
      var rows = d.modes[mode] || [];
      var ladder = '';
      if (typeof v.effective_levels === 'number') {
        var degenerate = v.effective_levels < v.declared_levels;
        ladder = '<span class="tag tag--line" style="margin-left:6px' +
          (degenerate ? ';color:var(--warn)' : '') + '">有效档位 ' +
          v.effective_levels + ' / 声明 ' + v.declared_levels + '</span>' +
          (degenerate
            ? '<div class="small" style="margin-top:4px;color:var(--warn)">⚠ ' +
              UI.esc(v.ladder_note || '') +
              ' —— 滑块上这几档拨过去没有区别，别当成 5 档用。</div>'
            : '');
      }
      return '<div style="margin-top:10px"><b>' + label + '</b> ' +
        (v.ok ? '<span class="tag tag--line">相邻档差全部 ≤ ' + d.max_adjacent_pp + 'pp</span>'
              : '<span class="tag tag--line" style="color:var(--danger)">相邻档差超限 ' +
                UI.esc((v.violations || []).map(function (x) { return 'λ=' + x.lambda + '→' + x.diff_pp + 'pp'; }).join('、')) +
                '</span>') + ladder +
        '<div class="table-wrap" style="margin-top:6px"><table class="table table--tight">' +
        '<thead><tr><th class="num">λ</th><th class="num">平均敞口</th><th class="num">最小</th>' +
        '<th class="num">最大</th><th class="num">相邻档差</th><th>判定</th></tr></thead><tbody>' +
        rows.map(function (r) {
          return '<tr><td class="num">' + r.lambda.toFixed(2) + '</td>' +
            '<td class="num mono-num">' + r.mean_pct.toFixed(2) + '%</td>' +
            '<td class="num">' + r.min_pct.toFixed(2) + '%</td>' +
            '<td class="num">' + r.max_pct.toFixed(2) + '%</td>' +
            '<td class="num">' + (r.adjacent_diff_pp === null ? '—' : r.adjacent_diff_pp.toFixed(2)) + '</td>' +
            '<td>' + (r.adjacent_ok === null ? '—' : (r.adjacent_ok ? 'ok' : '超限')) + '</td></tr>';
        }).join('') + '</tbody></table></div></div>';
    }
    $('d-exp').innerHTML = table('trim', 'trim（按剩余额度削减）') +
      table('reject', 'reject（全收或全拒）') +
      '<div class="banner banner--warn" style="margin-top:12px"><div class="banner__body">' +
      '<div class="banner__title">怎么读这张表</div>' +
      UI.esc(d.note) + '<div class="pill-note" style="margin-top:6px">复现：' + UI.esc(d.repro) + '</div>' +
      '</div></div>';
  }

  function loadExposure() {
    UI.api('/api/exposure/levels').then(renderExposure).catch(function (e) {
      UI.renderError($('d-exp'), e, loadExposure, { title: '敞口实测加载失败' });
    });
    loadExposureChain();
  }

  /* ---------------- R50-05 解释链路：λ 是怎么变成最终敞口的 ---------------- */
  function loadExposureChain() {
    UI.api('/api/exposure/chain').then(function (d) {
      var box = $('d-exp-chain');
      if (!box) return;
      if (!d.ok) {
        box.innerHTML = '<div class="empty">' + UI.esc(d.message || '解释链路不可用') + '</div>';
        return;
      }
      var steps = (d.steps || []).map(function (s) {
        return '<li><b>' + s.step + '. ' + UI.esc(s.title) + '</b> —— ' + UI.esc(s.detail) +
          '<div class="pill-note" style="margin-top:2px">源：' + UI.esc(s.src) + '</div></li>';
      }).join('');
      var lad = (d.ladder || []).map(function (r) {
        var rj = r.modes.reject || {}, tr = r.modes.trim || {};
        return '<tr><td class="num">' + r.lambda.toFixed(2) + '</td>' +
          '<td class="num">' + r.effective_cap_pct.toFixed(1) + '%<span class="pill-note"> (' +
          UI.esc(r.cap_binding) + ')</span></td>' +
          '<td class="num mono-num">' + (rj.exposure_pct === undefined ? '—' : rj.exposure_pct.toFixed(2) + '%') + '</td>' +
          '<td class="num">' + (rj.undershoot_pp === undefined ? '—' : rj.undershoot_pp.toFixed(1)) + '</td>' +
          '<td class="num mono-num">' + (tr.exposure_pct === undefined ? '—' : tr.exposure_pct.toFixed(2) + '%') + '</td>' +
          '<td class="num">' + (tr.undershoot_pp === undefined ? '—' : tr.undershoot_pp.toFixed(1)) + '</td></tr>';
      }).join('');
      box.innerHTML =
        '<details open style="margin-top:6px"><summary style="cursor:pointer">' +
        '<b>为什么是这个数 · λ → 三道门 → 组合敞口</b></summary>' +
        '<ol class="small" style="margin:8px 0 0 18px;line-height:1.7">' + steps + '</ol>' +
        '<div class="table-wrap" style="margin-top:8px"><table class="table table--tight">' +
        '<thead><tr><th class="num">λ</th><th class="num">生效上限</th>' +
        '<th class="num">reject 实测</th><th class="num">欠量 pp</th>' +
        '<th class="num">trim 实测</th><th class="num">欠量 pp</th></tr></thead><tbody>' +
        lad + '</tbody></table></div>' +
        (d.conclusion ? '<div class="banner banner--warn" style="margin-top:10px">' +
          '<div class="banner__body"><div class="banner__title">最深欠量点</div>' +
          UI.esc(d.conclusion) + '</div></div>' : '') +
        '<div class="pill-note" style="margin-top:6px">源：' + UI.esc(d.src) +
        ' ｜ 复现：' + UI.esc(d.repro) + '</div></details>';
    }).catch(function (e) {
      var box = $('d-exp-chain');
      if (box) box.innerHTML = '<div class="empty">解释链路加载失败：' + UI.esc(e.message || e) + '</div>';
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    loadConfig();
    // 限制/计划/分析是常驻信息，进页面就拉，不用等用户点按钮（老板 2026-12-03 要求「都能看出来」）
    limits();
    loadExposure();
  });
})();
