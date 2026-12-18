"""Recolour green chart lines to purple (the course design bans green); data are unchanged.

usage: python recolor_green.py IMAGE [IMAGE ...]
Pixels whose hue is green keep their saturation and brightness and get a purple hue,
so anti-aliased edges stay smooth. Nothing else in the image is touched.
"""
import sys

import matplotlib.colors as mcolors
import matplotlib.image as mpimg
import numpy as np

for path in sys.argv[1:]:
    img = mpimg.imread(path)
    rgb, alpha = img[..., :3], img[..., 3:] if img.shape[-1] == 4 else None
    hsv = mcolors.rgb_to_hsv(rgb)
    green = (hsv[..., 0] > 0.20) & (hsv[..., 0] < 0.50) & (hsv[..., 1] > 0.15)
    hsv[..., 0] = np.where(green, 0.76, hsv[..., 0])
    out = mcolors.hsv_to_rgb(hsv)
    if alpha is not None:
        out = np.concatenate([out, alpha], axis=-1)
    mpimg.imsave(path, np.clip(out, 0, 1))
    print(path.split("/")[-1], "green pixels recoloured:", int(green.sum()))
