"""Simple, documented picture-quality measures."""
import numpy as np


def measure(image):
    """Measure an RGB PIL image on a gray copy whose long side is at most 512 pixels."""
    gray = image.convert("L")
    gray.thumbnail((512, 512))
    g = np.asarray(gray, dtype=float)
    laplacian = (g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4 * g[1:-1, 1:-1]
                 if min(g.shape) > 2 else np.zeros(1))
    return {"short_side": float(min(image.size)), "sharpness": float(laplacian.var()),
            "brightness": float(g.mean()), "contrast": float(g.std())}
