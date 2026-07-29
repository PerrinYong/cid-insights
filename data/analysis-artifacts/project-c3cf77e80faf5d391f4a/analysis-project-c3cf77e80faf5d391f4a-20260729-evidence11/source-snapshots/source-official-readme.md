# PlotCraft

AI-powered vector graphics generator for scientific papers · Sandboxed rendering · Publication-ready

Describe your figure in natural language. PlotCraft calls an LLM to generate matplotlib code, executes it in an isolated sandbox on the backend, and produces SVG vector graphics.

## Workflow

1. You describe your figure in one sentence.
2. The backend calls your configured LLM to generate matplotlib Python code.
3. The code runs in an isolated subprocess sandbox — forced Agg backend, no network, 60s timeout, and an import blacklist.
4. The rendered `output.svg` streams back to the frontend for inline preview — downloadable, editable, re-renderable.
5. Every session (prompt + code + SVG) is persisted to local SQLite history.

## Key features

- Eight built-in templates: line with error bars, grouped bar, scatter and regression, box and violin, heatmap, radar, dual-axis line, and Kaplan-Meier survival.
- API keys are Fernet-encrypted before storage in local SQLite; the frontend receives only a masked key.
- OpenAI-compatible and Gemini providers can be configured from the UI.
- Modified generated code can be re-rendered without another LLM call.

## Tech stack

- Backend: FastAPI, Pydantic, aiosqlite, cryptography, openai, google-genai
- Rendering: matplotlib, numpy, pandas, scipy
- Frontend: React, TypeScript, Vite, Tailwind, CodeMirror
- Storage: SQLite

## Intended use and limits

Good for individual researchers, graduate students, postdocs, lab-internal self-hosting, and teaching. The README says it is not suitable for enterprise multi-user scenarios requiring compliance audit trails, or for interactive 3D and large-scale WebGL rendering.
