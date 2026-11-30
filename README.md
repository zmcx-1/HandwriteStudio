# HandwriteStudio · 手写模拟器（公式增强版）

把「中文 + LaTeX 公式」的纯文本，渲染成**手写风格的笔记页图**。

> 一行命令，把你的笔记变成手写稿：汉字逐字抖动、行距随机、基线坐在稿纸横线上，
> 而 `$\frac{a}{b}$`、`$\sqrt{x}$`、`$\int_0^1$` 这些公式是真的**排**出来，不是贴图。

原来的「手写模拟器 v2.2」只能一行一行摆字，遇到分数、根号、上下标就废了。
这个项目沿用它那套字体和稿纸，自己写了一个迷你 TeX 排版引擎，把多层公式补上。

---

## 效果

![示例：求导与积分](docs/images/example_calculus.jpg)

![示例：曲线积分](docs/images/example_curve_integral.jpg)

| 输入 | 输出 |
|---|---|
| 纯文本 txt，中文夹 `$公式$` | 一张或多张 PNG，稿纸手写风 |

- 汉字：位置 / 角度 / 字号 / 墨色四重随机抖动
- 公式：分数、根号、上下标、∑∏∫ 上下限、伸缩括号、希腊字母、集合逻辑符号
- 纸张：3 种稿纸，自动检测横线，每行字坐在线上
- 排版：避头尾、公式行自动让线、超长行自动缩排

符号支持情况见 **[docs/SYMBOLS.md](docs/SYMBOLS.md)**（实测生成，100 个 LaTeX 命令全部可用）。

---

## 安装

### 方式一：下载即用（不需要 Python）

去 [Releases](../../releases/latest) 页面下载：

| 文件 | 说明 |
|---|---|
| `HandwriteStudio_Setup.exe` | 安装包，装完有桌面快捷方式（推荐） |
| `HandwriteStudio.exe` | 免安装单文件，双击即用 |

双击运行即可，**不需要 Python、不需要 LaTeX、不需要联网**。

> 首次运行 Windows 可能提示「未知发布者」，点「更多信息 → 仍要运行」即可
> （个人项目没有购买代码签名证书）。

### 方式二：从源码运行（需要 Python）

```bash
pip install pillow numpy
python handwrite_gui.py
```

需要 Python 3.10+。公式排版是纯 Python 算的，不调 LaTeX。

---

## 使用

### 窗口版

```bash
python handwrite_gui.py
```

左边调参、右边预览：

1. **选择文件** —— 选你的 txt（UTF-8）
2. **输出文件夹** —— 选一个文件夹（不用填文件名，名字自动用 txt 的）
3. 调字体、稿纸、间距、抖动
4. **预览** 看第一页
5. **导出全部** —— 生成 `你的文件名_1.png`、`_2.png`…

同一个文件夹重复导出不会覆盖，会自动变成 `你的文件名(2)_1.png`。

### 命令行版

```bash
python make.py note.txt
python make.py note.txt -o out/note --font 云烟 --bg 2 --seed 7
```

| 参数 | 说明 |
|---|---|
| `-o, --out` | 输出前缀，默认 `<输入名>_hand` |
| `--font` | 正文手写体：`李国夫` / `青叶` / `云烟` / `义启`（默认云烟） |
| `--math-font` | 大符号专用字体；不写就跟正文同一支笔 |
| `--math-hand` | 大符号用手绘笔画，不用字体 |
| `--bg` | 稿纸 `1` / `2` / `3`（2 是白纸无限） |
| `--size` | 覆盖字号 |
| `--spacing` | 覆盖行距 |
| `--seed` | 换一个种子 = 换一版手抖 |
| `--pages` | 最多几页，0 = 不限 |

### 输入示例

```text
一、导数与微分
设函数 $y=f(x)$ 在点 $x_0$ 处可导，则
$f'(x_0)=\lim_{\Delta x \to 0}\frac{f(x_0+\Delta x)-f(x_0)}{\Delta x}$

常用公式：$(x^n)'=nx^{n-1}$，$(e^x)'=e^x$

二、定积分
$\int_{a}^{b} f(x)dx = F(b)-F(a)$，其中 $F'(x)=f(x)$。
```

> 💡 **不会写内容？** 把 [`docs/prompt_exam_paper.txt`](docs/prompt_exam_paper.txt)
> 复制给任意 AI（DeepSeek / 豆包 / Kimi / 通义…），换个主题就能生成一整份
> 符合本程序公式语法的稿子，包括高考答卷风格。
> 效果参考 [`samples/example_exam_paper_20261201.txt`](samples/example_exam_paper_20261201.txt)。

---

## 支持的公式写法

