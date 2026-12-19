<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/header-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/header-light.svg">
  <img alt="bycandid header" src="./assets/header-dark.svg" width="100%">
</picture>

Hi, I'm bycandid. I build end-to-end software and agent-driven workflows for real businesses, mostly to cut manual busywork and stop silent errors before they cost money.

Most of what I ship puts plain code in charge of state, billing, and APIs, and brings in LLM agents where judgment helps. When a workflow needs multiple steps, I set up custom harnesses using ICM, MCP servers, and local evals so the context stays small and a person can inspect every step.

## Curated systems

Most of these live in private repos or run directly for clients.

| System | Outcome | Stack |
| --- | --- | --- |
| Tax & e-invoicing guard | Catches invalid tax IDs at checkout before fines hit, and retries failed invoice syncs without losing orders | Python, FastAPI, Playwright, SQLite, Cloudflare |
| Local ad & offer simulator | Scores video ads and pricing offers on local hardware before spending media budget | Python, SQLite, SSE |
| Short-form video pipeline | Turns raw recordings into edited, published short-form clips on a self-hosted Linux box | Python, FFmpeg, VAAPI, systemd |
| CAD drafting bridge | Lets coding agents draft and inspect CAD drawings through MCP and AutoLISP | Python, MCP, AutoLISP, ezdxf |
| Client web & self-hosted infra | Ships production sites with low-cost email routing, self-hosted newsletters, and privacy-first analytics | Next.js, TypeScript, Brevo, Cloudflare |

## Stack

| Area | Tools |
| --- | --- |
| Core | ![Core](https://skillicons.dev/icons?i=py,ts,fastapi,nextjs,react,nodejs&perline=6) |
| Infra & Data | ![Infra](https://skillicons.dev/icons?i=linux,docker,cloudflare,sqlite,githubactions&perline=5) |
| Agents & Harnesses | `MCP` · `ICM (Interpretable Context Methodology)` · `Custom Agent Harnesses` · `Ollama / Local LLMs` · `Playwright` |
| Tinkering | ![Tinkering](https://skillicons.dev/icons?i=autocad,blender,lua,rust,pytorch&perline=5) |

## Activity

Updated daily through GitHub Actions. Includes aggregated activity from private repos without exposing their names.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/metrics-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/metrics-light.svg">
  <img alt="GitHub activity metrics" src="./assets/metrics-dark.svg" width="100%">
</picture>
