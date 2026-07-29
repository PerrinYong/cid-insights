# Semaphore repository README

## Features

- **Drop and convert**: PNG / JPG / WebP / GIF — drag it into the browser and the ASCII lands **in milliseconds**
- **Nothing is uploaded**: pixels are sampled on a local `<canvas>`, and production ships `connect-src 'none'` so the page **cannot** phone home
- **Six charsets**: from classic luminance ramps to a **dithered 2×4 braille matrix** with 8× the pixel density
- **Live controls**: columns, brightness, contrast, invert, and green / grayscale / original color — **re-converted every frame**
- **Flexible export**: copy plain text, download `.txt` or `.png`, or generate a **share card** with the parameters baked in

## How It Works

```text
image ──▶ canvas sampling ──▶ luminance grid ──▶ character mapping ──▶ ASCII
            (cover crop)        (per-cell mean)    (ramps / braille)      └─▶ .txt / .png / share card
```

Vite 8 · TypeScript 7 (strict) · vanilla DOM, zero frameworks · Cloudflare Pages.

## License

Semaphore is open source under MIT, see [LICENSE](LICENSE). The ASCII art you make with it is yours — posters, readmes, merch, client work, anything.
