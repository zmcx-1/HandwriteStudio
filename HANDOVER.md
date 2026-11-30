# 交接文档 · HandwriteStudio（手写模拟器 · 公式增强版）

> 写给接手的人：这份文档假设你要改代码、要发版、或者只是想知道为什么某处代码长得那么怪。
> 所有"坑"都是真踩过的，别凭直觉推翻。

---

## 1. 这个项目是什么

把「中文 + `$LaTeX公式$`」的纯文本渲染成**手写风格的笔记页图**（PNG，多页自动分页）。

- 汉字用手写字体逐字抖动（位置/角度/字号/墨色）
- 公式用自己写的小型 TeX 排版引擎真正**排**出来（分数、根号、上下标、∑/∫ 上下限、伸缩括号）
- 每行字的基线**坐在背景纸的横线上**（从背景图里检测出来的）

原点：原「手写模拟器 v2.2」只能一行一行摆字，遇到多层公式就废了。本项目沿用它的字体、背景纸和排版参数，补上了公式排版这一块。

代码量：核心约 2100 行 Python，无第三方依赖（除 Pillow / numpy）。

---

## 2. 素材版权（已决策：随仓库分发 + 声明）

| 素材 | 现状 | 权利归属 |
|---|---|---|
| `assets/fonts/` 4 个手写体（15.7 MB） | 李国夫手写体、青叶手写体、义启手写体、云烟体 | 第三方字体，归各自作者 / 字库厂商 |
| `assets/background/` 3 张纸（4.3 MB） | 背景1/2/3.jpg | 原「手写模拟器 v2.2」自带素材 |
| `assets/parameter/*.json` | 排版参数（纯数值） | 引用原程序默认值，已调整 |

**当前处置**（项目作者决定）：

- 作者不商用、不盈利，按个人学习交流用途公开
- 素材**随仓库分发**，但不在 MIT 许可范围内
- `LICENSE` 末尾写了「素材例外说明」，`THIRD-PARTY-NOTICES.md` 列了来源和归属
- README 里写明“本项目不商用不盈利，权利人如认为侵权请联系，会立即移除”

**这是一个务实的折中，不是法律上的免责。** 如果之后想商业化（卖软件、接单、上架应用商店），
必须先把素材换掉：

1. 字体换成明确开源许可的（霞鹜文楷 LXGW WenKai、马善政毛笔楷书等，注意字重要够）
2. 自己画 3 张横线纸（A4 300dpi，浅灰线），或直接用 `背景2` 那种纯白纸
3. 改 `asset_paths.py` 里的 `FONT_FILES` 就能换字体集

**接手人注意**：`.gitignore` 里默认**不**排除 `assets/`（已改为随仓库上传）。
如果你要改成“素材自备”模式，取消文件末尾那两行注释即可。

---

## 3. 架构总览

```
                    ┌─────────────────────────────────────┐
   xxx.txt  ──────► │ handwrite_gui.py  (tkinter 窗口)     │
   (UTF-8)          │ make.py           (命令行)           │
                    └──────────────┬──────────────────────┘
                                   │ text, params, seed
                                   ▼
                    ┌─────────────────────────────────────┐
                    │ render_page.py                       │
                    │  layout_document  断行 / 避头尾      │
                    │  render           坐纸线 / 抖动 / 分页│
                    │  detect_hlines    从背景图找横线      │
                    └──────────────┬──────────────────────┘
                                   │ 每个「行」= 一串 Item(Box)
                                   ▼
                    ┌─────────────────────────────────────┐
                    │ hwmath.py  ← 项目的核心              │
                    │  tokenize → Parser → 节点树          │
                    │  layout_node → Box（坐标全部 em 单位）│
                    │  draw_box → 往 PIL 图上画            │
                    └──────────────┬──────────────────────┘
                                   ▼
                          page_1.png, page_2.png ...
```

### 各文件职责

