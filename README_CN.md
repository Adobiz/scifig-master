<div align="center">

# SciFig-Master

**面向 AI Agent 的投稿级科研绘图框架**

*AI 四阶段确定性状态机 Skill · 物理毫米 SVG/Matplotlib 工具链 · 可积累复用的审美主题包*

[![License: MIT](https://img.shields.io/badge/License-MIT-2563EB.svg?style=flat-square)](LICENSE)
[![CI](https://img.shields.io/github/actions/workflow/status/Adobiz/scifig-master/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/Adobiz/scifig-master/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Agent Skills](https://img.shields.io/badge/Agent_Skill-Claude_Code_%7C_Antigravity_%7C_Cursor_%7C_Codex-0D9488.svg?style=flat-square)](skills/scifig-master/SKILL.md)
[![Journal Presets](https://img.shields.io/badge/Presets-Nature_%7C_IEEE_%7C_Custom-7C3AED.svg?style=flat-square)](skills/scifig-master/presets)
[![CVD Safe](https://img.shields.io/badge/Accessibility-CVD_Audited_(CIE_Lab)-16A34A.svg?style=flat-square)](skills/scifig-master/scripts/scifig_core/tokens.py)

[**English**](README.md) · [**简体中文**](README_CN.md)

[核心优势](#-为什么选择-scifig-master) · [效果展示](#-效果画廊) · [四阶段架构](#-四阶段确定性流水线) · [审美主题包](#-审美主题包与视觉基因复用) · [快速开始](#-快速开始) · [CLI 命令](#-cli-命令速查)

<br/>

<img src="docs/assets/showcase_academic_pastel_clean.png" alt="SciFig-Master Academic Pastel Clean 主题效果展示" width="96%" />

<sub><i>基于内置 <code>academic_pastel_clean</code> 主题包按 IEEE 双栏原生宽度（181.9 mm，1:1 pt）确定性渲染：保留可编辑 SVG 文本、STIX 矢量公式、半小提琴雨云图组件，并通过 0-error 期刊硬质检。</i></sub>

</div>

---

## ✨ 为什么选择 SciFig-Master？

受 `ppt-master` 架构范式启发，**SciFig-Master** 将 **AI 语义规划** 与 **本地确定性物理毫米渲染 + 期刊硬质检** 彻底解耦——审稿人要求补数据重画时只需重跑脚本，同时导出的 SVG/PDF 在 Adobe Illustrator / Inkscape 中完全可编辑。

| 科研绘图常见痛点 | 普通 Matplotlib / AI 单脚本 | 通用 AI 生图（位图） | **SciFig-Master** |
|---|---|---|---|
| **期刊物理栏宽** | 随意设 `figsize` 进 LaTeX 缩放，字号失控 | 分辨率/比例随机、文字发糊 | 严格 **物理毫米画布**（Nature 89/120/183 mm，IEEE 88.9/181.9 mm），`1 user unit = 1 pt` |
| **多子图坐标轴对齐** | 刻度位数不同导致轴框参差不齐 | 刻度与数据容易幻觉失真 | **两阶段 `axes_bbox` 同步**，跨面板轴框对齐漂移 **≤ 0.05 pt** |
| **可编辑排版与公式** | 字体转曲难改或 CairoSVG 多 `<tspan>` 重叠 | 位图文字无法二次修改 | 保留可编辑 `<text>`（`svg.fonttype='none'`）+ **STIX 矢量公式引擎**（`mathtex.py`） |
| **整篇论文统一审美** | 每张图配色、圆角、留白各自漂移 | 每次抽卡风格不一致 | **审美主题包**（`theme.json` + `style_dna.md`）+ 论文级 **`paper_style.yaml`** 锁色 |
| **投稿前质量门控** | 靠肉眼检查，易漏字号过小或色盲冲突 | 无法校验物理规范 | 内置 **期刊硬质检器**（字号/线宽/唯一 ID/色盲 Lab ΔE）+ **300 DPI 视觉自检** |

---

## 🖼️ 效果画廊

以下示例均由 [`examples/`](examples/) 中的合成数据脚本一键生成，全部通过 **0 error 硬质检**与 `pytest` 自动化测试：

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/fig1_multipanel_nature.png" alt="Nature 四面板统计图" />
      <br/><sub><b>示例 01 · Nature 双栏四面板统计图</b><br/>两阶段 <code>axes_bbox</code> 精确对齐（漂移 ≤ 0.05 pt）+ 共享图例 + 显著性括号</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/fig2_microscopy_roi_nature.png" alt="显微影像比例尺与 ROI 放大" />
      <br/><sub><b>示例 02 · 显微影像比例尺与 ROI 拼版</b><br/>声明式物理 µm 比例尺 + 自动裁切 ROI 局部放大 + 跨面板引线</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/fig3_timeseries_ci_ieee.png" alt="IEEE 时序置信带" />
      <br/><sub><b>示例 03 · IEEE 双栏时序置信带对比</b><br/>181.9 mm 原生宽度，Okabe-Ito 色盲安全置信带与统计标注</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/showcase_nature_minimal.png" alt="一键切换 Nature Minimal 主题" />
      <br/><sub><b>示例 04 · 一键换肤（<code>--theme nature_minimal</code>）</b><br/>同一份脚本从 <code>academic_pastel_clean</code> 无缝切换为纯白极简 Nature 风格</sub>
    </td>
  </tr>
</table>

---

## 🏗️ 四阶段确定性流水线

SciFig-Master 采用 **4 阶段 AI 状态机 Skill** 驱动 12 个确定性 Python 核心引擎（位于 `skills/scifig-master/scripts/scifig_core/`）：

```mermaid
flowchart LR
    U(["用户需求与原始实验数据"]) --> S1["Stage 1 · Planner<br/>figure_spec.yaml + 锁定主题包"]
    S1 --> S2["Stage 2 · Panel Builder<br/>物理毫米渲染 panel_*.svg + .meta.json"]
    S2 --> S3["Stage 3 · Compositor<br/>两阶段 axes_bbox 对齐 + &lt;defs&gt; 隔离"]
    S3 --> S4["Stage 4 · Linter &amp; Visual Critic<br/>期刊硬质检 + 300 DPI 读图复核"]
    S4 --> G{"0 Errors 且<br/>视觉无瑕疵?"}
    G -- "通过" --> OUT["矢量 PDF · 可编辑 SVG<br/>300/600 DPI PNG · 600 DPI TIFF"]
    G -. "回溯上游改代码（禁止手补终版 SVG）" .-> S2
```

### 核心引擎模块（`scifig_core/`）

| 模块 | 核心职责 |
|---|---|
| `tokens.py` | 加载 Nature / IEEE / 本地自定义期刊令牌、mm↔pt 物理换算与色盲（CVD）CIE Lab 评估 |
| `theme.py` | 管理**审美主题包**（`theme.json` + `style_dna.md`）、论文级 `paper_style.yaml` 实体锁色与预设升级 |
| `chrome.py` | 主题驱动共享 SVG 组件库：圆角卡片、页眉摘要胶囊、粉彩三段架构框、比例桑基流带、半小提琴雨云行、纯矢量无豆腐块图标 |
| `mathtex.py` | STIX LaTeX 无损矢量公式嵌入器（1:1 pt 裁剪、自动前缀隔离 ID，彻底绕开 CairoSVG `<tspan>` 居中缺陷） |
| `plot_runtime.py` & `primitives.py` | 物理毫米 Matplotlib 运行时（`svg.fonttype='none'`）、统计显著性括号、误差棒、置信带与抖动散点原语 |
| `image_panel.py` | 显微/SEM 影像面板引擎：物理比例尺、通道标签、ROI 自动裁切放大与跨面板引线 |
| `compose_svg.py` | 确定性多子图 SVG 拼版器，负责 `<defs>` ID 隔离与两阶段 `axes_bbox` 轴框对齐 |
| `fig_linter.py` & `export_fig.py` | 期刊合规硬质检器 + 一键导出矢量 PDF、300/600 DPI PNG 与 600 DPI LZW TIFF |
| `style_extract.py` & `benchmark_blind.py` | 参考图集统计风格提取器（绝不描图）+ 匿名 A/B 盲评对照生成器 |

---

## 🎨 审美主题包与视觉基因复用

想让整篇论文的 Fig. 1 到 Fig. 6 保持高度一致的顶刊视觉系统，或者把一次满意的画风永久积累下来给后续论文直接复用？

每个 **Theme Pack** 打包了三层同步资产：
1. **`theme.json`**：机器可读语义令牌（卡片底色/圆角、页眉条、摘要胶囊、粉彩阶段色系、色盲安全系列色与模态色）。
2. **`style_dna.md`**：人机共读的「审美基因卡」，沉淀构图原则、留白纪律、叠点放大策略与渲染避坑清单，跨对话零漂移。
3. **`paper_style.yaml`** *(按论文配置)*：整篇论文级实体锁色（如全篇固定 `Ours`、`Full`、`Text`、`Audio`、`Vision` 的颜色与标记形状）。

```bash
# 1. 查看已积累的主题包（内置 academic_pastel_clean 与 nature_minimal）
./scifig theme list
./scifig theme show academic_pastel_clean

# 2. 为新论文初始化一份跨图实体锁色配置
./scifig theme init-paper my_paper_style.yaml --theme academic_pastel_clean --journal ieee

# 3. 从参考论文图提取统计色彩并沉淀为新的本地主题包
./scifig extract ./ref_figs -o ./ext_out --name my_lab_style --base-journal nature
./scifig theme create my_lab_style --from-preset ./ext_out/candidate_style.json
```

---

## 🚀 快速开始

### 1. 安装为跨平台 Agent Skill（支持 Claude Code / Antigravity / Cursor / Codex）

**通用生态 CLI（`skills.sh`，一键适配 30+ 主流 Agent）：**
```bash
npx skills add Adobiz/scifig-master
```

**Antigravity / 通用全局目录软链（`~/.agents/skills/`）：**
```bash
git clone https://github.com/Adobiz/scifig-master.git
ln -s "$(pwd)/scifig-master/skills/scifig-master" ~/.agents/skills/scifig-master
```

**Claude Code 插件市场安装：**
```text
/plugin marketplace add Adobiz/scifig-master
/plugin install scifig-master@scifig-master
```

### 2. 配置本地 Python 工具链

> **系统依赖提示**：CairoSVG 需要本机 Cairo 动态库（macOS 执行 `brew install cairo`；Ubuntu/Debian 执行 `sudo apt-get install libcairo2`）。

```bash
cd scifig-master
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
chmod +x scifig
```

*（也可用标准 venv：`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`）*

### 3. 运行示例与自动化测试

```bash
# 编译 3 套声明式多子图范例
./scifig build examples/01_multipanel_nature --debug-guides
./scifig build examples/02_microscopy_roi_nature
./scifig build examples/03_timeseries_ci_ieee

# 用同一脚本一键对比两套审美主题包
.venv/bin/python examples/04_theme_pack_showcase/build_showcase.py \
  --theme academic_pastel_clean \
  --paper-style examples/04_theme_pack_showcase/paper_style.example.yaml
.venv/bin/python examples/04_theme_pack_showcase/build_showcase.py --theme nature_minimal

# 运行全部自包含端到端测试
.venv/bin/pytest -v tests/test_pipeline.py
```

---

## 🧰 CLI 命令速查

| 命令 | 说明 |
|---|---|
| `./scifig init <name> [--journal nature\|ieee] [--width single\|double] [--theme ...]` | 初始化单图项目骨架、`figure_spec.yaml` 与 `spec_lock.md` |
| `./scifig build <project_dir> [--debug-guides] [--formats pdf,png300,png600,tiff600]` | 端到端两阶段对齐、SVG 拼版、硬质检与多格式出版导出 |
| `./scifig compose <figure_spec.yaml>` | 单独运行多子图拼版与 `axes_bbox` 对齐 |
| `./scifig lint <figure.svg> [--journal nature\|ieee]` | 按期刊规范硬质检物理尺寸、最小字号、线宽、唯一 ID 与色盲安全 |
| `./scifig export <figure.svg> [--formats pdf,png300,png600,tiff600]` | 将 SVG 导出为矢量 PDF 与 300/600 DPI 印刷位图 |
| `./scifig extract <参考图...> -o <输出目录> --name <预设名>` | 从参考图集提取调色板与排版统计特征并生成色盲色卡 |
| `./scifig register-preset <candidate_style.json> [--list]` | 将审核后的自定义期刊令牌注册至 `presets/local/` |
| `./scifig theme <list\|show\|create\|register\|init-paper>` | 查看、沉淀、注册审美主题包及初始化论文锁色文件 |
| `./scifig benchmark <project_dir> -o <输出目录>` | 生成基线 Matplotlib 与 SciFig-Master 匿名 A/B 盲评套件 |

---

## 🛡️ 学术规范与开源协议

- **严守版权边界**：`style_extract.py` 仅计算聚合统计参数（CIE Lab 聚类主色、字号/线宽分位数、留白率），绝不描摹、复制或导出已发表论文的图形原件。
- **100% 数据忠实与可复现**：所有误差棒、置信带、核密度雨云与桑基流宽均直接绑定原始实验数组，改数据重跑即可一键复现。
- **MIT 协议开源**：欢迎提交新的期刊预设、审美主题包与图元组件，详见 [`CONTRIBUTING.md`](CONTRIBUTING.md) 与 [`LICENSE`](LICENSE)。
