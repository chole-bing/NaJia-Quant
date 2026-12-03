// 纳佳看板 ↔ dsh agent 的直连桥（B 路径：插件内调 agent 服务，不经 HTTP 桥）
//
// ── 为什么要按技能分 agent ────────────────────────────────────────────────
// 一个会话同时干「总览研判」和「通达信翻译」，上下文会互相污染：
// 研判里聊过的持仓会跑进公式翻译的 prompt，翻译的 DSL 语法又挤占研判的上下文窗口。
// 所以：每个技能一个 profile，且**每次任务建一次性会话**（不复用），跑完即弃。
// 常驻会话（openclaw-bridge 那种）适合聊天，不适合每天自动跑批。
//
// ── 深度差异怎么体现 ────────────────────────────────────────────────────
// dsh 的 agent 会话不直接暴露 temperature，所以「深度」由三件事控制：
//   ① model  —— 留空跟随 dsh 当前默认模型；要更强推理可填同一 provider 下的深度模型名
//   ② timeoutMs —— 给它多少时间想。翻译公式 90s 足够，挖因子给 300s
//   ③ depth  —— 1 直接答 / 2 先列证据再结论 / 3 证据+自查+备选
// 这三项 + maxTurns / includeContext / extraSystem 全部外置在插件根目录 skills.json，
// 改参数不用碰代码；system 防线（角色与硬规矩）仍留在本文件 BUILTIN 里。
'use strict'

const { randomUUID } = require('node:crypto')

const QUANT_HOME = process.env.NJQUANT_HOME
  || 'E:/Deepseek Harness Project/纳佳量化工作台/quant'

// 公共铁律：写进每个 profile 的 system 前缀，避免各写一遍、也避免漏写
const COMMON_RULES = [
  '你在「纳佳量化工作台」项目里工作，项目根目录是 ' + QUANT_HOME + '。',
  '可用工具：读文件、跑命令。Python 一律用 .venv/Scripts/python.exe（系统 python 缺 pandas）。',
  '',
  '硬规矩（违反即视为失败）：',
  '1. 不许编造数字。任何数值必须来自你实际读到的文件或命令输出，并说明文件路径。',
  '2. 拿不到的数据写「取不到」，不要用推测值填充。',
  '3. 不要修改 d/ e/ b/ c/ 下的业务代码或产物，除非用户明确要求。',
  '4. 不要启动/重启看板服务（8877），不要碰 dsh 配置。',
].join('\n')

