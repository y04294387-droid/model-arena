"""生成 Model Arena 应用图标（PNG + ICO）。

设计：圆角方形渐变底 + 两个对话气泡（代表多模型对比）+ 中央 VS 标记。
"""
from __future__ import annotations

from PIL import Image, ImageDraw

SIZE = 512


def rounded_rect(draw, box, radius, fill):
    draw.rounded_rectangle(box, radius=radius, fill=fill)


def make_icon() -> Image.Image:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 圆角方形背景：蓝色渐变（顶部浅、底部深）
    for y in range(SIZE):
        t = y / SIZE
        r = int(59 + (37 - 59) * t)
        g = int(130 + (99 - 130) * t)
        b = int(246 + (235 - 246) * t)
        draw.line([(0, y), (SIZE, y)], fill=(r, g, b, 255))

    # 圆角遮罩
    mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, SIZE, SIZE], radius=110, fill=255)
    img.putalpha(mask)

    draw = ImageDraw.Draw(img)

    # 左气泡（模型 A）
    draw.rounded_rectangle([64, 176, 236, 348], radius=40, fill=(255, 255, 255, 235))
    draw.polygon([(110, 348), (150, 400), (178, 348)], fill=(255, 255, 255, 235))
    # 气泡内三条线
    for i, w in enumerate([120, 90, 105]):
        draw.rounded_rectangle([92, 212 + i * 38, 92 + w, 212 + i * 38 + 18],
                               radius=9, fill=(59, 130, 246, 200))

    # 右气泡（模型 B）
    draw.rounded_rectangle([276, 176, 448, 348], radius=40, fill=(255, 255, 255, 235))
    draw.polygon([(334, 348), (362, 400), (402, 348)], fill=(255, 255, 255, 235))
    for i, w in enumerate([95, 120, 90]):
        draw.rounded_rectangle([304, 212 + i * 38, 304 + w, 212 + i * 38 + 18],
                               radius=9, fill=(99, 102, 241, 210))

    # 中央 VS 徽标
    draw.ellipse([210, 202, 302, 294], fill=(255, 255, 255, 255))
    try:
        from PIL import ImageFont
        font = ImageFont.truetype("arialbd.ttf", 46)
    except Exception:
        font = ImageFont.load_default()
    # 用较粗字体绘制 VS
    bbox = draw.textbbox((0, 0), "VS", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((512 - tw) / 2, (512 - th) / 2 - 4), "VS", fill=(37, 99, 235, 255), font=font)

    return img


if __name__ == "__main__":
    icon = make_icon()
    icon.save("app/icon.png")
    # 生成多尺寸 ICO
    icon.save("app/icon.ico", format="ICO",
              sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("已生成 app/icon.png 与 app/icon.ico")