| 文件 | 行数 | 职责 |
|---|---|---|
| `hwmath.py` | ~880 | **迷你 TeX 引擎**。解析 `$...$`、算盒子、画到图上。改公式相关的一切都在这 |
| `render_page.py` | ~330 | 断行、分页、逐字抖动、找纸上的横线、保存 PNG |
| `handwrite_gui.py` | ~570 | tkinter 界面，后台线程渲染，预览 + 导出 |
| `make.py` | ~56 | 命令行入口 |
| `installer.py` | ~212 | 安装程序（复制文件 / 建快捷方式 / 写卸载注册表） |
| `make_docx.py` | ~91 | 把页图打包成 A4 满幅 Word |
| `asset_paths.py` | ~45 | 素材定位，带环境变量覆盖 |
| `build_release.ps1` | — | 一键打包 exe + 安装包 |
| `dev/` | — | 调试工具（字体扫描、符号对照、符号表生成），见 `dev/README.md` |
| `docs/` | — | 示例图 `images/`、符号对照表 `SYMBOLS.md` |

---

## 4. 核心概念：Box 坐标系

理解这个就理解了一半代码。

```python
Box(w, asc, desc, ops)
```

- `w`：宽度（em）
- `asc`：基线**以上**的高度（正数）
- `desc`：基线**以下**的深度（正数）
- `ops`：怎么画，三种 op

```python
("g", ch, gx, gy, gsize)   # 字形：字符 ch，在 (gx, gy)，字号 gsize
("l", [(x,y), ...], width)  # 笔画：折线（分数线、根号的勾、根号横线都是这个）
("b", sub_box, dx, dy)      # 嵌套：把子盒子平移后塞进来
```

**关键约定**（容易搞反，务必记住）：

- 坐标单位是 **em**，不是像素。画的时候统一乘 `size_px`
- **y 向下为正**：`draw_box` 里 `py = y + gy * size_px`。所以"往上"要写 `gy = -0.26`
- 基线就是 `y`，`asc` 往上、`desc` 往下，都是正数

组合函数：`hbox([...])` 横向拼接，`Box.shift(dx, dy)` 平移（会改 ops 里每个点的坐标）。

---

## 5. 排版流程

### 5.1 文本 → 节点树

```
tokenize(s)          # 切成 ("cmd","frac") / ("ch","x") / ("sp"," ") / ("^","^") ...
  ↓
Parser.parse_seq()   # 逐原子解析，自动接上下标
  ↓
节点形式：("ch", "x") / ("frac", num, den) / ("sqrt", idx, body)
         ("base", base, subs, sups) / ("bigop", "∫") / ("delim", open, body, close)
```

### 5.2 节点 → Box

`layout_node(n, size)` 一个大 if-else 分发。重点几个：

- **frac**：分子分母各 0.74 倍（在上下标层级再降到 0.62），分数线在 `y = -AXIS`（AXIS=0.26）
- **sqrt**：勾是折线，横线（vinculum）从 `idx_w` 到 `idx_w + body.w`
- **base**：`bigop` 带上下限时特殊处理——积分号的上限抬高 `-b.asc*0.55`、下限压低
- **ch**：先查 `SYMBOL`（`\forall`→`∀`）/ `GREEK` 表，再算字形盒子

### 5.3 排版 → 页面

`render()` 里三个机制：

1. **坐纸线**：`detect_hlines(背景图)` 找出纸上的横线 y 坐标（本机背景1 检测出 27 条），每行基线直接坐上去
2. **让线**：公式行比一根线高时，`while` 循环往下让一根线，避免压到上一行
3. **缩行**：超长行先缩小到 0.90~0.72，缩不下才换页

白纸（背景2）没有横线，`detect_hlines` 返回空，自动退回按 `line_spacing` 排。

---

## 6. 踩过的坑（**不要改回去**）

这些 bug 都花了时间定位，改之前先看原因。

### 6.1 `\sqrt 2` 的 `2` 跑到根号外面
**原因**：`\sqrt` 后面跟的是空格而不是 `{`，`parse_group()` 没有跳过空格，`parse_atom()` 把空格当成空字符吞掉，根号参数变成空。
**修法**：`parse_group()` 开头 `while self.peek()[0] == "sp": self.next()`。
**影响**：所有 `\sqrt 2`、`\frac 1 2` 这种免花括号写法。

