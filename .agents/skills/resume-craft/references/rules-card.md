# 记录规则

> 生成文件，不要手改。`make rules` 从 `tools/validate.py` 的表格重新生成，`make check` 验证它没有过期。规则的唯一来源是代码，这份文件是它给模型看的形状。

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
