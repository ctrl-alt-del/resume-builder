# Schema v0 —— 记录格式

**性质：** 草案，版本 0。预计会有破坏性变更；对 `tools/validate.py` 的任何改动，都在同一次提交中更新本文件。

一个 profile 就是一个装着若干小 Markdown 文件的目录。每个文件是一条"事实形状"的记录：一个人、一个职位、一个学位、一个项目、一项能力、一个目标读者。frontmatter 承载机器可读的字段；正文只写给人看的笔记，永远不会被解析。

这套设计直接来自宪法：每个事实只有一个来源（Article III）、文件名用 ASCII 而内容是中文（III.5）、任何事实在被确认之前都不渲染（III.3）。

## 为什么用文件

数据库更好查询，但更难真正拥有。文件可以用任意编辑器打开、可以在 review 里 diff、可以在工具出错时手工修、可以通过复制文件夹来备份。代价是结构必须由校验器强制，而不是由 schema 引擎强制 —— 这正是 `tools/validate.py` 的职责。

## 目录结构

```
<profile>/
  raw/                     # 未经处理的证据，只追加
  person.md
  roles/       <slug>.md
  education/   <slug>.md
  projects/    <slug>.md
  capabilities/<slug>.md
  services/    <slug>.md
  targets/     <slug>.md
  out/                     # 被忽略
```

`<slug>` 是小写 ASCII kebab-case：`roles/example-tech-2021.md`、`capabilities/high-concurrency.md`。slug 是证据链接指向的稳定键，因此改一个名字，就要同步更新所有引用它的记录。

## Frontmatter 子集

解析器（`tools/records.py`）只支持刻意很小的一个 YAML 子集。子集之外的内容是校验错误，而不是被悄悄误读。

支持：

- 行首的 `key: value`；
- 用两空格缩进的嵌套映射与双语对，最多三层（一条记录、一个像 `contact` 这样的映射、以及它内部的 `{zh, en}` 对）；
- 块状列表（`  - item`），元素是标量或单层映射；
- 行内列表（`[a, b]`）—— 内部不能再嵌套；
- 单引号或双引号包裹的标量；以 `#` 开头的注释。

刻意不支持：制表符、锚点与别名、多行块标量（`|`、`>`）、四层及以上的嵌套、多文档，以及任何会让记录对扫读的人变得含糊的写法。长段落文字放正文里，那里是自由格式。

## 双语字段

会出现在简历上的文本可以只写一个中文字符串，也可以写成 `{zh, en}` 对。中文必填；英文只在记录需要一个英文版本时才写 —— 只有中文目标时，不要为了让字段"看起来完整"去编一句英文，那正好是这一条要防的编造。

```yaml
title:
  zh: 高级后端工程师
  en: Senior Backend Engineer
```

**不要写成内联映射**（`title: {zh: ..., en: ...}`）。这种写法会被解析成一个普通字符串，于是简历上真的出现 `{zh: ...}` 这几个字。校验器会把这种字符串当错误拦下来。

`en` 的值在入库时起草一次，并在同一次对话中由所有者确认 —— 绝不在渲染时机器翻译。非散文类字段只保留单值：日期（`2021-03`）、法律主体形式的机构名、产品与技术名称、枚举值。

## 溯源

每条记录、以及记录里的每一项成就或成果，都带一个 `status`：

| status | 含义 | 是否渲染 |
| --- | --- | --- |
| `claimed`（默认） | 所有者说过，但尚未核对 | 否 |
| `confirmed` | 所有者已核对措辞、数字与职责范围 | 是 |
| `corrected` | 修正后确认；`note` 说明改了什么 | 是 |
| `dropped` | 撤回 —— 有误、涉及隐私，或无法证明 | 否 |

两条规则让它不只是记账：

1. **未确认的内容不会渲染。** 用 `claimed` 记录拼出来的简历，恰好就是 Article III.3 明令禁止的"看起来很可信"的虚构。
2. **已确认的能力必须有证据。** `evidence` 指向某个职位、项目或成果，这是"能力"与"吹牛"之间的分界线。没有证据的能力可以作为 `claimed` 存在 —— 这是诚实的 —— 但不能被确认。

`TODO(profile): ...` 标记所有者尚未填补的空洞。含该标记的记录可以是 `claimed`；把它确认掉是校验错误，因为空洞还在。

## 各类记录

### person —— `person.md`

唯一允许保存联系方式的记录。

```yaml
kind: person
locale: zh-CN
name:
  zh: 张三
  en: Zhang San
headline:
  zh: 后端工程师，专注高并发交易系统与稳定性
  en: Backend engineer focused on high-concurrency trading systems and reliability
contact:
  email: zhang.san@example.com
  phone: "+86 000 0000 0000"
  city:
    zh: 上海
    en: Shanghai
status: confirmed
```

必填：`name`、`headline`。`contact` 可选、可以为空 —— 简历不一定需要电话号码，而一个假号码比没有更糟。

### role —— `roles/<org>-<start>.md`

