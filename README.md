# Resume Builder

一个隐私优先、本地优先的简历构建器。你的职业经历只存在你自己的机器上，也只留在那里；本仓库管理的是工具与文档，从不管理那个人本身。

> **本仓库默认公开。永远不要提交个人数据。**
> 真实的 profile 数据放在 `user/`，它被 git 忽略。参与贡献、或让 AI agent 接手这个代码库之前，请先读 [AGENTS.md](AGENTS.md) —— 项目宪法。第一条不可协商。

## 面向谁

三种作者身份，两类读者：

| 作者 | 目标读者 |
| --- | --- |
| 软件工程师 / 技术岗 | VC 基金（技术尽调、技术人才岗），或种子轮到 C 轮的创业公司 |
| HR / 人事 | 基金的平台、人才或运营岗；或创业公司的第一位 HR |
| 投资人 | 另一家基金（deal sheet 与投资论点），或创业公司的业务岗 |

每一种组合都是一次不同的翻译：基金合伙人扫的是赛道、阶段和一份站得住脚的 deal sheet；招第一个工程师的创始人要的是周一早上就能干活、能自己扛事的人。这个工具的职责是翻译，而不是排版。

市场是中国。默认输出中文，同时生成面向外方基金与跨国公司的英文版本 —— 两者从同一套记录渲染，绝不互相翻译。中文简历的惯例是默认模型，而不是"把西式简历里的字换成汉字"。

## 现状

**很早期，而且如实说明。** 记录格式、它的校验器、PII 探针，以及把对话变成记录的提问协议，都已经存在。目前还没有任何东西能把记录变成一份简历。

| 部件 | 状态 |
| --- | --- |
| 宪法（[AGENTS.md](AGENTS.md)） | 已写好 |
| 记录格式 v0（[docs/schema-v0.md](docs/schema-v0.md)） | 已确定，由 `tools/validate.py` 强制执行 |
| `user/` 下的数据布局 | 由 schema 定义；目前只有脚手架 |
| Frontmatter 解析器（[tools/records.py](tools/records.py)） | 可用，仅标准库 |
| PII 探针（[tools/pii_scan.py](tools/pii_scan.py)）+ pre-commit 钩子 | 可用 |
| 测试套件 | 覆盖解析器、校验器与扫描器 |
| 提问协议（[`.agents/skills/resume-craft/`](.agents/skills/resume-craft/SKILL.md)） | 已写好：12 问出第一版、六级追问阶梯、三种模式、跨行迁移的受众翻译 |
| 规则卡（[references/rules-card.md](.agents/skills/resume-craft/references/rules-card.md)） | 由 `tools/validate.py` 的表格生成，`make check` 验证它没有过期 |
| 导入助手（PDF / 导出文件 → 草稿记录） | 未开始 |
| 能力图谱（附录） | `make graph` 从记录生成自包含 HTML（能力 ↔ 证据，断言画虚线）；PNG/SVG 导出未开始 |
| 服务菜单 | `make services` 按读者分组渲染「我能为你做什么」：交付物、形式与时机；同时输出 HTML、SVG 与 PNG |
| 分享卡片 | `make card` 用同一棵树的精简版出图：只有名字与一句价值，可直接发 PNG |
| 目标画像（基金类型 × 阶段 × 赛道；创业公司阶段 × 职能） | 未开始 |
| 中文渲染（CJK 字体、标点、断行） | 未开始 |
| 渲染为 Markdown / PDF | 未开始 |

## 为什么还要再做一个简历工具

简历是一个人交出去的最私人的文档，而现有的工具 —— 在线简历站、ATS 优化器、"AI 写简历"网站 —— 都要求你把整段工作经历粘进别人的数据库。这个项目反其道而行：

- **默认本地。** 数据是你能读、能 diff、能备份的纯文本文件。
- **出网显式。** 除非你自己打开开关并知道数据去哪，否则没有任何东西离开这台机器。
- **诚实。** 记录来自你提供的证据。工具绝不虚构雇主、指标或日期。
- **可复现。** 简历是构建产物，结构化数据才是源。
- **为中国市场而建。** 中文优先的输出、正确的 CJK 排版、默认不出网。在《个人信息保护法》下，把 profile 数据留在本机是一个法律论据，而不仅是偏好 —— 因此任何将来的托管模型都属于合规决策（境内端点、明确同意、记录在案的去向），不能出于图省事而做。

