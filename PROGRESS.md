# 进度交接（给下一个会话看的）

> 技术细节看 `HANDOVER.md`；这份只讲**做到哪了、下一步干什么**。
> 最后更新：2026-11-30 晚

---

## 一句话现状

手写模拟器已可开源，功能基本完整，**等发版**。剩下几个排版细节没修，都是审美问题不是 bug。

**项目路径**：`D:\AnWorkspace\tools\handwrite`

---

## 当前版本

| 产物 | 状态 |
|---|---|
| `HandwriteStudio.exe` | 36.2 MB，含最新全部修复 |
| `HandwriteStudio_Setup.exe` | 60.8 MB，桌面已同步 |
| 版本号 | `installer.py` 里 `VERSION = "1.1.0"` |
| 自检 | 全绿（素材、4 字体 + seguisym、27 条纸线、渲染） |

---

## 已修的问题（本轮及最近几轮）

### 符号相关（本轮重点）

1. **26 个符号渲染成空白**（`∀ ∃ ⇒ ⇔ ⊆ ⊂ ¬ ∂ ∇ ∅ ⋯ ⋮`）
   - 根因：字体里这些是**空字形**（cmap 有条目、bbox 高度 0），而 `_has_outline` 用 `(h+w)>2` 判断，被"宽度撑满、高度 0"的 bbox 骗过去了
   - 修法：只看高度 `h > REF_SIZE*0.04`；`index_of()` 优先返回有轮廓的字体
2. **加系统符号字体兜底**：`seguisym.ttf` → 不行再 `cambria.ttc`，存在 `FontBook.sym_idx`，`set_primary()` 重排时保持在末尾
3. **`\iiint` 根本不支持**：`BIGOP` 表里没有它，补了 `"iiint": "∭"`
4. **`∬` 两个积分号间距过大**：之前用字体拼（∫ 的 advance 1.45em 但墨水只占一小半），改成手绘 `stroke_integral(count=2)`
5. **`∭` 第三个积分号跑出盒子**：`span` 之前只按 double 算，改成 `0.36*size + (n-1)*wid*0.95`
6. **`∭_Ω` 的下标居中而不是右下**：`integral` 判断里漏了 `∭`，从 `"∫∬∮"` 补成 `"∫∬∭∮"`

**验证**：`docs/SYMBOLS.md` 是 `dev/gen_symbol_table.py` 实测生成的，100 个 LaTeX 命令 **全部 ✅**。

### 排版相关（前几轮）

7. **`\sqrt 2` 的 `2` 跑到根号外**：`parse_group()` 没跳过空格，被 `parse_atom()` 当空字符吞了
8. **分数分子离分数线太远**：`num_y` 已含 AXIS，`shift` 又减了一次
9. **上下标里的分数占两行高**：`frac` 按 size 分档（0.74 / 0.62），`gap` 同步缩
10. **公式行压到上一行**：`render_page` 让线阈值从固定 10px 改成 `0.15*S`
11. **导出覆盖旧图**：`_unique_stem()` 加 `(2)(3)` 后缀
12. **「保存路径」误导**：改成 `askdirectory` 选文件夹，加可写性探针、界面显示实际输出名

### 开源准备

13. `asset_paths.py` 去硬编码路径（改环境变量 `HANDWRITE_ASSETS` / `HANDWRITE_ORIGINAL_DIR`）
14. `LICENSE`（MIT + 素材例外）、`THIRD-PARTY-NOTICES.md`（字体/纸的来源与归属）
15. `README.md` 重写：示例图、符号表链接、素材版权说明
16. `.gitignore`：`assets/` 有意保留；只忽略根目录 `/t_*.py`
17. `dev/` 整理：留 `t_fontscan` / `t_fontpick` / `t_metrics` / `t_greek_compare` / `gen_symbol_table`，删了 `t_crop` / `t_greek`
18. `USAGE.txt` 重写：跟上了新界面（输出文件夹、不覆盖、UTF-8 说明）

---

## 待办（用户已看过效果，这些都还没修）

按优先级：

### 1. 分页太保守（最扎眼）
示例稿 3 页，**第 3 页只有 2 行**，其余全空。第 2 页末尾其实塞得下。
`render()` 里换页判据是"超出行宽/超出页高就 flush"，但每行前面还有 `is_math_heavy_line()` 自动插的空行，累积起来提前触发。
**改法方向**：换页前先看剩余行数能否装下，装得下就继续填；或者把公式后自动空行改成"只在前面有空行时才不重复插"。

### 2. 标题压在背景纸的点线上
背景1 第二段有条点线（`detect_hlines` 只认实线，点线不算，所以不会避让）。
示例里「五、三角恒等式」正好落上去。
**改法方向**：`detect_hlines` 顺便把点线也检出来当"禁区"，或者简单点——标题类短行加个小避让。

### 3. 公式之间空行过多，整页偏稀
每页实际只 8~10 行。
`layout_document()` 里：`if is_math_heavy_line(items) or len(plines) > 1: out.append(([], 0.0, True))`
**改法方向**：只在前后都没有空行的情况下才补空行。

### 4. `\lim` 的下标和分数线略挤
第 1 页 `f'(x_0)=\lim_{\Delta x\to0}\frac{...}{...}`，`Δx→0` 贴着分数线左边缘。
`limop` 的 sub 位置：`Math：base` 分支里非 integral 的处理。调 `+0.04*size` 或加水平让位。

### 5. 兜底符号是印刷体（**用户说可以放着**）
`∀ ⊆ ⇔` 走 Segoe UI Symbol，和手写体明显不搭。用户看过，说"没有问题"。
想改的话：换一支包含这些符号的开源手写体，或手绘笔画补上。

---

## 发版前还剩

- [ ] `docs/images/` 的示例图用户已认可，可直接用
- [ ] 确认 `git status` 里没有 `sample_page*.png`（那是审核用的临时图，在 `D:\AnWorkspace\docs\`，不在项目里）
- [ ] `git init` + push
- [ ] 如果加 GitHub Actions，注意打包需要在 Windows runner 上跑

---

## 怎么验证改动

```bash
cd D:\AnWorkspace\tools\handwrite
python -m py_compile hwmath.py render_page.py handwrite_gui.py

# 渲染一份覆盖全部特性的示例
python -c "from render_page import render, load_params; from hwmath import FB; FB.set_primary('云烟'); print(render(open(r'D:\AnWorkspace\docs\handwrite_sample.txt', encoding='utf-8-sig').read(), r'D:\AnWorkspace\docs\sample_page', params=load_params('1'), seed=2026))"

# 符号全量回归（3~5 分钟）
python dev/gen_symbol_table.py
```

**示例稿**：`D:\AnWorkspace\docs\handwrite_sample.txt`（覆盖分数/根号/极限/积分/双重积分/求和/希腊字母/集合逻辑）

---

## 关键约束（别踩）

1. **替换 exe 前必须先关程序**，否则 `Copy-Item` 报"文件已存在，无法创建"
2. **打包用 `.\build_release.ps1`**，会同时出主程序和安装包
3. **打印公式别用 PowerShell 内联 Python**，`$` 会被吞；写成 `.py` 文件跑
4. **`assets/` 的版权声明别删**——用户不商用不盈利，靠这三份声明兜底（`LICENSE` / `THIRD-PARTY-NOTICES.md` / README 素材章节）
5. **字体兜底不要随便去掉**，去掉就是 26 个符号变空白

---

## 新会话怎么起头

> 读一下 `D:\AnWorkspace\tools\handwrite\PROGRESS.md`，接着做手写模拟器。

然后把要做的事说出来就行（比如"修分页太保守的问题"）。
