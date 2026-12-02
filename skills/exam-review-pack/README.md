# exam-review-pack

> 把一学期没看的课件，压成"按小时数裁剪过"的复习包。
> 一个 [Agent Skill](https://docs.claude.com/en/docs/agents-and-tools/agent-skills)：`SKILL.md` + `references/` + `scripts/`，放进 skills 目录即生效，也可以直接 clone 到任何支持 SKILL.md 约定的 agent 里。

## 它解决什么

期末复习的真实瓶颈不是"没有资料"，而是：

| 问题 | 常见结果 | 这个 skill 的做法 |
|---|---|---|
| 资料太多，看不出重点 | 均匀总结，每句都一样重 | 两维度打分（重要性 I × 难度 D），A 级硬顶 12 个 |
| 不知道哪些可以不看 | 越看越多，越看越焦虑 | 强制输出**放弃清单**，写明"为什么不看也不亏" |
| 看了但记不住 | 反复默读，考场上写不出 | 每个 A 点必须有**记忆锚**（口诀/对比/推导/数字/图/场景）+ 回忆路径 |
| 时间不够还写 6 万字 | 读不完 = 白做 | 字数由小时数反算：`R = 1700 × T`，超了脚本报错 |
| 页码对不上，回不到课件 | 无法核对，只能信 AI | 页码用解析物理页序，HTML 里**点一下就跳 PDF 那一页** |
| 学的和考的不一致 | 背了不考的，漏了必考的 | 先读作业再打分，每题标来源，答案键不采信 |

## 输入 / 输出

**输入**（一句话即可）：

```
整理 材测 第4章 4h，重点看计算
我只有 3 小时，第3章怎么复习
把这门课整理一下，10 小时，12月20 考
```

缺小时数时它会**只问一句**，不会默认。

**输出**（一个目录，五个文件 + 一个能点的总索引）：

```
整理包\
├─ 00_总索引.html   ← 双击打开：A 卡 / B·C 行 / 公式 / 时间表 / 每题 全可点，页码跳 PDF
├─ 01_A级详解.md    ← 定义→理解链→公式→记忆锚→步骤→易错→自检（七栏）
├─ 02_BC级索引.md   ← B/C 每点一行 + 放弃清单 + 必看原图清单
├─ 03_计算专项.md   ← 公式表 + ≥3 题型 + 逐型易错 + 模板
├─ 04_时间表.md     ← 分钟级时间盒（合计 = T×60）+ 间隔重复 + 砍单顺序
├─ 05_自测题.md     ← 闭卷题面 + 文末答案解析（每题标来源）
└─ pack.json        ← 元数据，改 T 重跑即可
```

## 安装

**DeepSeek Harness / 同约定 agent**：把整个文件夹放到 skills 根目录，重启会话即可。

```bash
# 用户级（所有工作区可用）
git clone <this-repo> ~/.dsh/skills/exam-review-pack

# 项目级（跟着仓库走）
git clone <this-repo> <project>/.dsh/skills/exam-review-pack
```

Windows 下对应 `%USERPROFILE%\.dsh\skills\exam-review-pack\`。
没有 git 也行：下载 zip，解压到上述目录，确认层级是 `.../skills/exam-review-pack/SKILL.md`。

## 用法

1. 把课件/作业/考纲放进工作区，说一句"整理 <课> 第N章 <X>h"。
2. agent 会读 `SKILL.md`，按需读 `references/`，写五个 md 和 `pack.json`。
3. 收尾跑质量门（17 项）：

```bash
python scripts/build_pack.py --pack <整理包目录> --root <资料根目录>
```

`--root` 是 `pack.json` 里 `sources[].path` 的相对基准，缺省时脚本会向上找含 `.git` 或 `00_工作流` 的目录。

改完字数/结构后可随时重跑：`--time 6` 换小时数重算，`--check-only` 只体检不改文件。

## 质量门（0 失败才交）

A 占比 20–35% ｜ A ≤ 12 ｜ 每个 A 有卡、有页码 ｜ B·C 每点在索引里 ｜ 每题有来源 ｜ A 覆盖率 ≥80% ｜ 时间表合计 = T×60 ±5% ｜ 汉字 ≤ R×1.05 ｜ 有放弃清单 ｜ 纯图页已列 ｜ HTML 无断链。

## 仓库结构

```
exam-review-pack/
├─ SKILL.md                    # 入口：输入卡、硬规则、流水线、预算
├─ references/
│  ├─ output-contract.md       # 五件套逐栏模板 + pack.json 字段纪律
│  ├─ scoring.md               # 内置评分卡（工作区有自己的一律以工作区为准）
│  ├─ budget-and-schedule.md   # R = 1700×T 的推导、四档模板、砍单顺序
│  ├─ clickable-index.md       # 锚点规则、PDF/PPTX/4拼1 跳页口径
│  └─ extra-requests.md        # 14 种附加要求 → 具体改动
├─ scripts/
│  ├─ build_pack.py            # 索引生成 + TOC 注入 + 质量门
│  └─ testdata/pack/           # 8 点 / 2 h 回归样例（跑通它再改脚本）
└─ LICENSE
```

## 回归测试

```bash
python scripts/build_pack.py --pack scripts/testdata/pack --check-only
```

应输出 17 项全 ok、退出码 0。改了脚本先跑这个，再看真实章节。

## 边界（提前说清）

- **不替你看图**。`[Unreadable]` 纯图页只会进"必看原图清单"，图里的曲线/相图要你自己翻。
- **页码依赖解析质量**。扫描件必须 OCR 且带页锚点；页码口径错了整包作废。
- **分级是启发式**。靠"习题痕迹 + 结构位置 + 重复曝光"推断，仍需用历年题与老师口头强调校准——把校准写进工作区评分卡，后续章节自动生效。
- **不生成 PPT/Word**。需要 docx/pdf 时，交给 office 类 skill 转换。

## License

MIT
