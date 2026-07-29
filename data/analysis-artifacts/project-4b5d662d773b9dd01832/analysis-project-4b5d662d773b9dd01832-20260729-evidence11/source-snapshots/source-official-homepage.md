# Semaphore

Image to ASCII art

A free image to ASCII converter that runs on your device — open the tool and drop a photo. Nothing is uploaded. Tune charset, density and color, then paste the ASCII art into a terminal, README, chat, or comment.

## How the image to ASCII converter works

Three steps, all local. Your browser samples the image on a canvas, maps luminance to characters, and redraws live as you tweak parameters.

01 drop an image

png · jpg · webp · gif — decoded locally by your browser, never uploaded to a server.

02 tune the ASCII

six charsets from classic ramps to braille dots; adjust columns, brightness, contrast, invert and color.

03 export anywhere

copy plain text, download a .txt, render a .png, or build a share card with the settings printed on it.

## Image to ASCII without uploading

Semaphore never uploads the image. Pixels are read on a local canvas; conversion, preview and export stay inside the tab.

Production ships Content-Security-Policy: connect-src 'none', so the page cannot open a fetch, XHR or WebSocket.

Once the static files and font are cached, the image to ASCII pipeline keeps working without a network.