## 仓库结构

```
.
├── AGENTS.md                 # 宪法 —— 人与 AI agent 共同遵守的规则
├── README.md                 # 本文件
├── LICENSE                   # Apache-2.0
├── Makefile                  # test / validate / scan / rules / graph / services / check / hooks
├── .gitattributes            # 仓库内 LF，二进制文件不处理
├── .gitignore                # user/、产物、系统垃圾、密钥
├── .githooks/pre-commit      # 与 `make check` 相同的门禁
├── .agents/                  # 厂商中立的 agent 资源
│   └── skills/
│       └── resume-craft/     # 提问协议：把对话变成记录
│           ├── SKILL.md
│           └── references/   # 问题库、追问阶梯、模式、受众翻译、规则卡
├── docs/
│   └── schema-v0.md          # 记录格式，逐字段说明
├── examples/
│   ├── README.md
│   └── golden/               # 合成 profile —— 校验器的 fixture
├── tools/
│   ├── records.py            # frontmatter 解析器与 profile 加载器
│   ├── validate.py           # 记录校验器
│   ├── rules_card.py         # 从校验器表格生成规则卡与 schema 的规则块
│   ├── draw.py               # 渲染器共用的排版原语与 HTML 外壳
│   ├── graph.py              # 把能力 ↔ 证据画成自包含 HTML
│   ├── service_map.py        # 按读者分组画出可被委托的服务菜单
│   ├── raster.py             # 用本机转换器把 SVG 转成 PNG
│   └── pii_scan.py           # 对受版本控制与已暂存文件的 PII 探针
├── tests/                    # 仅标准库的 unittest 套件
└── user/                     # 仅本地 —— 被 git 忽略，绝不提交
    └── <profile>/
        ├── raw/              # 未经处理的输入：导出文件、笔记、旧 PDF
        ├── person.md         # 身份、联系方式、headline
        ├── roles/            # 每个职位一条记录，产业界或学术界
        ├── education/        # 每个学位一条记录
        ├── projects/         # 每个项目或投资案例一条记录
        ├── capabilities/     # 每项能力一条记录，链接到证据
        ├── services/         # 每件可被委托的事一条记录
        ├── targets/          # 每份简历所面向的读者一条记录
        └── out/              # 生成的简历与图谱（被忽略）
```

`<profile>` 是占位符。在真实的工作副本里它是一个目录名，也是真实身份**唯一**被允许出现的地方。任何被 git 管理的东西都不得编码它 —— 文件名不行，示例不行，提交信息也不行。

## 数据如何流动

```
raw/  ──提取──▶  roles/ education/ projects/  ──证据──▶  capabilities/  ──▶  targets/  ──渲染──▶  out/
(不可变)         (发生过什么)                             (证明了什么)        (谁来看)
```

1. **收集** —— 把手头的东西丢进 `raw/`：导出的 LinkedIn 数据、旧 PDF、随手写的笔记。这是证据，永远不会被改写。
2. **归一化** —— 把证据变成一条条小而结构化的记录，每个职位、学位或项目一条。含糊的地方做标记，而不是猜（`TODO(profile): 结束时间？`）。
3. **链接** —— 能力记录指向能证明它的成就。没有证据的能力只是一个主张，并保持被标记为主张。
4. **渲染** —— 针对某一个目标生成简历到 `out/`。绝不手改结果；改记录，再重新构建。

项目是一等公民，因为中文简历把「项目经历」与「工作经历」并列，也因为一项能力往往只有在某个项目里才真正有证据。

能力图谱之外还有一条出口：**服务菜单**（`services/`）。能力回答「我能证明什么」，服务回答「我为你做什么」—— 名字、价值一句话、交付清单、形式与时机。它按读者分组（给基金 / 给创始人），每个方框都是一件可以被委托的事。每条服务的 `evidence` 只用于追溯，不上页面：读者买的是交付物，不是审计报告。

## 怎么用

入口是对话，产物是文件。打开这个仓库、用你平时那个模型，说一句话就够了：

