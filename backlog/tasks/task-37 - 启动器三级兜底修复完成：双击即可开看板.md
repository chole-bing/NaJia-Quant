---
id: TASK-37
title: 启动器三级兜底修复完成：双击即可开看板，不再依赖 AI 会话环境
status: 已完成
assignee: []
created_date: '2026-12-04T09:17:34Z'
updated_date: '2026-12-04T01:19:04Z'
labels:
  - 修复记录
dependencies: []
priority: 低
type: 杂务
ordinal: 37000
---

## Description
**这是什么**：`打开任务看板.bat` 12-03/04 连续两次故障的修复记录。现已修好，双击即可打开中文看板。

**前因**：① 文件本身是 UTF-8 + 纯 LF，cmd.exe 按字节切行错位、按 GBK 解码中文 → 一屏「不是内部或外部命令」+ 乱码；② 2026-12-03 22:27 WorkBuddy 升级 node（22.22.2-6→22.23.4-6），npm 全局包（含看板 CLI backlog.md）被连根删掉；③ backlog 只装在 WorkBuddy 会话注入的 PATH 里，双击环境（注册表 PATH）查不到。

**结论（修了什么）**：① bat 按 GBK(cp936)+CRLF 重写 204 行，编码契约统一（chcp 936 + PYTHONIOENCODING=gbk）；② backlog.md@1.57.4 锁版本装到固定目录 `E:\_NAJIA_TOOLS\najia-backlog`（平台升级不会删）；③ 启动器三级兜底查找：固定目录 → .workbuddy\node\versions\* 动态扫 → 系统 PATH；④ 真实探活替代 timeout 干等，服务没起明确报错不开浏览器；⑤ 端口占用预检给 PID+taskkill；⑥ 新增 `--check`（只自检）与 `--no-browser` 参数。

**验收**：注册表 PATH（=双击环境）实测 `--check` exit=0 且命中固定目录；完整启动 exit=0、两端口监听、HTTP 200 页面含中文。提交 769b0bb + 156ea32。

**复现命令**：`cmd /c "E:\Deepseek Harness Project\纳佳量化工作台\打开任务看板.bat" --check`
