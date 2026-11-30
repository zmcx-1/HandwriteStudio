# dev/ · 开发调试脚本

这些不是程序运行必需的，是开发和排查问题时用的工具。放在仓库里是因为
改动字体、排查符号渲染问题时能直接拿来用。

在**项目根目录**运行：

```bash
python dev/t_fontscan.py
```

---

## t_fontscan.py — 扫描本机哪些字体有数学符号

扫 `C:\Windows\Fonts`，列出每个字体能提供哪些数学大符号（`∫ ∮ ∑ ∏ √ ∞ ≤ …`），
并标出名字像手写体的那些。

**用途**：换字体时，先跑这个，别挑一个没有 `∫` 的字体，否则公式会突然变形。

```bash
python dev/t_fontscan.py
```

---

## t_fontpick.py — 字体对照图

把候选字体里的数学符号排成一张长图，肉眼挑哪个最像手写。

**用途**：选公式专用字体（`--math-font`）时用。

```bash
python dev/t_fontpick.py     # 生成 t_fontpick.png
```

需要自己改脚本里的 `FONTS` 列表。默认列的是 Windows 自带的几个手写体。

---

## t_metrics.py — 量字体的字宽

打印各手写字体里公式常用字符的 advance（单位 em）。

**用途**：公式被压得太窄/太散时，先看这里的数字。
云烟体这类中文字体，中文 advance 只有 0.5em，但字形实际占 1em，
所以 `layout_node` 里给 CJK 单独做了步进补偿——这个脚本就是确认补偿值的。

```bash
python dev/t_metrics.py
```

---

## t_greek_compare.py — 希腊字母跨字体对照

生成一张图，同一批希腊字母在四个手写体下各长什么样，用来挑「最像同一个人写的」。

**用途**：`BIGMATH` 会把希腊字母强行送去 math-font，结果可能和正文风格不搭，
这个脚本用来对比。

```bash
python dev/t_greek_compare.py    # 生成 out/_greek_compare.png
```

---

## 排查符号不显示（对应 HANDOVER 7.1）

怀疑某个符号被字体回退吞掉时：

```bash
python -c "from hwmath import FB, glyph_box; FB.set_primary('云烟'); b=glyph_box('∀',1.0); print(b.asc+b.desc)"
```

高度接近 0 → 该符号在选中字体里是**空字形**（cmap 有条目但没轮廓）。
`FB._has_outline()` 就是干这个判断的，`index_of()` 靠它跳过空字形。

---

## gen_symbol_table.py — 生成符号对照表

把 `hwmath` 里所有能识别的数学符号逐个渲染一遍，数非白像素，
判断哪些真的画得出来，输出成 [`docs/SYMBOLS.md`](../docs/SYMBOLS.md)。

**用途**：改了字体、改了回退逻辑之后，重跑一遍就知道有没有回退。
**当前基线**：100 个 LaTeX 命令全部 ✅，102 个直接字符中只有 `{` `}` 不计（那是语法字符）。

```bash
python dev/gen_symbol_table.py     # 直接覆盖 docs/SYMBOLS.md
```

跑一次大约 3~5 分钟（每个符号都要真实渲染一遍）。
