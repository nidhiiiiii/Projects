import sys
import os
import glob
from pathlib import Path

import click

# Allow running from the cli/ directory by adding backend/ to the path
_HERE = Path(__file__).parent
_BACKEND = _HERE.parent / "backend"
sys.path.insert(0, str(_BACKEND))

from reducers import reduce_image, reduce_pdf, reduce_svg

# ---- Constants ----
MIN_OUTPUT_BYTES = 1024 * 100  # 100 KB floor
MAX_INPUT_BYTES  = 1024 * 1024 * 500  # 500 MB

SUPPORTED_EXTENSIONS = {
    ".jpg":  "image",
    ".jpeg": "image",
    ".png":  "image",
    ".pdf":  "pdf",
    ".svg":  "svg",
}


# ---- Helpers ----

def fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    elif n < 1024 ** 2:
        return f"{n / 1024:.1f} KB"
    else:
        return f"{n / (1024 ** 2):.2f} MB"


def pct_bar(fraction: float, width: int = 20) -> str:
    filled = round(fraction * width)
    return "[" + "█" * filled + "░" * (width - filled) + "]"


def detect_type(path: Path) -> str | None:
    return SUPPORTED_EXTENSIONS.get(path.suffix.lower())


def build_output_path(input_path: Path, output: str | None) -> Path:
    if output:
        return Path(output)
    stem = input_path.stem
    suffix = input_path.suffix
    return input_path.parent / f"{stem}_reduced{suffix}"


def process_file(input_path: Path, percentage: int, output_path: Path) -> dict:
    result = {
        "input": str(input_path),
        "output": str(output_path),
        "original_bytes": 0,
        "reduced_bytes": 0,
        "ok": False,
        "error": None,
    }

    if not input_path.exists():
        result["error"] = "File not found."
        return result

    data = input_path.read_bytes()
    result["original_bytes"] = len(data)

    if len(data) > MAX_INPUT_BYTES:
        result["error"] = f"File too large (max {fmt_bytes(MAX_INPUT_BYTES)})."
        return result

    file_type = detect_type(input_path)
    if not file_type:
        result["error"] = f"Unsupported type '{input_path.suffix}'. Use: jpg, png, pdf, svg."
        return result

    target_fraction = percentage / 100.0

    try:
        if file_type == "image":
            reduced = reduce_image(data, input_path.name, target_fraction)
        elif file_type == "pdf":
            reduced = reduce_pdf(data, target_fraction)
        elif file_type == "svg":
            reduced = reduce_svg(data, target_fraction)
        else:
            result["error"] = "Internal routing error."
            return result
    except Exception as e:
        result["error"] = str(e)
        return result

    # Enforce minimum size floor
    if len(reduced) < MIN_OUTPUT_BYTES and len(data) >= MIN_OUTPUT_BYTES:
        result["error"] = (
            f"Result would be below minimum size ({fmt_bytes(MIN_OUTPUT_BYTES)}). "
            f"Try a higher percentage."
        )
        return result

    output_path.write_bytes(reduced)
    result["reduced_bytes"] = len(reduced)
    result["ok"] = True
    return result


# ---- CLI entry point ----

@click.group()
def cli():
    pass


# ---- reduce command ----

@cli.command()
@click.argument("input_file", type=click.Path(exists=True, dir_okay=False))
@click.option("--perc", "--percentage", "percentage",
              default=50, show_default=True,
              type=click.IntRange(1, 99),
              help="Target size as percentage of original (1-99).")
@click.option("--output", "-o", default=None,
              help="Output file path. Defaults to <name>_reduced.<ext>.")