// 技能画像（**内置基线**）。model 留空 = 跟随 dsh 当前默认模型（最安全，换机器也能跑）
//
// ⚠ 这里的 system 是防线（角色 + 硬规矩），**不放到 skills.json 里**，避免被随手改坏。
//   可调项（model / timeoutMs / depth / maxTurns / includeContext / extraSystem / enabled）
//   全部外置到插件根目录的 skills.json，见下面的 reloadProfiles()。
const BUILTIN = {
  // 自由问答：用户在任一屏点「问 dsh」提交的问题
  ask: {
    label: '自由问答',
    model: '',
    timeoutMs: 180000,
    system: [
      COMMON_RULES,
      '',
      '角色：你是这个量化项目的主力工程师。用户在看板某一屏上问了一个问题。',
      '回答要求：',
      '- 先给结论（1-2 句），再给证据（文件路径 + 具体字段/行号）。',
      '- 涉及数值必须能追溯到文件；不确定的地方明说「不确定」。',
      '- 不要长篇铺陈，控制在 15 行以内。',
    ].join('\n'),
  },

  // 总览研判：每日收盘后把一堆数字翻成一段判断
  brief: {
    label: '总览研判',
    model: '',
    timeoutMs: 150000,
    system: [
      COMMON_RULES,
      '',
      '角色：复盘分析师。把当日结构化数据翻译成能让人当天做决定的文字。',
      '必须先读 llm/prompts/brief.md，严格按里面的输出 schema 与 7 条硬规则执行。',
      '关键约束：alerts 是数据突变告警，不是交易信号；不做点位预测；不承诺收益。',
    ].join('\n'),
  },

  // 因子挖掘：发散 → 收敛。这类任务最费时间，给足超时
  hypothesize: {
    label: '因子挖掘',
    model: '',
    timeoutMs: 300000,
    system: [
      COMMON_RULES,
      '',
      '角色：因子研究员。产出可被 engine/dsl.py 解析的候选假设。',
      '必须遵守：',
      '- 每条假设先写因果（because / so），写不出因果的不许进候选池。',
      '- 先读 engine/dsl.py 导出可用算子，不要引用不存在的算子。',
      '- 同一经济逻辑最多 3 个表达式（换窗口算同一逻辑）。',
      '- 输出 20 条以内，按预期 IC 强度排序。',
      '自检：逐条确认表达式能被 dsl 解析；解析不过的删掉，不要留。',
    ].join('\n'),
  },

  // 通达信公式翻译：零发散，一次给准答案
  tdx2dsl: {
    label: '公式翻译',
    model: '',
    timeoutMs: 90000,
    system: [
      COMMON_RULES,
      '',
      '角色：通达信公式翻译器。把 .tn6/.txt 公式翻成项目 DSL。',
      '必须遵守：',
      '- 逐行给映射（原行 → DSL），不要只给最终结果。',
      '- BACKSET / REFX / 跨周期引用等未来函数，必须列入 unsupported 并说明原因，',
      '  绝不许"翻译成差不多的"——那会让策略自带未来函数而使用者不知道。',
      '- 翻译完自查：表达式能否被 engine/dsl.py 解析。',
    ].join('\n'),
  },

  // 自然语言转策略：出报告 + 待审改动，落盘必须过人工确认
  nl2strategy: {
    label: '策略转译',
    model: '',
    timeoutMs: 120000,
    system: [
      COMMON_RULES,
      '',
      '角色：把一句自然语言变成参数改动提案。',
      '必须先读真源当前值，产出 {path, from, to, reason} 形式的改动清单。',
      '',
      '三处真源，改哪一处后果完全不同，必须先判清：',
      '- d/config.yaml      → 调参。改完重启看板即生效。',
      '- d/f/registry.yaml  → 改因子定义。改完必须重跑因子落盘（f_daily），否则打分仍用旧阈值。',
      '- e/config.py        → 改代码常量（成本/滑点）。改完要重跑回测与绩效，并过自检。',
      '',
      '铁律：',
      '- 65 项参数全部可提改动建议，包括 14 项硬锁（t_low / W_L0~L3 / max_symbol_pos 等）。',
      '  硬锁不等于禁止建议，而是「必须走批准」：提案里要标 needs_approval=true。',
      '- 绝不直接写文件。落盘只有两条合法路径：',
      '  ① 人工在参数台手动改；',
      '  ② 调 POST /api/params/apply，且硬锁项必须带 approval_id。',
      '- 提出改动前，先调 POST /api/params/report 拿详细分析报告，',
      '  报告里有每项的含义/配合/影响/连锁，把你自己的判断和报告对齐后再给结论。',
      '- 每个改动都要写风险：改大改小分别会发生什么，会连带影响哪些参数。',
      '- 改动落在 registry.yaml 或 e/config.py 时，必须显式提醒「改完要重跑什么」。',
    ].join('\n'),
  },
}

// ── 可调项加载（skills.json）─────────────────────────────────────────────
// 为什么外置：不同技能需要的思考深度不一样（翻译公式要零发散、挖因子要发散后收敛），
// 这类偏好会天天调。写死在代码里意味着每次微调都要改 .js 并重启，还容易改坏防线。
// 所以：可调项进 JSON，system 防线留在代码里。
const fs = require('node:fs')
const nodePath = require('node:path')

const CFG_PATH = nodePath.join(__dirname, '..', 'skills.json')

// 每个技能的默认深度/轮次/是否带上下文（skills.json 缺项时用这些）
const TUNABLE_DEFAULTS = {
  ask: { depth: 2, maxTurns: 12, includeContext: true },
  brief: { depth: 3, maxTurns: 10, includeContext: true },
  hypothesize: { depth: 3, maxTurns: 25, includeContext: false },
  tdx2dsl: { depth: 1, maxTurns: 8, includeContext: false },
  nl2strategy: { depth: 2, maxTurns: 10, includeContext: true },
}

// depth 的含义：dsh 的 agent 会话不暴露 temperature，所以「思考深度」只能靠
// ① 模型选择 ② 给多少时间 ③ prompt 里要不要强制自查。这里管第 ③ 项。
const DEPTH_TEXT = {
  1: '思考深度 1（快）：直接给结论与理由，不要展开推演，不要列备选。',
  2: '思考深度 2（标准）：先列出你实际查到的证据（文件路径/命令输出），再下结论。',
  3: '思考深度 3（深）：先列证据 → 自查一遍（有没有编造数字、有没有漏读文件）→ 给结论 → 给 1 个备选方案及其代价。',
}

function buildDefaults(key) {
  const b = BUILTIN[key]
  const t = TUNABLE_DEFAULTS[key] || {}
  return {
    label: b.label,
    enabled: true,
    model: b.model,
    timeoutMs: b.timeoutMs,
    depth: t.depth === undefined ? 2 : t.depth,
    maxTurns: t.maxTurns === undefined ? 10 : t.maxTurns,
    includeContext: t.includeContext !== false,
    extraSystem: '',
  }
}

