# Semaphore

Turn any image into ASCII art, right in your browser — no upload, no account.

Features:

- Drop PNG, JPG, WebP or GIF images into the browser and convert them to ASCII.
- Pixels are sampled on a local canvas. The production site ships `connect-src 'none'`, so the page cannot send fetch, XHR or WebSocket requests.
- Six character sets range from classic luminance ramps to a dithered 2×4 braille matrix with eight times the pixel density.
- Live controls include columns, brightness, contrast, invert and color modes.
- Export options include copying plain text, downloading `.txt` or `.png`, and generating a share card.

The public repository is licensed under MIT. It uses Vite and TypeScript and provides unit tests and a production build command.

The README says the site has no backend API, analytics scripts, cookies or third-party requests; the font is self-hosted.

Source: https://github.com/can4hou6joeng4/Semaphore
Captured from the official public README and repository metadata. Only product-relevant text is retained.
