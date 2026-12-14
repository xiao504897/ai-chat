# 标准库
from pathlib import Path
import typer, time, math
# 自定义库
from app.exceptions import LLMRateLimitError, LLMTimeoutError, LLMUpstreamError
from rag.answer import answer as rag_answer
from rag.embed import embed_texts
from rag.chunking import chunk_pages
from rag.loaders import extract_pdf
from rag.retrieve import INDEX_FILE, build_index, search as retrieve_search
from rag.bm25 import bm25_search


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

@app.command()
def index(
    path: Path = typer.Argument(..., help="PDF 文件路径"),
    size: int = typer.Option(500, help="每块目标字符数"),
    overlap: int = typer.Option(100, help="相邻块重叠字符数"),
) -> None:
    """建索引：解析 → 分块 → 向量化 → 落盘（向量走缓存，第二次几乎免费）。"""
    pages = extract_pdf(path)
    chunks = chunk_pages(pages, chunk_size=size, overlap=overlap)
    if not chunks:
        typer.echo("没有切出任何块，可能是扫描件（无文本层），需要 OCR。")
        raise typer.Exit(code=1)
    data = build_index(chunks)
    typer.echo(f"索引已写入 {INDEX_FILE}")
    typer.echo(f"  条数 {len(data['texts'])}  维度 {data['dim']}  模型 {data['embed_model']}")


@app.command()
def search(
    query: str = typer.Argument(..., help="问题（自然语言）"),
    top_k: int = typer.Option(5, "--top-k", help="返回前 K 条"),
) -> None:
    """按问题检索 Top-K 块：打印分数 / 页码 / 原文片段。"""
    hits = retrieve_search(query, top_k=top_k)
    if not hits:
        typer.echo("没有命中任何块。")
        raise typer.Exit(code=1)
    typer.echo(f"查询: {query}  |  Top-{len(hits)}  |  全表扫描 {hits[0]['elapsed'] * 1000:.0f}ms")
    for rank, h in enumerate(hits, 1):
        typer.echo("-" * 60)
        typer.echo(f"[{rank}] 分数 {h['score']:.4f}  chunk {h['chunk_index']}  "
                   f"第 {h['page_start']} 页起 / 第 {h['page_end']} 页止")
        typer.echo("    " + h["text"][:120].replace("\n", " "))

@app.command()
def ask(
    question: str = typer.Argument(..., help="问题（自然语言）"),
    top_k: int = typer.Option(5, "--top-k", help="检索前 K 块拼进上下文"),
) -> None:
    """检索 + 拼 prompt + 调模型：打印答案、引用块与 token 消耗。"""
    try:
        result = rag_answer(question, top_k=top_k)
    except (LLMTimeoutError, LLMRateLimitError, LLMUpstreamError) as e:
        typer.echo(f"模型调用失败：{e}")
        raise typer.Exit(code=1)

    typer.echo("=" * 60)
    typer.echo(result["answer"])
    typer.echo("=" * 60)
    usage = result["usage"]
    if usage:
        typer.echo(
            f"模型 {result['model']}  输入 {usage.prompt_tokens} tokens  "
            f"输出 {usage.completion_tokens} tokens"
        )
    typer.echo(f"本次使用 {len(result['hits'])} 块：")
    for rank, h in enumerate(result["hits"], 1):
        typer.echo(
            f"  [{rank}] 分数 {h['score']:.4f}  chunk {h['chunk_index']}  "
            f"第 {h['page_start']} 页起、第 {h['page_end']} 页止"
        )

@app.command()
def bm25(
    query: str = typer.Argument(..., help="问题（自然语言）"),
    top_k: int = typer.Option(5, "--top-k", help="返回前 K 条"),
) -> None:
    """按问题走 BM25 字面检索：打印分数 / 页码 / 原文片段（形状对齐 search）。"""
    hits = bm25_search(query, top_k=top_k)
    if not hits:
        typer.echo("没有命中任何块。")
        raise typer.Exit(code=1)
    typer.echo(f"查询: {query}  |  Top-{len(hits)}  |  BM25（k1={1.2} b={0.75}）")
    for rank, h in enumerate(hits, 1):
        typer.echo("-" * 60)
        typer.echo(f"[{rank}] 分数 {h['score']:.4f}  chunk {h['chunk_index']}  "
                   f"第 {h['page_start']} 页起 / 第 {h['page_end']} 页止")
        typer.echo("    " + h["text"][:120].replace("\n", " "))

if __name__ == "__main__":
    app()