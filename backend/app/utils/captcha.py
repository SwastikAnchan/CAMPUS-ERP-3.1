import base64
from io import BytesIO
import secrets

from PIL import Image, ImageDraw, ImageFont


def generate_captcha_challenge() -> tuple[str, str, str]:
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    answer = "".join(secrets.choice(alphabet) for _ in range(5))
    image = Image.new("RGB", (160, 50), "#f1f5f9")
    draw = ImageDraw.Draw(image)
    for _ in range(8):
        points = [(secrets.randbelow(160), secrets.randbelow(50)) for _ in range(2)]
        draw.line(points, fill="#a5b4d0", width=1)
    font = ImageFont.load_default(size=28)
    for index, character in enumerate(answer):
        draw.text((12 + 28 * index, 5 + secrets.randbelow(10)), character, font=font, fill="#172554")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    encoded_image = base64.b64encode(buffer.getvalue()).decode()
    return secrets.token_urlsafe(24), answer, "data:image/png;base64," + encoded_image