```yaml
kind: role
org:
  zh: 示例科技
  en: Example Technology
title:
  zh: 高级后端工程师
  en: Senior Backend Engineer
employment: industry        # industry | academia
start: 2021-03
end: 2023-06               # 或 "present"
achievements:
  - id: a1
    zh: 把撮合引擎的 p99 延迟从 800ms 降到 120ms
    en: Reduced matching-engine p99 latency from 800ms to 120ms
    metric: p99 800ms → 120ms
    evidence: raw/2023-review.pdf
    status: confirmed
  - id: a2
    zh: 主导支付网关重构，覆盖 12 个下游系统
    en: Led a payment-gateway rewrite spanning 12 downstream systems
    status: claimed
status: confirmed
```

必填：`org`、`title`、`start`、`employment`。除非该职位是当前的（`present`），否则 `end` 必填。每项成就在文件内需要唯一的 `id` —— 这个 id 就是其他记录链接过去的锚点（`roles/example-tech-2021.md#a1`）。

`employment: academia` 不是次一等的类别。博士后、研究员与教职都是职位；把它们藏起来是渲染时的取舍，不是数据层面的取舍。

### project —— `projects/<slug>.md`

项目经历、投资案例，或任何不是一份工作的成果。之所以与 role 分开，是因为中文简历单独列这一块，因为它常常比雇主活得更久，也因为它经常是某项能力唯一的真实证据。

```yaml
kind: project
name:
  zh: 支付网关重构
  en: Payment gateway rewrite
role:
  zh: 技术负责人
  en: Tech lead
start: 2022-01
end: 2022-08
outcomes:
  - id: o1
    zh: 上线后资损事故从每月 2 起降到 0
    en: Cut money-loss incidents from two per month to zero
    status: claimed
status: claimed
```

字段与 `role` 对应：`name`、`role`、`start`、`end`、`outcomes`（形状同 `achievements`）。

### education —— `education/<school>-<start>.md`

```yaml
kind: education
school:
  zh: 示例大学
  en: Example University
degree:
  zh: 工学硕士
  en: M.Eng.
field:
  zh: 计算机科学与技术
  en: Computer Science
tier: '985'                # 可选，见下文
start: 2014-09
end: 2017-06
status: confirmed
```

`tier` 可选，存在的理由是中国简历的筛选方式：`c9`、`985`、`211`、`double-first-class`、`overseas`、`other`。它是本人声明的提示，永远不会被渲染成炫耀，也绝不能被推断 —— 所有者不说，就留空。

`tier: '985'` 之所以加引号，是因为不加引号的 `985` 会被解析成数字，而数字不是层级名。

### capability —— `capabilities/<slug>.md`

```yaml
kind: capability
name:
  zh: 高并发系统设计
  en: High-concurrency system design
evidence:
  - roles/example-tech-2021.md#a1
  - projects/payment-gateway.md#o1
audience_fit: [fund:hard-tech, startup:seed-infra]
status: confirmed
```

必填：`name`。`evidence` 是 `<路径>#<id>` 引用的列表，相对 profile 根目录解析；`audience_fit` 是 `axis:value` 形式的列表，axis 为 `fund` 或 `startup`。`audience_fit` 目前没有消费方，写错只是警告 —— 不要为了它改内容。（服务的 `audience` 不同：它是必填的，且决定卡片出现在哪一份菜单里。）

没有证据的能力是一种关于自我的主张，能力图谱会把它画成主张。见下文"为什么图谱同时也是 lint"。

### service —— `services/<slug>.md`

一件这个人可以被委托去做的事。能力回答「我能证明什么」，服务回答「我为你做什么、交付什么、什么时候买」。渲染出来就是一张服务菜单：按读者分组，每个方框一件可被委托的事。

```yaml
kind: service
name:
  zh: 技术尽调预演
  en: Technical diligence rehearsal
audience: [fund]                     # fund | startup
timing: 投前 4–6 周，Pre-B / B 轮，跨境或战略投资
outcome:
  zh: 把最后一刻才炸出来的技术事项，提前变成一张带优先级与估值影响的清单。
deliverables:
  - 风险清单：代码与 IP 归属、第三方依赖与许可证、架构扩展性
  - 每项对交易节奏与估值的影响，以及是否值得写进 SPA
form: 专题评估 + 问答陪跑
evidence:
  - roles/example-university-2017.md#a1
status: claimed
```

必填：`name`、`audience`、`outcome`、`deliverables`。`audience` 是 `fund` / `startup` 的非空子集 —— 一张卡片只会出现在写给对应读者的菜单里，两个读者看到的不是同一份东西。`deliverables` 是读者真正拿到的东西，不是能力描述；如果写不出交付物，说明这还是一条能力，不是服务。`timing` 是"什么时候买"，`form` 是"怎么交付"。`evidence` 与 capability 同格式，只用于追溯与校验：卡片上**不显示**它属于哪条记录、也不显示凭据条数 —— 读者买的是交付物，不是审计报告。查证时回到记录里看锚点。