| 类别 | 写法 |
|---|---|
| 上下标 | `x_0` `x^{n-1}` `a_{ij}` |
| 分数 | `\frac{a}{b}` `\dfrac` `\tfrac` |
| 根号 | `\sqrt{x}` `\sqrt[3]{8}` `\sqrt 2`（免花括号） |
| 大算子 | `\sum_{i=1}^{n}` `\prod` `\int_a^b` `\iint` `\iiint` `\oint` `\bigcup` |
| 函数名 | `\lim` `\sin` `\cos` `\ln` `\log` `\max` `\min` `\det` |
| 伸缩括号 | `\left( ... \right)` `\left[ ... \right]` |
| 希腊字母 | `\alpha` `\beta` `\theta` `\Delta` `\pi` … |
| 运算符 | `\pm` `\times` `\div` `\le` `\ge` `\ne` `\approx` `\infty` `\to` `\Rightarrow` |
| 集合逻辑 | `\in` `\subset` `\subseteq` `\cup` `\cap` `\emptyset` `\forall` `\exists` `\neg` `\land` `\lor` |
| 间距 | `\,` `\:` `\;` `\quad` `\qquad` |

> 完整的符号清单（含码位）见 **[docs/SYMBOLS.md](docs/SYMBOLS.md)**，那份表是程序实际渲染、数像素验证过的。

> ⚠️ 已知限制：`\begin{matrix}` / `\begin{cases}` 这类**环境语法不支持**，矩阵和分段函数暂时写不了。
> 手写体缺的符号（`\forall` `\exists` `\Rightarrow` `\subseteq` 等）会自动回退到系统符号字体（Segoe UI Symbol），
> 能正常显示，但风格比手写体略“印刷”。

---

## 素材与版权

```
assets/
├── fonts/        # 李国夫手写体.ttf  青叶手写体.ttf  云烟体.ttf  义启手写体.ttf
├── background/   # 背景1.jpg  背景2.jpg  背景3.jpg
└── parameter/    # 背景1.json 背景2.json 背景3.json
```

> ⚠️ **字体和稿纸不是本项目的，不在 GPL-3.0 许可范围内。**
> 详见 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)。

本项目是个人学习与交流作品，不商用、不盈利。仓库内包含的字体和稿纸仅作为
运行示例，著作权归各自作者所有，本项目不主张任何权利。

**你可以完全不用这些素材**：

- **字体**：换成你有权使用的任意字体。程序按文件名找字体，改 `asset_paths.py`
  里的 `FONT_FILES` 即可；换开源手写体（如霞鹜文楷 LXGW WenKai）效果也不错
- **稿纸**：任意带横线的 A4 扫描图都行，程序会自动检测横线位置
- **参数**：`背景N.json` 控制字号、行距、边距、抖动幅度，可以自己调

**如果你要商用**，请自行取得字体授权，或全部换用开源素材。

字体缺失时程序会回退到系统字体，效果会差很多。

---

## 项目结构

| 文件 | 说明 |
|---|---|
| `hwmath.py` | 迷你 TeX 排版引擎（解析 → 盒子布局 → 手绘渲染） |
| `render_page.py` | 断行、分页、逐字抖动、检测纸横线 |
| `handwrite_gui.py` | tkinter 窗口界面 |
| `make.py` | 命令行入口 |
| `installer.py` | 安装程序（可选） |
| `make_docx.py` | 打包成 A4 Word |
| `asset_paths.py` | 素材路径定位（支持 `HANDWRITE_ASSETS` 环境变量） |
| `build_release.ps1` | 一键打包 exe + 安装包 |
| `dev/` | 调试脚本（字体扫描、符号对照），见 `dev/README.md` |

详细的架构说明、坐标系约定、踩过的坑、待办清单，见 **[HANDOVER.md](HANDOVER.md)**。

---

## 开发

```bash
# 自检（验证素材 + 渲染链路）
python -c "import handwrite_gui; handwrite_gui._selftest()"

# 打包 Windows exe + 安装包
powershell -ExecutionPolicy Bypass -File build_release.ps1
```

---

## 许可

- **代码**：[GPL-3.0](LICENSE) © 2026 HandwriteStudio contributors
- **字体 / 稿纸素材**：不在 GPL-3.0 范围内，著作权归各自作者，见 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)

> 📄 **使用前请先阅读 [DISCLAIMER.md](DISCLAIMER.md)（免责声明）**

本项目不商用、不盈利，仅供学习交流。如果你是素材权利人并认为使用超出授权，
请开 Issue，会第一时间移除。

### 免责要点

- 本项目按 **“现状”（AS IS）** 提供，**不附带任何担保**
- `assets/` 下的字体与稿纸著作权归各自权利人，本项目**未获得再分发授权**，仅作演示
- 你可以随时**删除或替换** `assets/` 里的素材
- **禁止**用于伪造签名、伪造文件、冒充他人身份
- 使用者对自己使用本项目产生的一切后果**自行负责**

---

## 致谢

排版参数和视觉风格参考了「手写模拟器 v2.2」的默认配置。