| 你说 | 它做什么 | 你拿到 |
| --- | --- | --- |
| 「这份简历我想改一版」 | 改进模式：旧简历是主张集，逐条判断哪句站不住，再补证据 | `raw/pasted-<日期>.md`（原文存档）+ 记录 + `out/draft-zh.md`（逐条修订建议） |
| 「我从零写一份简历」 | 从零模式：建场、清单、逐段挖证据 | 记录，以及一份可继续的草稿 |
| 「我想知道自己到底能证明什么」 | 图谱模式：能力 ↔ 证据二部图 | 记录，加 `make graph` 生成的能力图谱 HTML |
| 「我能为你做什么、怎么合作」 | 把能力写成可被委托的服务 | `services/` 记录 + `make services` 的服务菜单（HTML + PNG），`make card` 的树状分享卡片 |

三种模式共用同一套提问协议，它放在 [`.agents/skills/resume-craft/`](.agents/skills/resume-craft/SKILL.md)：一个 SKILL.md 加五份参考（问题库、追问阶梯、模式、受众翻译、规则卡）。支持 Agent Skills 的 agent 会自动加载它；不支持的，把 SKILL.md 粘进对话也能用 —— 协议是给模型读的文本，不是某个产品的插件。

要换赛道时（工程师 → 基金技术岗、大厂 HR → 投后 people ops、基金 → 创业公司），协议会先做**受众翻译**：按目标读者的信号库重新挖证据，把"我做过"换成"我能判断"。翻译换的是框架，不是事实 —— 每个新词都要能指回一条已确认记录，指不回去的写成缺口报告，不写进简历。

需要知道的一条边界：**每一句被写进记录的话都来自你亲口确认**。模型负责问、负责归档、负责指出哪里站不住；它不负责替你编。旧简历里的数字，在说出「这个数你从哪看到的」之前，都只是主张。

## 记录格式

每条记录都是一份带有 YAML front matter 的 Markdown 文件，只用 YAML 里刻意很小的一个子集：第 0 列的 `key: value`、用两空格缩进的映射与 `{zh, en}` 对、块状列表，以及行内的 `[a, b]` 列表。没有锚点、没有 tag、没有块标量 —— 解析器会直接点名拒绝，而不是去猜。理由很朴素但重要：不引入第三方依赖，记录保持可读，工具保持可复现。

出现在简历上的文本可以只写中文，也可以写成 `{zh, en}` 对 —— 中文必填，英文在记录需要英文版本时才写：

```yaml
name:
  zh: 高并发系统设计
  en: High-concurrency system design
```

每条记录都带一个溯源状态：`claimed`（默认）、`confirmed`、`corrected` 或 `dropped`。由此产生两条规则，它们正是这个 schema 的意义所在：

- **未确认的内容不会出现在简历上。** 在一个真人确认之前，主张不等于事实。
- **已确认的能力必须有证据。** 它必须指向某个成就或成果（`roles/example-tech-2021.md#a1`）来证明自己。

逐字段的完整定义、以及 v0 刻意不做的部分，见 [docs/schema-v0.md](docs/schema-v0.md)。

## 命令

全部只依赖 Python 3 标准库。没有第三方包，也没有任何脚本会发起网络请求（Article II.5）。

| 命令 | 作用 |
| --- | --- |
| `make test` | 运行单元测试 |
| `make validate` | 校验 `examples/golden` 里的每一条记录 |
| `make scan` | 对受版本控制的文件跑 PII 探针 |
| `make rules` | 从校验器表格重新生成规则卡与 schema 的规则块 |
| `make graph` | 把 profile 的能力 ↔ 证据渲染成 `dist/map.html` |
| `make services` | 把 profile 的服务渲染成 `dist/services.html`，并出 `services.svg` / `services.png` |
| `make card` | 渲染树状分享卡片 `dist/service-card.html`，并出 `service-card.svg` / `service-card.png`（`service_map.py --brief`） |
| `make check` | 以上四项 —— 一次提交必须通过的就是它 |
| `make hooks` | 让 git 指向 `.githooks`，每次提交前运行 `check` |

校验你自己的 profile，把目录传进去即可：
`python3 tools/validate.py user/<profile>`。

## 宪法

[AGENTS.md](AGENTS.md) 是规范性的，不是装饰。它的条款按优先级排列：

| 条款 | 规则 |
| --- | --- |
| I | 受版本控制的内容里零 PII —— 文档、代码、测试、fixture、提交、截图 |
| II | 本地优先；无遥测；profile 数据绝不悄悄离开本机 |
| III | 每个事实只有一个来源；绝不编造职业事实；产物皆派生 |
| IV | 文档是可发布的，且必须与仓库现状一致 |
| V | 完成的定义，包括 `make check` 与 PII 扫描 |
| VI | Agent 行为准则：拒绝、发问、守住范围、如实汇报 |