// 活对象：host.js 拿到的就是这个引用，reload 时原地改写，引用不失效
const PROFILES = {}

function clampNum(v, fallback, min) {
  const n = Number(v)
  return Number.isFinite(n) && n >= min ? n : fallback
}

/** 读 skills.json 合并到 PROFILES（原地改写，可反复调用）。返回是否有文件被读到。 */
function reloadProfiles() {
  let doc = null
  try {
    doc = JSON.parse(fs.readFileSync(CFG_PATH, 'utf8'))
  } catch (e) {
    if (e && e.code !== 'ENOENT') {
      console.error('[njquant-board] skills.json 解析失败，回退内置默认值: ' + (e && e.message))
    }
    doc = null
  }
  const src = (doc && doc.skills) || {}

  for (const key of Object.keys(BUILTIN)) {
    const base = buildDefaults(key)
    const over = src[key] || {}
    const merged = { ...base }
    for (const f of Object.keys(base)) {
      if (over[f] !== undefined) merged[f] = over[f]
    }
    // 数值与开关做一次净化：写错类型不该把技能跑挂
    merged.timeoutMs = clampNum(merged.timeoutMs, base.timeoutMs, 5000)
    merged.depth = [1, 2, 3].includes(Number(merged.depth)) ? Number(merged.depth) : base.depth
    merged.maxTurns = clampNum(merged.maxTurns, base.maxTurns, 1)
    merged.includeContext = merged.includeContext !== false
    merged.enabled = merged.enabled !== false
    merged.extraSystem = typeof merged.extraSystem === 'string' ? merged.extraSystem : ''
    merged.system = BUILTIN[key].system      // 防线只认代码
    merged.source = over && Object.keys(over).length ? 'skills.json' : 'builtin'
    PROFILES[key] = merged
  }

  // 未知键只警告不新增：拼错一个字母就静默多出一个技能，比报错更难发现
  const unknown = Object.keys(src).filter((k) => !BUILTIN[k])
  if (unknown.length) {
    console.error('[njquant-board] skills.json 含未知技能键（已忽略）: ' + unknown.join(', '))
  }
  return doc !== null
}

reloadProfiles()

function profileOf(skill) {
  return PROFILES[skill] || PROFILES.ask
}

/** 从 dsh 默认模型服务取 {provider, model}。取不到返回 null（调用方降级）。 */
function baseSelection(ctx) {
  try {
    const dm = ctx.get('agentDefaultModel')
    if (!dm) return null
    const sel = typeof dm.currentSelection === 'function' ? dm.currentSelection() : null
    if (!sel || !sel.provider || !sel.model) return null
    return { provider: sel.provider, model: sel.model }
  } catch (e) {
    return null
  }
}

/** createUserMessage 优先用官方实现；import 失败时按同形状手工构造（不静默降级为无效对象）。 */
let _mkMsg = null
async function messageFactory() {
  if (_mkMsg) return _mkMsg
  try {
    const mod = await import('@deepseek-ai/dsh-llm')
    if (mod && typeof mod.createUserMessage === 'function') {
      _mkMsg = mod.createUserMessage
      return _mkMsg
    }
  } catch (e) { /* 落到手工构造 */ }
  _mkMsg = (o) => o
  return _mkMsg
}

/** 扫会话事件，取最后一条 assistant 文本 + turn 结束原因。不 import 任何包。 */
function scanOutput(agent) {
  let text = ''
  let reason = null
  const events = (agent && agent.session && agent.session.events) || []
  for (const ev of events) {
    if (ev.type === 'assistant/message') {
      const blocks = (ev.data && ev.data.message && ev.data.message.content) || []
      const joined = blocks
        .filter((b) => b && b.type === 'text')
        .map((b) => b.text || '')
        .join('')
      if (joined) text = joined
    } else if (ev.type === 'turn/end') {
      reason = (ev.data && ev.data.reason) || reason
    }
  }
  return { text, reason }
}

function withTimeout(promise, ms, label) {
  let timer = null
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error((label || '操作') + ' 超时 ' + ms + 'ms')), ms)
  })
  return Promise.race([promise, timeout]).finally(() => {
    if (timer) clearTimeout(timer)
  })
}