### 6.2 `∬`（二重积分）画不出来
**原因**：字体 cmap 里有 `∬`，但字形是**空的**（无轮廓，解析出来高度只有 0.18，而 `∫` 是 0.77）。属于"字体登记了但没画"。
**修法**：`bigop` 分支里判断 `b.asc + b.desc < 0.45 * size` 时，用 2 个 `∫` 并排拼（`∭` 用 3 个）。
**注意**：拼接时 `Box` 的宽度要算成 `count * one.w + (count-1) * gap`，ops 的 dx 是**每个子盒自己的偏移**。第一次写错成"每个子盒宽度都等于 one.w"，结果两个 ∫ 之间空了一大块。

### 6.3 分数分子离分数线太远
**原因**：`num_y` 公式里已经减过 `AXIS`，后面 `shift` 又减了一次，分子被多抬 0.26em。
**修法**：`num.shift(..., num_y)` 而不是 `num_y - AXIS`。`asc` 同步改成 `-num_y + num.asc`。

### 6.4 上下标位置的分数太高，伸进上一行
**原因**：`\frac{y^2}{2a}` 作为积分上限时，整体高度能占两行。
**修法**：`frac` 里根据 `size` 分档——主字号 0.74，上下标层级 0.62，`gap` 也同步缩小；`render_page.py` 里"让线"的阈值从固定 10px 改成 `0.15 * S`。

### 6.5 导出会覆盖旧图
**原因**：`pg.save(f"{prefix}_{i}.png")` 直接写，没检查存在。
**修法**：`_unique_stem()` —— 重名自动加 `(2)`、`(3)` 后缀，多页整组用同一个后缀。
**注意**：判断"是否被占用"要按 `page_count` 检查 `prefix_1..n.png`，不能只查 `prefix.png`。

### 6.6 「保存路径」按钮让人存不进去
**原因**：原来用 `asksaveasfilename`（要求填**文件名**），用户以为是选**文件夹**，选了空文件夹点保存，结果图片写到了父目录的 `文件夹名.png`。
**修法**：改成 `askdirectory` 选文件夹，文件名自动用 txt 的名字；导出前先写一个探针文件验证可写性，写不进去直接弹明确错误。

### 6.7 PyInstaller 打包漏模块
必须显式带这些 hidden-import，否则打包出来的 exe 运行时崩：
```
--hidden-import fontTools.ttLib --hidden-import numpy
--hidden-import PIL._tkinter_finder --hidden-import tkinter.ttk
--hidden-import asset_paths
```

### 6.8 替换 exe 失败
程序开着时 `.exe` 被占用，`Copy-Item` 会报"当文件已存在时，无法创建该文件"。
**做法**：先 `Get-Process HandwriteStudio` 确认没有进程，再替换。打包好的先放 `dist/`，不要直接覆盖。

### 6.9 汉字挤在一起
**原因**：云烟体自带 advance 只有 0.5em，中文字形实际要占 1em，直接按 advance 排会重叠。
**现状**：`layout_node` 里对 CJK 给到约 1em 步进，全角标点按 0.42em。

---

## 7. 已知缺陷 / TODO

### 7.1 部分数学符号缺字形（ 已解决）
实测发现 `∀` `∃` `⇒` `⇔` `⊆` `⊂` `¬` `∂` `∇` `∅` 等在手写体里是**空字形**
（cmap 有条目，但 bbox 高度为 0），渲染后直接消失。

**已修**：

1. `FontBook._has_outline()` 只看字形的**高度**（`> REF_SIZE*0.04`）。
   之前的 `(h+w)>2` 会被空字形那个“宽度撑满 em、高度 0”的 bbox 骗过去
2. `FontBook.index_of()` 优先返回“有 cmap 且有轮廓”的字体，都不行才回退
3. 新增系统符号字体兜底（`seguisym.ttf` / `cambria.ttc`），加在字体列表**末尾**，
   `set_primary()` 重排时保持它在最后（否则 `sym_idx` 会指错）

