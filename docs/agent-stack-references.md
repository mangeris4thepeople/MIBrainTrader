# MIBrain: agent stack references

Saved 2026-12-29 from an X post listing eight open-source layers for multi-agent systems. Notes come from web searches that day; recheck versions and licenses before adopting anything.

Project home: github.com/mangeris4thepeople/MIBrainTrader

## The eight layers

| # | Layer | Repo | Status and notes |
|---|-------|------|------------------|
| 1 | Agent swarms | github.com/ruvnet/ruflo (formerly claude-flow) | Multi-agent layer on top of Claude Code. Third-party, very frequent releases, some features alpha, feature counts differ between listings |
| 2 | Agent harness | github.com/NousResearch/hermes-agent | MIT. A complete agent runtime (skills, memory files, child agents, SQLite task board, messaging gateway), not a library to embed |
| 3 | Parallel execution | github.com/max-sixty/worktrunk | Rust CLI over git worktrees so several coding agents work without overwriting each other |
| 4 | Agent communication | github.com/a2aproject/A2A | Linux Foundation protocol, v1.0 stable, 150+ supporting orgs (vendor-reported). For agents across vendors or companies; complements MCP |
| 5 | Persistent memory | github.com/mem0ai/mem0 | Apache-2.0 to self-host; hosted platform is metered with a free tier |
| 6 | Model routing | github.com/BerriAI/litellm | Three security events in 2026: March supply-chain compromise (v1.82.7 and v1.82.8), Oct 21 poisoned release v1.107.0, Dec 18 five proxy advisories (two critical). Pin versions and read the advisories first |
| 7 | Sandboxed execution | github.com/e2b-dev/E2B | Apache-2.0. Hosted sandboxes billed per second, one-time $100 credit |
| 8 | Agent observability | github.com/Arize-ai/phoenix | Elastic License 2.0: free to self-host, not OSI open source. OpenTelemetry tracing, runs on SQLite or Postgres |

## Workflow pattern from the post

1. Agent 01 breaks down the objective
2. Agent 02 researches
3. Agent 03 executes
4. Agent 04 verifies
5. Agent 05 merges into a final deliverable

Advice from the post: start with 3 agents, automate one real task, scale from there.

## Recommendation for everyday bot builds before MIBrain launches

Keep the pattern, not the frameworks.

- **Use now:** a three-step plan, execute, verify loop inside whatever already runs the bot. No new dependency.
- **Add when a bot needs it:** tracing (Phoenix, self-hosted) once a bot misbehaves and the logs don't explain why; memory (mem0, or a plain table in the existing Postgres) once a bot must remember a customer between conversations.
- **Hold for MIBrain:** Ruflo, Hermes, A2A, E2B. They solve many-agent, cross-vendor or code-running problems that a single-purpose bot doesn't have.
- **Avoid for now:** LiteLLM, until the December advisories are patched and a pinned version is chosen. A hosted gateway covers routing in the meantime.
