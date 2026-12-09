# 标准库
from pathlib import Path
import typer, time, math
# 自定义库
from rag.embed import embed_texts
from rag.chunking import chunk_pages
from rag.loaders import extract_pdf

app = typer.Typer(help="手搓 RAG 工具链：解析 → 分块 → 检索 → 问答", no_args_is_help=True)


@app.callback()
def main() -> None:
    """声明根命令存在，避免 Typer 把唯一子命令塌缩成根命令、子命令名被吞。"""


@app.command()
def extract(
    path: Path = typer.Argument(..., help="PDF 文件路径"),
    chars: int = typer.Option(1000, help="打印前多少个字符"),
) -> None:
    """打印 PDF 的总页数、总字符数与前 N 个字符。"""
    pages = extract_pdf(path)
    text = "\n".join(pages)
    typer.echo(f"页数 {len(pages)}")
    typer.echo(f"总字符数 {len(text)}")
    typer.echo("-" * 40)
    typer.echo(text[:chars])


@app.command()
def chunk(
    path: Path = typer.Argument(..., help="PDF 文件路径"),
    size: int = typer.Option(500, help="每块目标字符数"),
    overlap: int = typer.Option(100, help="相邻块重叠字符数"),
    show: int = typer.Option(3, help="打印前几块"),
) -> None:
    """打印分块结果：块数、长度分布、前 N 块原文。"""
    pages = extract_pdf(path)
    chunks = chunk_pages(pages, chunk_size=size, overlap=overlap)
    if not chunks:
        typer.echo("没有切出任何块：这份 PDF 可能没有文本层（扫描件），需要 OCR")
        raise typer.Exit(code=1)
    lens = [len(c.text) for c in chunks]
    typer.echo(f"块数: {len(chunks)}")
    typer.echo(f"平均: {sum(lens) / len(lens):.1f}  最短: {min(lens)}  最长: {max(lens)}")
    typer.echo(f"总字符: {sum(lens)}")
    for c in chunks[:show]:
        typer.echo("-" * 40)
        typer.echo(f"[chunk {c.index}] 页 {c.page_start}-{c.page_end} 长 {len(c.text)}")
        typer.echo(c.text[:200])

@app.command()
def embed(
    path: Path = typer.Argument(..., help="PDF 文件路径"),
    limit: int = typer.Option(0, help="只向量化前 N 块（0 = 全部）"),
    no_cache: bool = typer.Option(False, "--no-cache", help="绕开本地缓存（验证确定性时用）"),
) -> None:
    """把 PDF 分块后逐块向量化：打印条数 / 维度 / 耗时 / 首条前 5 个值。"""
    pages = extract_pdf(path)
    chunks = chunk_pages(pages)
    texts = [c.text for c in chunks]
    if limit:
        texts = texts[:limit]
    if not texts:
        typer.echo("没有切出任何块，可能是扫描件（无文本层），需要 OCR。")
        raise typer.Exit(code=1)

    start = time.perf_counter()
    vectors = embed_texts(texts, use_cache=not no_cache)
    cost = time.perf_counter() - start

    first = vectors[0]
    norm = math.sqrt(sum(x * x for x in first))
    typer.echo(f"条数: {len(vectors)}  维度: {len(first)}  耗时: {cost:.2f}s")
    typer.echo(f"首条前 5 值: {[round(x, 5) for x in first[:5]]}")
    typer.echo(f"首条模长: {norm:.6f}（归一化后应为 1.0）")

if __name__ == "__main__":
    app()