**效果**：100 个 LaTeX 命令全部能渲染（`docs/SYMBOLS.md` 是实测生成的）。
**代价**：系统字体的符号是印刷体，手写稿里会略显突兵。

**如果要去掉这个兜底**，把 `_load_symbol_fallback()` 里的调用注掉即可。

### 7.2 矩阵 / 行列式 / 分段函数不支持
`\begin{array}` `\begin{pmatrix}` `\begin{cases}` 目前 `parse_cmd` 里直接 `return ("ch", "")`，内容全丢。
要支持需要新写：读环境名 → 按 `&` 分列、`\\` 分行 → 算每列宽度 → 画括号。
手写风格建议用普通括号 + 手工对齐，不必追求 LaTeX 精度。

### 7.3 第一页第一行的高公式可能顶出页面
`render()` 里第一行基线固定在 `rule_ys[0]`，如果这一行 `asc` 很大（比如带大分数），
分子会被页面顶边裁掉。修法：第一行先判断 `y - row_asc * S` 是否超出 `top`，超了就跳一根线。

### 7.4 其他小问题
- `t_*.py` 是开发残留，建议清理
- `installer.py` 里 `VERSION = "1.0.0"` 写死，发版要手动改
- 预览只渲染第 1 页，多页文档想预览后面几页得真导出

---

## 8. 开发环境

```bash
pip install pillow numpy
```

- Python 3.13 / 3.14 都验证过
- Windows 上 `PyInstaller` 打包需要 `pyinstaller>=6`
- 不需要 LaTeX / MathJax，公式排版是纯 Python 算的

### 跑起来

```bash
# 窗口版
python handwrite_gui.py

# 命令行版
python make.py note.txt -o out/note --font 云烟 --bg 1 --seed 7
```

### 自检（验证素材 + 渲染链路）

```bash
HandwriteStudio.exe --selftest     # 结果写进 selftest.log
```

检查项：素材齐全、numpy、fontTools、四套字体 cmap、纸横线检测、一次真实渲染。

### 打包发版

```powershell
.\build_release.ps1
```

产出 `HandwriteStudio.exe`（主程序）和 `HandwriteStudio_Setup.exe`（安装包，含 assets）。
**打包前先把正在运行的程序关掉。**

---

## 9. 输入文本格式

- UTF-8（带不带 BOM 都行，读的时候用 `utf-8-sig`）
- 普通中文直接写
- 公式用 `$...$`（行内）或 `$$...$$`（独占一行）
- 支持的写法见 README 的「支持哪些公式写法」

适合写的：笔记、推导、作业答案
不适合写的：排版复杂的表格、多行矩阵、需要精确对齐的公式组

---

## 10. 接手清单

发布到 GitHub 之前：

- [x] **素材版权**：已决定随仓库分发 + 声明（见第 2 节），`LICENSE` / `THIRD-PARTY-NOTICES.md` / README 均已写好
- [x] 临时脚本已整理：`t_fontscan` / `t_fontpick` / `t_metrics` / `t_greek_compare` 移到 `dev/`，`t_crop` / `t_greek` 已删
- [x] `.gitignore` 已建好（`__pycache__`、`dist`、`build`、`*.spec`、`out`、根目录 `/t_*.py`；`assets/` 有意保留）
- [x] 本机绝对路径已清理（`asset_paths.py` 改用环境变量 `HANDWRITE_ASSETS` / `HANDWRITE_ORIGINAL_DIR`；`render_page.py` 的 demo 输出改相对路径）
- [x] 加 LICENSE（MIT + 素材例外）
- [x] `installer.py` 版本号 `1.1.0`，发行者 `HandwriteStudio`
- [x] 示例图：`docs/images/example_calculus.jpg`、`example_curve_integral.jpg`（README 已引用）
- [x] 符号表：`docs/SYMBOLS.md`，由 `dev/gen_symbol_table.py` 实测生成
- [x] 重新打包 exe（`asset_paths.py` / `hwmath.py` 都改过）

想继续开发的话，优先级建议：**7.1 符号消失** → **7.3 首行裁切** → **7.2 矩阵支持**。
