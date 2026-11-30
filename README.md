# my-skills

我自己在用的 WorkBuddy / Claude Skills 合集。每个目录是一个独立技能，安装方式：整个文件夹丢进 `~/.workbuddy/skills/`（或项目的 `.workbuddy/skills/`），重启后即可通过 `/技能名` 调用。

## 技能列表

| 技能 | 说明 | 目录 |
| --- | --- | --- |
| `analog-electronics-lab-report` | 按学校模板生成《模拟电子技术》实验报告 Word 文档（珠海科技学院，电子信息工程学院） | [analog-electronics-lab-report](./analog-electronics-lab-report) |
| `cet4-translation-review` | 批改 CET-4 汉译英手写答卷，按官方 15 分制打分，产出可点击标注的交互式 HTML 报告，并给出「精确版」与「11 分档简单版」两套译文 | [cet4-translation-review](./cet4-translation-review) |
| `token-plan-image` | 用阿里云百炼 Token Plan 里的 `qwen-image-3.0-pro` 等模型生成 / 编辑图片 | [token-plan-image](./token-plan-image) |

## 目录约定

```
<skill-name>/
├── SKILL.md          # 技能说明与触发条件（必需）
├── scripts/          # 可执行脚本
├── references/       # 参考资料、规则、模板说明
└── assets/           # 图片、模板、示例数据
```

## 说明

- `analog-electronics-lab-report/assets/out/` 已剔除：那是生成出来的示例产物（约 2.3 MB），脚本会自己重新生成。
- 脚本依赖 Python 3，按各技能 `SKILL.md` 里的说明执行。