/**
 * 跑一次任务。每次新建一次性会话，跑完不复用。
 *
 * @param ctx      cordis 上下文（需已 inject agents/agentDefaultModel）
 * @param skill    PROFILES 的键；未知键回退 ask
 * @param prompt   用户侧内容（问题或任务描述）
 * @param context  附加上下文（页面、筛选条件等），序列化后附在 prompt 后
 * @param override 工单级档位覆盖 {depth,timeoutMs,maxTurns,emphasis}（看板按页面给）
 * @returns {skill,label,model,text,reason,ms,sessionId}
 *
 * 为什么 override 只覆盖这四项：技能画像管「这个技能的默认性格」，
 * 档位管「这一次要多少思考量」。档位不能碰 system（防线在 BUILTIN 里），
 * 否则看板传一个超长 emphasis 就能把硬规矩挤掉。
 */
async function runOnce(ctx, skill, prompt, context, override) {
  const prof = profileOf(skill)
  if (prof.enabled === false) {
    const err = new Error('技能「' + (prof.label || skill) + '」已在 skills.json 里关闭（enabled=false）')
    err.code = 'SKILL_DISABLED'
    throw err
  }
  const ov = override && typeof override === 'object' ? override : {}

  // 净化：档位来自磁盘工单，写错类型不该把整次任务跑挂，更不该变成任意大数
  const depth = [1, 2, 3].includes(Number(ov.depth)) ? Number(ov.depth) : prof.depth
  const timeoutMs = clampNum(ov.timeoutMs, prof.timeoutMs, 5000)
  const maxTurns = clampNum(ov.maxTurns, prof.maxTurns, 1)
  const emphasis = typeof ov.emphasis === 'string' ? ov.emphasis.slice(0, 800) : ''

  const agents = ctx.get('agents')
  if (!agents) {
    const err = new Error('dsh agent 服务不可用（inject 未满足或版本不支持）')
    err.code = 'NO_AGENTS'
    throw err
  }
  const base = baseSelection(ctx)
  if (!base) {
    const err = new Error('取不到 dsh 默认模型（Settings 里未配置模型？）')
    err.code = 'NO_MODEL'
    throw err
  }

  const started = Date.now()
  const sessionId = 'njq-' + skill + '-' + Date.now() + '-' + randomUUID().slice(0, 8)

  // agentOptions：provider 跟随默认；model 留空则跟随默认，填了就换（同 provider 内）
  // 档位可选换模型（MODES[i].model）：空 = 跟随技能画像 → 再跟随 dsh 默认。
  // 只接受字符串，且由 dsh 自己校验模型名（换错会报错，不会静默回退）。
  const ovModel = typeof ov.model === 'string' && ov.model.trim() ? ov.model.trim() : ''
  const agentOptions = { provider: base.provider, model: ovModel || prof.model || base.model }

  const created = await agents.create({
    sessionId,
    meta: { cwd: QUANT_HOME },
    agentOptions,
  })
  const agent = created && created.agent
  if (!agent) {
    const err = new Error('agent 创建失败：返回体里没有 agent')
    err.code = 'CREATE_FAILED'
    throw err
  }

  // system 组装顺序：防线 → 深度要求 → 档位强调 → 轮次上限 → 额外约束 → 上下文 → 任务
  const parts = [
    prof.system,
    '',
    DEPTH_TEXT[depth] || DEPTH_TEXT[2],
  ]
  if (emphasis) parts.push(emphasis)
  parts.push('轮次上限：' + maxTurns + ' 轮工具调用内必须给出答案，不要无限翻文件。')
  if (prof.extraSystem) parts.push('', '额外约束：' + prof.extraSystem)
  parts.push('', '---', '')
  if (prof.includeContext !== false && context && Object.keys(context).length) {
    parts.push('【当前上下文】', JSON.stringify(context, null, 1), '')
  }
  parts.push('【任务】', String(prompt || '').trim())
  const text = parts.join('\n')

  const mk = await messageFactory()
  agent.followup(mk({ content: [{ type: 'text', text }], source: { kind: 'user' } }))

  // 等它跑完。注意：超时只是我们不等了，agent 侧可能仍在跑（无取消 API），
  // 所以超时的会话会继续消耗 token —— timeoutMs 要给够，不要靠超时当刹车。
  await withTimeout(agent.whenIdle(), timeoutMs, prof.label)

  const out = scanOutput(agent)
  return {
    skill,
    label: prof.label,
    model: agentOptions.model,
    provider: agentOptions.provider,
    depth,
    maxTurns,
    timeoutMs,
    text: out.text,
    reason: out.reason,
    ms: Date.now() - started,
    sessionId: (agent.session && agent.session.id) || sessionId,
  }
}

module.exports = {
  PROFILES, profileOf, runOnce, QUANT_HOME, scanOutput,
  reloadProfiles, DEPTH_TEXT, CFG_PATH,
}
