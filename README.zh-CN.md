<p align="center">
  <img src="assets/banner-zh.jpg" alt="MOONSHOT：登月式改进，1000 倍提速" width="100%">
</p>

<p align="center"><a href="README.md">English</a> · <b>简体中文</b></p>

<p align="center">
  <b>给 coding agent 下"登月"目标，同时让它报出的每一个数字都有证据。</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Claude%20Code-skill-d97757" alt="Claude Code skill">
  <img src="https://img.shields.io/badge/python-3.9%2B%20·%20无依赖-3776ab" alt="Python 3.9+，无依赖">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-555" alt="MIT"></a>
</p>

## 起因

一切从四句话的 prompt 开始。它改编自土豆姐 lauren（@poteto）的[一条帖子](https://x.com/poteto/status/2126754224843473374)，那条帖子的开头是"你的提示词应该带点妄想"：

> 使项目的速度提升 1000 倍。<br>
> 在不破坏任何功能的前提下，删除一半的代码库。<br>
> 将我们修复过的每一个 bug 都变成一个属性测试。<br>
> 找出所有隐含不变量，形式化地证明它们或找到反例。

这些目标故意定得做不到，用意是逼 agent 放弃小修小补，从结构上重新思考。

但做不到的目标也会诱使 agent 凑数：删掉测试来"瘦身"，改基准来"提速"，把没证明的说成已证明。**moonshot 保留这份野心，同时要求每项成果都拿出证据。** 只快了 3 倍就报 3 倍，判定不了就写"无法确定"。

## 四个目标

| 目标 | agent 怎么做 | 什么才算数 |
|---|---|---|
| **① 提速** | profile 找热点，先按 Amdahl 定律算出上限。先在原语言里改算法，再把原生（Rust）快速通道作为备选方案报价，由你批准 | 回放一致，且基准结果超出噪声带 |
| **② 瘦身** | 清理死代码、重复实现、自造的轮子、过度抽象 | 测试全过，改写过的函数回放一致。删功能只列清单，由人决定 |
| **③ bug → 属性测试** | 翻 git 历史，把每个修过的 bug 推广成一条普遍规律 | 撤掉当年的修复后，测试必须失败 |
| **④ 不变量** | 把注释和断言里的"总是 / 绝不"写成可判定的陈述 | 类型保证、形式化证明或反例。只有测试支持的，标"未证明" |

多个目标一起做时，顺序固定为 ③ → ④ → ① → ②：先建安全网，再动刀。

## 证据机制

四个目标共用同一套流程，每个改动都要走完一圈：

```mermaid
flowchart LR
    A[冻结基线] --> B[改一步]
    B --> C{差分回放<br>行为没变？}
    C -- 不一致 --> R[回滚]
    C -- 一致 --> D{A/A 基准<br>超出噪声带？}
    D -- 变慢或输出不同 --> R
    D -- 无法确定 --> N[不计入成果：<br>回滚，补丁存档]
    D -- 变快 --> K[保留<br>一步一提交]
```

- **冻结基线。** 动手前留一份不动的原版。回放时它是标准答案，测速时它是对照组。
- **差分回放。** 改写函数前先收集用例，答案一律由原版运行得出：真实负载下录制的调用、边界输入（NaN、-0.0、空值、非 ASCII）、由录制用例变异出的输入，以及新实现写完之后才生成的随机输入。
- **留出用例。** 每第 5 条录制用例不给写代码的一方看。失败时只报第几条不一致，不显示数值，避免泄露答案。
- **A/A 基准。** 原版对自己的波动就是噪声带。新版的变化整体落在噪声带之外，才算变快或变慢。
- **单步可逆。** 一个改动一个提交。同一处最多试 3 次，连续两次判"无法确定"就停手汇报。
- **先看再写。** 做任何提速之前，agent 先把热点代码和项目主干对比，搜索它的 PR，再找项目自带的原生路径。已经合并的修复会作为"升级"来报告，不算自己的成果。

## A/A 基准脚本

[`scripts/bench.py`](scripts/bench.py) 只用 Python 标准库。它每轮跑三次：基线、基线再跑一次、新版，顺序轮换，让漂移均摊到三方。输出为英文：

```console
$ python3 scripts/bench.py --base 'sleep 0.2' --new 'sleep 0.05'
baseline 0.217s -> new 0.068s, 3.18x (paired median of 5 rounds)
noise band ±4.4% (baseline vs itself), new version change -69.7% to -68.2%
machine: Darwin arm64, 10 cores, 2026-12-08
output: identical
verdict: faster
```

| 判定 | 含义 | 退出码 |
|---|---|---|
| `faster` | 新版的变化整体快于噪声带 | 0 |
| `noise` | 没有超出噪声带，无法确定 | 0 |
| `slower` | 新版的变化整体慢于噪声带 | 1 |
| `output_mismatch` | 基线自己每次输出一致，而新版输出不同 | 2 |

这个脚本脱离 skill 也能单独使用。

## 成绩卡

提速任务收尾时，skill 会生成一张可以直接发出去的卡片：

![成绩卡：PyYAML 6.0.4，1.26 倍提速](case-studies/pyyaml/card-zh.svg)

[`scripts/card.py`](scripts/card.py) 只从保存下来的工具输出里读数字：基准、回放检查、测试运行。卡片上没有一个数字是手填的。只有基准判 `faster`、回放用例全部一致、测试没有失败时，才会显示大数字。否则卡片上写的是缺了什么：

![成绩卡：networkx 完整工作负载，无法确定](case-studies/networkx/card-whole.svg)

```bash
python3 scripts/card.py --project 'my-lib 1.2' --bench bench.txt --replay replay.txt --tests tests.txt --change '改了 5 行 Python' --lang zh
```

在 macOS 上，`sips -s format png card.svg --out card.png` 可以把它转成 PNG。

## 安装

Moonshot 是一个标准的 [Agent Skills](https://agentskills.io) 文件夹：一个 `SKILL.md` 加几个 Python 脚本。支持这个格式的 agent 都能用。克隆到你的 agent 读取的目录：

| Agent | 命令 |
|---|---|
| Claude Code | `git clone https://github.com/sunsunosamu/moonshot ~/.claude/skills/moonshot` |
| Codex、DeepSeek Harness（dsh）、Cursor、GitHub Copilot、Gemini CLI、OpenCode，以及其他读取公共目录的 agent | `git clone https://github.com/sunsunosamu/moonshot ~/.agents/skills/moonshot` |

只给某个项目用的话，克隆到项目里的 `.claude/skills/moonshot` 或 `.agents/skills/moonshot`。同时用几个 agent 的话，克隆一次，再把另一个目录链接过去：`ln -s ~/.agents/skills/moonshot ~/.claude/skills/moonshot`。

新开一个会话，输入 `/moonshot`（agent 支持的话），或者直接说"让这个项目快很多""给代码库瘦身"。没有点名目标时，它会先评估四项的现状，等你选一个再动手。

2026-12-10 实测：Claude Code 和 Codex 能加载它并运行其中的脚本。其余 agent 是按各自的文档列出的，没有实际运行。

完整的规则在 [`SKILL.md`](SKILL.md) 里（英文），中文版在 [`SKILL.zh-CN.md`](SKILL.zh-CN.md)，各约 190 行，建议读一遍。

## 现状与路线图

实话实说：

- [x] 四个目标的执行方法，以及共用的证据机制
- [x] A/A 基准脚本，各种判定都已实测
- [x] 在真实项目上完整跑一遍，并公布结果：[python-tabulate](case-studies/tabulate/README.md)。只改 5 行 Python 快 1.46 倍，加上原生快速通道快 7.9 倍，两者的输出都逐字节一致
- [x] 在同一个项目上和 fast-anything 做第 0 轮对比，以及它让 skill 改了什么：[案例库方案和记分板](docs/corpus-plan.md)
- [x] 第 1 轮：两个广泛使用的库，各由一个全新的 agent 来跑，再由裁判复核。[PyYAML](case-studies/pyyaml/README.md) 约 1.26 倍，而它自带的 C 加载器在同一工作负载上快 5.3 倍；[networkx](case-studies/networkx/README.md) 改 5 行让 `nx.clustering` 比 3.7 发布版快 2.56 倍，而官方主干其实已经合并了同样的修复；完整工作负载的结果是"无法确定"
- [x] 成绩卡，只用保存下来的证据生成
- [ ] 录制与回放工具。Python 版已经做好，并在第 0 轮里当了裁判，但还没有发布到这里；JS/TS 和 Swift 版还没开始。在此之前由 agent 按 `SKILL.md` 里的做法现场编写记录器
- [ ] 让判定在繁忙的机器上更灵敏，前提是先测出它的误报率
- [ ] 在一个成熟的库上跑一轮原生档：这类库在同语言内的提速到 1.1 到 1.6 倍就到头了
- [ ] 案例库加入更多项目，skill 每次改动后全库重跑

欢迎提 issue 和 PR，尤其是在真实项目上的使用记录。

## 致谢

灵感来自土豆姐 [lauren](https://github.com/poteto)（X 上的 [@poteto](https://x.com/poteto)）。她在[那条帖子](https://x.com/poteto/status/2126754224843473374)里说提示词应该带点妄想，并列出了这个 skill 围绕的四个目标。她的原文是提速 100 倍，我们把它调到了 1000 倍。moonshot 想做的，是保留这份野心，再补上能支撑它的证据。

证据机制借鉴自 [fast-anything](https://github.com/EL4CTEO/fast-anything)：录制真实调用再回放、留出用例、A/A 噪声对照、跳过占比不到 2% 的函数，这些做法都来自它。做原生档时，装了 fast-anything 的话 moonshot 就用它的流程，再加上自己的验收检查。

由 [sunsunosamu](https://github.com/sunsunosamu) 与 Claude 合作完成。

## 许可证

[MIT](LICENSE)
