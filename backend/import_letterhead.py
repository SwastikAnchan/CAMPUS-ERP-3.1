"""Import the two artwork bands from the NMAMIT C++ lab manual first page."""

import argparse
from pathlib import Path
from PIL import Image
import pypdfium2 as pdfium


def extract(path, head, foot):
    doc = pdfium.PdfDocument(path)
    page = doc[0]
    image = page.render(scale=3).to_pil().convert("RGB")
    w, h = image.size
    if not 0.67 < w / h < 0.75 or not 0 < head < 0.2 or not 0 < foot < 0.12:
        raise ValueError("Expected portrait A4 and fractional band heights")
    result = Image.new("RGB", (w, h), "white")
    for box in [(0, 0, w, int(head * h)), (0, int((1 - foot) * h), w, h)]:
        result.paste(image.crop(box), box)
    path = Path(__file__).parent / "data" / "letterhead.png"
    result.save(path)
    print("Inspect the header and footer before issuing documents:", path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "manual",
        nargs="?",
        type=Path,
        default=Path.home() / "Downloads" / "C++_LAB_MANUAL.pdf",
    )
    cli.add_argument("--header", type=float, default=0.146)
    cli.add_argument("--footer", type=float, default=0.069)
    args = cli.parse_args()
    extract(args.manual, args.header, args.footer)
