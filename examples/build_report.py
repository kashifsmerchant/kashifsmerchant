"""Build a portable demo from the two fictional contracts in this directory."""
from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory

from contract_navigator import review
from contract_navigator.exports import export


def main():
    folder = Path(__file__).resolve().parent
    prior = review(folder / "supply.txt")
    current = review(folder / "amendment.txt")
    with TemporaryDirectory() as work:
        output = export(current, Path(work) / "comparison", baseline=prior)
        html = (output / "report.html").read_text(encoding="utf-8")
        for file in output.iterdir():
            if file.name == "report.html":
                continue
            data = b64encode(file.read_bytes()).decode("ascii")
            html = html.replace(
                f'href="{file.name}" download',
                f'href="data:application/octet-stream;base64,{data}" download="{file.name}"',
            )
        (folder / "report.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
