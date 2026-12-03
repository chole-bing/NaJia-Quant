// 身份探活控制组自检 —— 针对 host.js 的 probeBoard()
//
// 为什么必须写这个、而且要真起端口：
//   探活判据写错了比不探活更糟。旧实现在「8877 被别的程序占着」时返回 true
//   （它只问"能不能连上"），于是 dsh 认为看板已就绪、永不启动自己的服务，
//   iframe 里跑的是别人的页面，而状态灯是绿的。这个错误在代码上完全看不出来，
//   只有在"端口上真的坐着别人"时才会显形 —— 所以控制组里必须真起几台假服务。
//
// 五个用例（缺一个就测不出东西）：
//   A 端口空着           → listening:false            （该启动）
//   B 我们的服务在听     → ours:true                  （已就绪）
//   C 别人的服务自报身份 → ours:false reason=foreign   （端口被占）
//   D 别人的服务不自报身份（返回 HTML）→ reason=foreign-not-selfidentifying
//   E 端口有人听但不是 HTTP（裸 TCP 不应答）→ reason=foreign-timeout
//
// C/D/E 三例额外跑一遍**旧判据**（纯 TCP），断言它返回 true。
//   这不是多余：如果旧判据在 C/D/E 上也返回 false，说明测试环境根本没把
//   "别人的服务"起起来，整套用例就是空转。这一步证明用例有区分力。
//
// 用法：node _selftest_probe.js     退出码 0=全绿 1=有红
'use strict'

const http = require('node:http')
const net = require('node:net')
// 必须在 require host.js **之前**置位：host.js 在被 require 的同一瞬间就会写一行
// 「模块已被 import」到 dsh 的启动日志。不打这个标记，自检产生的行和真 dsh 启动
// 产生的行完全无法区分——而「日志变新了 = 插件生效了」正是刚刚白跑 6 天的那类误判。
process.env.NJQUANT_SELFTEST = '1'
const { _selftest } = require('./lib/host.js')

const probeBoard = _selftest.probeBoard

const results = []

function record(name, pass, detail) {
  results.push({ name, pass, detail })
  console.log((pass ? '  [绿] ' : '  [红] ') + name + '  —  ' + detail)
}

/** 拿一个刚被释放的空闲端口（先 bind 0 再关，端口由内核分配）。 */
function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer()
    s.once('error', reject)
    s.listen(0, '127.0.0.1', () => {
      const p = s.address().port
      s.close(() => resolve(p))
    })
  })
}

/** 起一台 HTTP 假服务，返回 { server, port }。 */
function fakeHttp(handler) {
  return new Promise((resolve, reject) => {
    const s = http.createServer(handler)
    s.once('error', reject)
    s.listen(0, '127.0.0.1', () => resolve({ server: s, port: s.address().port }))
  })
}

/** 旧判据复刻：纯 TCP 能连上就 true。用来证明用例有区分力。 */
function tcpOnly(port) {
  return new Promise((resolve) => {
    let settled = false
    const done = (v) => { if (!settled) { settled = true; try { sock.destroy() } catch (e) {} resolve(v) } }
    const sock = net.connect(port, '127.0.0.1')
    sock.setTimeout(800)
    sock.once('connect', () => done(true))
    sock.once('timeout', () => done(false))
    sock.once('error', () => done(false))
  })
}

function closeServer(server, sockets) {
  return new Promise((resolve) => {
    if (sockets) sockets.forEach((s) => { try { s.destroy() } catch (e) {} })
    try { server.close(() => resolve()) } catch (e) { resolve() }
    // close 有时不回调（还有 keep-alive 连接），兜底放行
    setTimeout(resolve, 300)
  })
}

