# Vector page reflow

[English](README.md) · 简体中文 · [Deutsch](README.de.md)

我用一台厨房秤来演示：PDF 裁剪看起来是对的，但文件里可能仍然包含整个源页面。我的示例读数一开始偏低八克，偏差每秒减半。我把段落、公式和四秒的曲线挪到一张更短的两栏页面上。文字仍然可以选中，曲线仍然是矢量路径。[打开成品页面](expected.pdf)。

## 运行示例

我在 macOS 上用 Python 3.9 和 3.14 测试过这个示例。它只用 Python 标准库。我在仓库根目录的 POSIX shell 里运行这些命令。

```sh
mkdir -p out
"${PYTHON:-python3}" -B make_page.py out/source.pdf
"${PYTHON:-python3}" -B reflow.py out/source.pdf layout.json out
"${PYTHON:-python3}" -B check_piece.py out/source.pdf layout.json formula out/formula.pdf
```

在 `out/reflowed.pdf` 里，曲线在左边，说明文字在右边。我还会在 `out` 里为选中的三个块各保存一个 PDF。在 `layout.json` 里，`crop` 给出源页面上的左、下、右、上边界。`at` 里的两个数字确定裁剪区域左下角在新页面上的位置。两者我都以 PDF 点为单位，从各自页面的左下角量起。

导出程序在写 PDF 时使用输出目录里的 `.reflow-work`。如果强制停止后这个文件夹留了下来，我会保留它用于恢复，并在一个新的输出目录里重新导出。

## 运行测试

```sh
tests/run.sh
```

我把三个裁剪块都和它们的源绘图命令对照检查，并把合并后的输出和 `expected.pdf` 逐字节比较。测试会对一个仍然带着整页内容的公式裁剪输出一条预期中的拒绝信息。如果路径里有 Poppler 的 `pdftoppm`，我还会在 144 dpi 下比较渲染出的区域。我可以设置 `PYTHON` 来选择解释器。[复现失败的检查](crop-check.md)。

## 范围

我只为 `make_page.py` 生成的单页格式写了读取器。我信任源文件里声明的块边界，只移动完整的块。