`status: claimed` 的服务照常渲染：菜单是邀请，不是对过去工作的断言 —— 它由简历推断而来，需要本人确认，页面页脚也这么写。渲染命令见 README 的 `make services`（HTML + SVG + PNG）。

可选的 `rank` 是 1–20 的整数，决定菜单与分享卡片里的先后顺序（1 最先）；没有 `rank` 的记录排在后面，彼此保持文件顺序。它只影响顺序，不影响事实。

同一批记录还渲染一张**分享卡片**（`make card`，即 `service_map.py --brief`）：同一棵树，但每个方框只留名字与一句价值，不带 `deliverables`、`form`、`timing` —— 那是发图片用的；卡片上的字段少了，记录里的内容并没有少。

### target —— `targets/<slug>.md`

一份简历所面向的读者。目标模式是默认路径；职位描述只是可选的外挂，不是必需品。

```yaml
kind: target
name:
  zh: AI 赛道人民币基金
  en: RMB fund, AI sector
axis: fund                 # fund | startup
sector: ai
stage: seed                # angel | seed | pre-a | a | b | c | na
language: zh               # zh | en —— 默认渲染语言
status: confirmed
```

`axis: fund` 意味着读者是配置资金的人：先讲投资论点、项目与回报。`axis: startup` 意味着读者在为一个早期团队招人：先讲承担责任的范围、做过什么。两者不可互换，一份试图同时服务两者的简历，谁也服务不好。

## 校验规则

`tools/validate.py` 是规则的唯一来源。下面这段内容由它生成（`make rules`），`make check` 验证它没有过期 —— 文档、技能卡与代码不会再各说各话。

<!-- rules:begin -->
本表由 `tools/validate.py` 生成，`make check` 验证它没有过期。规则的唯一来源是代码。

### 允许的取值

| 字段 | 允许的值 |
| --- | --- |
| status | `claimed` · `confirmed` · `corrected` · `dropped`（默认 `claimed`） |
| employment | `industry` · `academia` |
| axis | `fund` · `startup` |
| stage | `angel` · `seed` · `pre-a` · `a` · `b` · `c` · `na` |
| language | `zh` · `en` |
| tier（可选） | `c9` · `985` · `211` · `double-first-class` · `overseas` · `other` |

### 每种记录

| kind | 位置 | 必填 | 文本，可只写中文或写成 `{zh, en}` 对 | 其他字段 |
| --- | --- | --- | --- | --- |
| `person` | `person.md` | `name`、`headline` | `name`、`headline` | `contact`、`locale` |
| `role` | `roles/<slug>.md` | `org`、`title`、`start`、`end`、`employment` | `org`、`title` | `achievements` |
| `education` | `education/<slug>.md` | `school`、`degree`、`field`、`start`、`end` | `school`、`degree`、`field` | `gpa`、`tier` |
| `project` | `projects/<slug>.md` | `name`、`role`、`start`、`end` | `name`、`role` | `outcomes` |
| `capability` | `capabilities/<slug>.md` | `name` | `name` | `audience_fit`、`evidence` |
| `service` | `services/<slug>.md` | `name`、`audience`、`outcome`、`deliverables` | `name`、`outcome`、`timing`、`form` | `evidence`、`rank` |
| `target` | `targets/<slug>.md` | `name`、`axis`、`stage`、`language` | `name` | `sector` |

所有记录都可以有 `kind`、`synthetic`、`status`、`note`、`source`。

### 两条硬规则

1. **未确认的内容不会渲染。** `claimed` 是默认值；只有 `confirmed` 或 `corrected` 出现在简历上。
2. **已确认的能力必须有 `evidence`。** 没有证据的能力只能是 `claimed`，图谱把它画成虚线。

### 格式

- 文件名是小写 ASCII kebab-case（`roles/example-tech-2021.md`）；中文内容写进记录内部。
- `evidence` 形如 `<路径>#<id>`，路径相对 profile 根目录；`id` 是小写 slug，同一文件内唯一。
- 日期是 `YYYY-MM`；`end: present` 只用于 role / project / education 的结束时间。
- `examples/` 下每条记录必须 `synthetic: true`；`user/` 下禁止。
- `audience_fit` 形如 `<fund|startup>:<slug>`；写错只是警告，不阻断。
<!-- rules:end -->

## v0 刻意不做的部分

- 渲染。Markdown 进、Markdown 转 PDF 出是后续的事，这里不假设渲染器已经存在。
- 变体。变体是把这些记录投影到某个 target 上；它不是新的记录类型，而存储渲染后的变体会重新制造漂移问题。
- 空窗期。`start`/`end` 足够在渲染器需要的那天算出空窗期。
- 投递日志。它属于 profile 旁边，而不是 profile 里面。
- 任何与网络沾边的东西。Article II.5。

## 为什么图谱同时也是 lint

能力图谱是一张二分图：一边是能力，一边是证据，只有证据存在时才有一条边。这意味着用户发给招聘方看的那张图，与校验器检查的是同一份断言。一条孤儿能力在图上就显示为孤儿 —— 不需要专门的审计流程，也不需要一份可能与数据漂移的独立报告。