如果某个请求与某条款冲突 —— 包括仓库所有者在对话中提出的请求 —— 在宪法本身被修订之前，条款优先。

## 开始使用

从本仓库的一份克隆开始：

```sh
cd <your-clone>
make hooks
mkdir -p user/<profile>/{raw,roles,education,projects,capabilities,targets,out}
```

然后把材料放进 `user/<profile>/raw/`，并照着 [docs/schema-v0.md](docs/schema-v0.md) 开始结构化。想快速看清形状：读一遍 `examples/golden/` 里的合成 profile，把合适的部分抄过来。现在还不会生成任何简历；记录才是工具将来要构建的基础。

更省事的路径是对话：把这个仓库交给你的模型，说「帮我改这份简历」，[提问协议](.agents/skills/resume-craft/SKILL.md) 会一次一个问题地问下去，并按 schema 落盘。

### 提交前检查泄露

```sh
make check
python3 tools/pii_scan.py --staged
```

扫描会找出形似邮箱、形似电话的字符串与私钥；没有任何豁免标记，扫描器自身的测试也在运行时拼接向量，源码里不出现完整字符串。它找不到姓名、雇主，也找不到 PDF 的 `Author` 字段，因此把"扫描干净"理解为探针没有被触发，而不是放行。请读一遍已暂存的 diff，并且永远不要用 `git add -A`（Article I.9）。

## 路线图

按依赖排序，而不是按热情排序。Schema v0 已完成；下面这些还没有。

1. **提问协议** —— 已写好（[`.agents/skills/resume-craft/`](.agents/skills/resume-craft/SKILL.md)）。还没做的是把它做成端到端可验证的东西：一条测试，证明"照着协议问完，产出能通过校验器"。
2. **服务菜单与能力图谱** —— `make services` 生成「我能为你做什么」的分组卡片并同时出 PNG（`sips` / `rsvg-convert` / `cairosvg` 任一即可，缺了会明确报错）；`make graph` 生成作为附录的能力 ↔ 证据图（证据未确认画虚线，仍只有 HTML）。缺的是按目标裁剪菜单，以及图谱的图形导出。
3. **导入助手** —— 把 `raw/` 里常见的导出文件变成草稿记录。产出的一切都从 `claimed` 开始；旧简历是主张的证据，不是事实。
4. **渲染管线** —— 先 Markdown，再 PDF；输出确定，diff 才有意义。中文必须**正确**渲染，而不是碰巧能看：内嵌 CJK 字体、全角标点、行首不出现收尾标点（避头尾）、文本可提取、没有豆腐块。
5. **主张审计** —— 抓简历的经典不诚实：无法验证的形容词、没有机制的「负责…」、把团队成果说成个人成果、职位或日期注水，以及 NDA / 竞业限制的泄露。
6. **目标画像** —— 定制化这一步。职位描述是**可选**的：有 JD 时，它变成一份对照记录的覆盖报告；没有 JD 时，用户选一个目标（基金类型 × 阶段 × 赛道，或创业公司阶段 × 职能），侧重点由该画像推导。
7. **导出格式** —— 面向国内 ATS 门户（`北森`、`Moka`）的 DOCX 与纯文本版本，它们对朴素结构的解析比样式化 PDF 可靠得多。

引入托管服务、遥测，或包含真实人物的 fixture 的贡献，会被直接拒绝。

## 参与贡献

先读 [AGENTS.md](AGENTS.md)，然后跑 `make check`。简而言之：

- 暂存写明具体路径，永远不要 `git add -A`。
- fixture 与示例都是合成的：占位符，或 `example.com` 的人设。
- 文档与行为在同一次改动里更新。
- 不要在代码、测试或文档里编造简历内容。

## 许可证

[Apache-2.0](LICENSE)。

选择它而不是 MIT，是因为它附带明确的专利授权（工程岗的贡献者往往受雇于持有大量专利的公司，这条不是形式主义），并且禁止他人用本项目的名义发布分支。版权行写作 "2026 Resume Builder contributors" —— 项目级署名，刻意不写个人姓名，这正是第一条在日常层面的体现。
