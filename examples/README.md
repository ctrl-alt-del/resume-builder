# 示例

`golden/` 是一份合成 profile。它同时是两样东西：校验器运行的 fixture，以及一份"照着 schema 走、真实 profile 会长成什么样"的可照抄范例。

每条记录都带 `synthetic: true`，校验器要求本目录下的任何文件都必须有这个标记。人设是占位符 —— 相当于中文语境里的"张三" —— 使用保留域名，电话号码全零。见 AGENTS.md I.5。

它覆盖两条路径，因为用户的起点长得很不一样：一条是工程师的产业界经历（`roles/example-tech-2021.md`），另一条是基金侧的投资案例（`projects/photonic-chip-diligence.md`，以及指向它的 `capabilities/technical-diligence.md`）。模型照着抄的时候，别只抄第一条。

还包含一条服务记录（`services/diligence-rehearsal.md`）：服务菜单的卡片长什么样，看它最省事。

不要把本目录拷进 `user/` 再改着用：它是 fixture，这里出错应该让测试套件挂掉，而不是在若干天后吓你一跳。