def reduce(input_file: str, percentage: int, output: str | None):
    input_path  = Path(input_file)
    output_path = build_output_path(input_path, output)

    click.echo(f"\n  File:       {input_path.name}")
    click.echo(f"  Target:     {percentage}% of original size")
    click.echo(f"  Output:     {output_path}")
    click.echo()

    with click.progressbar(length=1, label="  Compressing") as bar:
        result = process_file(input_path, percentage, output_path)
        bar.update(1)

    if not result["ok"]:
        click.echo(f"\n  ✗  Error: {result['error']}", err=True)
        sys.exit(1)

    orig   = result["original_bytes"]
    reduced = result["reduced_bytes"]
    actual_pct = round(reduced / orig * 100, 1) if orig else 0
    saved_pct  = round((1 - reduced / orig) * 100, 1) if orig else 0

    click.echo(f"\n  Original:   {fmt_bytes(orig)}")
    click.echo(f"  Reduced:    {fmt_bytes(reduced)}  ({actual_pct}% of original)")
    click.echo(f"  Saved:      {fmt_bytes(orig - reduced)}  ({saved_pct}% smaller)")
    click.echo(f"  {pct_bar(reduced / orig)}")
    click.echo(f"\n  ✓  Saved to: {output_path}\n")


# ---- batch command ----

@cli.command()
@click.argument("files", nargs=-1, required=True)
@click.option("--perc", "--percentage", "percentage",
              default=50, show_default=True,
              type=click.IntRange(1, 99),
              help="Target size as percentage of original.")
@click.option("--output-dir", "-d", default=None,
              help="Directory to save reduced files. Defaults to same dir as each input.")
def batch(files: tuple, percentage: int, output_dir: str | None):
    # Expand any glob patterns (needed on Windows where shell doesn't expand)
    expanded = []
    for pattern in files:
        matches = glob.glob(pattern)
        expanded.extend(matches if matches else [pattern])

    if not expanded:
        click.echo("No files matched.", err=True)
        sys.exit(1)

    out_dir = Path(output_dir) if output_dir else None
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)

    click.echo(f"\n  Batch: {len(expanded)} file(s), target {percentage}%\n")

    results = []
    for file_str in expanded:
        input_path = Path(file_str)
        if out_dir:
            output_path = out_dir / f"{input_path.stem}_reduced{input_path.suffix}"
        else:
            output_path = build_output_path(input_path, None)

        result = process_file(input_path, percentage, output_path)
        results.append(result)

        status = "✓" if result["ok"] else "✗"
        if result["ok"]:
            orig = result["original_bytes"]
            red  = result["reduced_bytes"]
            pct  = round(red / orig * 100, 1) if orig else 0
            click.echo(f"  {status}  {input_path.name}  {fmt_bytes(orig)} → {fmt_bytes(red)} ({pct}%)")
        else:
            click.echo(f"  {status}  {input_path.name}  ERROR: {result['error']}", err=True)

    # Summary
    ok_results = [r for r in results if r["ok"]]
    total_orig    = sum(r["original_bytes"] for r in ok_results)
    total_reduced = sum(r["reduced_bytes"]  for r in ok_results)
    total_saved   = total_orig - total_reduced

    click.echo(f"\n  ─────────────────────────────────────")
    click.echo(f"  Done:    {len(ok_results)}/{len(results)} files")
    if ok_results:
        click.echo(f"  Before:  {fmt_bytes(total_orig)}")
        click.echo(f"  After:   {fmt_bytes(total_reduced)}")
        click.echo(f"  Saved:   {fmt_bytes(total_saved)}")
    click.echo()


# ---- info command ----

@cli.command()
@click.argument("input_file", type=click.Path(exists=True, dir_okay=False))
def info(input_file: str):               # noqa: F811                                                                                               
    path = Path(input_file)
    size = path.stat().st_size
    ft   = detect_type(path)

    click.echo(f"\n  File:   {path.name}")
    click.echo(f"  Size:   {fmt_bytes(size)}")
    click.echo(f"  Type:   {ft or 'unsupported'}")
    click.echo()

    if not ft:
        click.echo("  ⚠  Unsupported file type.", err=True)
        return

    click.echo("  Estimates:")
    for pct in [25, 50, 75, 90]:
        est = max(int(size * pct / 100), MIN_OUTPUT_BYTES)
        floor = est == MIN_OUTPUT_BYTES
        note  = " (floor applied)" if floor else ""
        click.echo(f"    {pct:>3}% → {fmt_bytes(est)}{note}")

    click.echo()


if __name__ == "__main__":
    cli()
