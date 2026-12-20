from pathlib import Path
from io import BytesIO

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

assets = Path(__file__).resolve().parents[1] / "assets"
svg = QSvgRenderer(str(assets / "logo.svg"))
if not svg.isValid():
    raise RuntimeError("Invalid logo.svg")
image = QImage(256, 256, QImage.Format.Format_ARGB32_Premultiplied)
image.fill(Qt.transparent)
painter = QPainter(image)
svg.render(painter)
painter.end()
buffer = QBuffer()
buffer.open(QIODevice.WriteOnly)
if not image.save(buffer, "PNG"):
    raise RuntimeError("Could not render icon")
sizes = [(n, n) for n in (16, 24, 32, 48, 64, 128, 256)]
target = assets / "logo.ico"
Image.open(BytesIO(bytes(buffer.data()))).save(target, sizes=sizes)
with Image.open(target) as check:
    if check.ico.sizes() != set(sizes):
        raise RuntimeError("Incomplete icon file")
