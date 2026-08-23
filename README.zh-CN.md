# 屎山指数 Skill（Shit Mountain Index）

给 AI agent 的娱乐化技术债评估技能：对任意 git 仓库跑 8 项语言无关指标，
输出一个 0–100 的**屎山指数（分越高越屎）**、一个武侠段位
（名门正派 → 东方不败）和一句判词，产物为中文 Markdown 报告 +
800×450 SVG 大字报分享卡片。

单文件 Python 3，仅用标准库，零依赖。

## 用法

```bash
python shitshan.py <仓库路径> [-o <输出目录>]
```

产物（写入 `<输出目录>`，默认为仓库根目录）：

- `shit-mountain-report.md` —— 完整中文报告
- `shit-mountain-card.svg` —— 中文大字报卡片，浏览器直接打开，可截图传播

非 git 目录、空仓库、无提交的仓库会友好报错并以非零退出码退出。
源码文件少于 10 个或提交少于 20 个的仓库照常评分，但报告和卡片会标注
"样本量不足，分数仅供娱乐"。

## 示例输出

```
屎山指数：67.5 / 100 —— 魔教长老
「维护此码者，须先自断一臂」
报告: /path/to/repo/shit-mountain-report.md
卡片: /path/to/repo/shit-mountain-card.svg
```

## 八项指标（等权重，各 12.5 分）

| # | 指标 | 原始值 | 0 分 | 满分 |
|---|---|---|---|---|
| 1 | 巨石文件 | >500 行的文件占比 | 0% | ≥ 30% |
| 2 | TODO 密度 | TODO/FIXME/HACK/XXX 每千行个数 | 0 | ≥ 10 |
| 3 | 祖传代码 | 抽样 blame 超过 3 年的行占比 | 0% | ≥ 50% |
| 4 | 提交信息质量 | 低信息提交占比（"fix"/"wip"/<10 字符…） | ≤ 5% | ≥ 60% |
| 5 | 炸弹提交 | 单次增删 >500 行的提交占比 | 0% | ≥ 30% |
| 6 | 测试配比（反向） | 测试行数 / 源码行数 | ≥ 40% | 0% |
| 7 | 僵尸文件 | 超过 1 年未改动的文件占比 | 0% | ≥ 40% |
| 8 | 重复代码 | ≥8 行重复块覆盖的行占比 | 0% | ≥ 20% |

完整定义、阈值理由、防作弊说明与已知局限见
[`references/metrics.md`](references/metrics.md)（英文）。阈值冻结在 v0.1，
保证不同项目、不同时间的分数可比。

## SVG 卡片中文字体风险提示

卡片使用字体栈 `"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif`。
在完全没有中文字体的机器上，卡片文字会变成方块。这是已接受的风险：
截图分享几乎总发生在有中文环境的机器上。

## 开发与测试

```bash
bash tests/make_fixture.sh   # 生成 干净 / 极屎 / 混合 三个 fixture 仓库
bash tests/run_tests.sh      # 区间断言 + 两极锚定 + 行为/性能断言
```

fixture 生成在 `tests/fixtures/`（已 gitignore）。测试锚定两极：
干净 fixture 必须 0–19 分（名门正派），极屎 fixture 必须 80–100
（东方不败），混合 fixture 只断言中段区间，不断言精确分数。

English version: [README.md](README.md)。
