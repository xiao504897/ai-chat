from pathlib import Path
import typer
from rag.loaders import extract_pdf

app = typer.Typer(help="RAG CLI手搓工具链", no_args_is_help=True)

@app.command()
def extract(
    path: Path = typer.Argument(..., help="Path to the PDF file"),
    chars: int = typer.Option(1000, help="打印前多少字符"),
) -> None:
    pages = extract_pdf(path)
    text = "\n".join(pages)

    typer.echo(f"页数 {len(pages)}")
    typer.echo(f"总字符数 {len(text)}")
    typer.echo("-" * 40)
    typer.echo(text[:chars])


if __name__ == "__main__":
    app()