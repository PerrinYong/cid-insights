# Pulse

Glanceable market data for the macOS menu bar.

Pulse is a lightweight market-watching app, not a trading terminal. It solves exactly one problem: seeing how the symbols you care about are doing — and whether your positions are up or down — in the shortest possible time, without leaving what you're working on.

## Features

- Menu bar ticker with icon-only, pinned-symbol, or rotating-watchlist display.
- Watchlists for US stocks, Hong Kong stocks, China A-shares, cryptocurrencies, indices, and ETFs.
- Position tracking for quantity, cost basis, market value, daily P&L, and total P&L.
- Quote details and intraday, daily, weekly, and monthly charts.
- A multi-provider data layer routes providers per market, caches duplicate requests, and fails over when a provider is rate-limited or unavailable.
- Optional Longbridge connection upgrades supported markets to official real-time data.

## Privacy and analytics

Anonymous product-interaction analytics are enabled by default and can be disabled in settings. Pulse says it never adds watched symbols, watchlists, positions, quantities, cost bases, search text, market-data responses, Longbridge credentials, or other user-provided content to analytics events.

## Architecture

- PulseCore: pure Swift models, data providers, trading calendars, persistence, and refresh scheduler.
- PulseUI: shared SwiftUI components.
- PulseMac: macOS menu bar app.

All market data flows through a `QuoteProvider` protocol. Longbridge credentials are stored only in the local Keychain.

The repository is published under the MIT license.
