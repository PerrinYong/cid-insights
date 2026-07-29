# trans

Terminal AI translation tool powered by OpenAI-compatible APIs.

Pipe-friendly, zero-friction translation at your fingertips.

## Install

Homebrew is supported on macOS and Linux. The project can also be installed with:

`go install github.com/lian-yang/trans@latest`

## Usage

`trans "hello world"`

Pipe support:

`echo "The quick brown fox" | trans`

`cat README.md | trans`

The target language can be selected with `-t`. Contrast mode shows original and translation line by line. Streaming is auto-detected: streaming in a terminal and batch output in a pipe.

Configuration priority is CLI flags, environment variables, config file, then defaults. The tool supports OpenAI-compatible providers.

## Design Principles

- Pipe-first: stdout is clean text, errors go to stderr.
- Auto streaming: streams to terminal, batches for pipes.
- Zero SDK: raw net/http plus SSE parsing.
- Minimal dependencies: cobra plus the Go standard library.

License: MIT.
