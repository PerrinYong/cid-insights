# Octopus official README extract

Source: https://raw.githubusercontent.com/Rvelamen/Octopus/main/README.md

Desktop AI Agent Framework · Multi-tentacle Collaboration

License: MIT

## Core modules

**🚀 One-Click Deploy**

No server, no YAML

- Double-click to install
- Embedded Python env
- Portable USB mode
- Data stays local

**🧩 Markdown Skills**

- Write `SKILL.md`
- MCP protocol support
- Git install extensions
- Hot-reload enabled

**🔄 Visual Workflow**

- Drag-and-drop editor
- 24 node types
- Version management
- Run trace & debug

**🤖 Visual SubAgent**

- GUI agent creator
- Isolated workspaces
- Auto task dispatch
- Own config & memory

**📚 Knowledge Base**

- Multi-format documents
- Markdown notes
- Notes Chat (scoped AI)
- AI-powered distillation

**⏰ Smart Tasks**

- SubAgent execution
- Cron/interval/once
- Survive restarts
- Access context

## Scheduled tasks

Not just notifications, but actual work:

- SubAgent Execution: Tasks run in isolated agents, performing real operations
- Flexible Scheduling: Support ISO time, interval seconds, Cron expressions
- Context Inheritance: Tasks can access session memory from creation time
- Persistent Storage: Tasks saved in SQLite, survive restarts
- Channel Delivery: Send task results to specific channels

## Requirements and technology

- Node.js >= 18
- Python >= 3.10

| Layer | Technology |
| --- | --- |
| Frontend | React 18 + Vite 5 |
| Backend | Python 3.10+ + FastAPI |
| Database | SQLite + SQLAlchemy |
| Desktop | Electron 28 |
