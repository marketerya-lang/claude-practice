"""검은 배경 효과 그림 → 밝기 기반 투명 webp (256px)."""
import glob, os
import numpy as np
from PIL import Image
for p in sorted(glob.glob(os.path.join(os.path.dirname(__file__), "../art/fx/*.png"))):
    im = np.asarray(Image.open(p).convert("RGB")).astype(np.float32) / 255
    a = im.max(axis=2)
    a = np.clip((a - 0.06) / 0.6, 0, 1) ** 0.9          # 어두운 배경 잡음 제거
    rgb = np.where(a[..., None] > 0, np.clip(im / np.maximum(a[..., None], 1e-3), 0, 1), 0)
    out = Image.fromarray((np.dstack([rgb, a]) * 255).astype(np.uint8), "RGBA")
    bb = out.getbbox()
    if bb:
        out = out.crop(bb)
    w, h = out.size; s = max(w, h)
    sq = Image.new("RGBA", (s, s)); sq.paste(out, ((s - w) // 2, (s - h) // 2))
    sq.resize((256, 256), Image.LANCZOS).save(p[:-4] + ".webp", quality=88)
    print(os.path.basename(p), "ok")