async function main() {
  console.log('身份探活控制组 — 探活判据必须能区分「我们的服务」与「别人占着端口」\n')

  // ── A 端口空着 ─────────────────────────────────────────────────────────
  {
    const p = await freePort()
    const r = await probeBoard(p)
    record('A 端口空着 → 判定未启动',
      r.listening === false && r.ours === false && r.reason === 'closed',
      'port=' + p + ' -> ' + JSON.stringify(r))
  }

  // ── B 我们的服务在听 ───────────────────────────────────────────────────
  {
    const h = await fakeHttp((req, res) => {
      res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' })
      res.end(JSON.stringify({ ok: true, data: { service: '纳佳量化工作台 · UI' } }))
    })
    const r = await probeBoard(h.port)
    const legacy = await tcpOnly(h.port)
    record('B 我们的服务 → ours:true',
      r.listening === true && r.ours === true && r.reason === 'ok',
      'port=' + h.port + ' -> ' + JSON.stringify(r) + '（旧判据也=' + legacy + '，本例两版无差别）')
    await closeServer(h.server)
  }

  // ── C 别人的服务，且自报身份 ───────────────────────────────────────────
  {
    const h = await fakeHttp((req, res) => {
      res.writeHead(200, { 'Content-Type': 'application/json' })
      res.end(JSON.stringify({ ok: true, data: { service: 'QuantDeck 量化工作台 8787' } }))
    })
    const r = await probeBoard(h.port)
    const legacy = await tcpOnly(h.port)
    record('C 别人的服务 → ours:false / foreign',
      r.listening === true && r.ours === false && r.reason === 'foreign',
      'port=' + h.port + ' service=' + JSON.stringify(r.service) + ' -> ' + r.reason)
    record('C′ 旧判据在此例失效（返回 true）→ 用例有区分力',
      legacy === true,
      '旧判据=' + legacy + '（若为 false 说明假服务没起来，本例无效）')
    await closeServer(h.server)
  }

  // ── D 别人在听，但返回的不是 JSON（比如另一个项目的 HTML 首页）────────
  {
    const h = await fakeHttp((req, res) => {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' })
      res.end('<!doctype html><html><body><h1>Some Other App</h1></body></html>')
    })
    const r = await probeBoard(h.port)
    const legacy = await tcpOnly(h.port)
    record('D 非 JSON 应答 → ours:false / not-selfidentifying',
      r.listening === true && r.ours === false && r.reason === 'foreign-not-selfidentifying',
      'port=' + h.port + ' -> ' + r.reason)
    record('D′ 旧判据在此例失效（返回 true）→ 用例有区分力',
      legacy === true, '旧判据=' + legacy)
    await closeServer(h.server)
  }

  // ── E 端口有人听，但不是 HTTP（裸 TCP 接了不答）────────────────────────
  {
    const sockets = []
    const srv = net.createServer((sock) => { sockets.push(sock) /* 刻意不回应 */ })
    await new Promise((res) => srv.listen(0, '127.0.0.1', res))
    const port = srv.address().port
    const t0 = Date.now()
    const r = await probeBoard(port)
    const legacy = await tcpOnly(port)
    record('E 裸 TCP 不应答 → ours:false / timeout',
      r.listening === true && r.ours === false && r.reason === 'foreign-timeout',
      'port=' + port + ' 耗时 ' + (Date.now() - t0) + 'ms -> ' + r.reason)
    record('E′ 旧判据在此例失效（返回 true）→ 用例有区分力',
      legacy === true, '旧判据=' + legacy)
    await closeServer(srv, sockets)
  }

  const red = results.filter((x) => !x.pass)
  console.log('\n合计 ' + results.length + ' 项：绿 ' + (results.length - red.length) + ' / 红 ' + red.length)
  if (red.length) {
    console.log('\n未通过：')
    red.forEach((x) => console.log('  · ' + x.name + ' :: ' + x.detail))
    process.exit(1)
  }
  console.log('全部通过：探活能在「端口被别的程序占着」时给出否定答案，不再把别人的页面当看板。')
  process.exit(0)
}

main().catch((e) => {
  console.error('自检脚本自身异常：' + (e && e.stack || e))
  process.exit(2)
})
