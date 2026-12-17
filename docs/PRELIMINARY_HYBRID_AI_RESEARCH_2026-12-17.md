# Agent Phone — Preliminary Hybrid AI Research Findings

**Research date:** 2026-12-17  
**Status:** Preliminary desk research; no live API credentials or benchmark runs used  
**Branch:** `research/hybrid-ai-benchmark`  
**Decision:** Shortlist for controlled evaluation only. No provider/runtime approved for production.

## Executive conclusion

The strongest practical route is to separate the model API from the coding-agent runtime:

- **Coding runtime shortlist:** OpenCode first, Kilo CLI second.
- **Hosted inference shortlist:** Groq and Google AI Studio/Gemini for controlled API tests; keep SambaNova and Cloudflare Workers AI as candidates only after their current official quota and tool-use terms are verified.
- **Freebuff:** evaluate as a standalone coding environment and study its agent framework/SDK, but do not treat its consumer free model catalogue as an API available to Agent Phone. A community MCP bridge exists, but its own report says headless SDK calls require a Codebuff API key and are not available through a free CLI login. This is third-party evidence, not an official Freebuff guarantee.
- **Architecture:** Agent Phone remains the durable control plane; coding runtimes are isolated workers; hosted APIs are interchangeable intelligence providers.

This is a research recommendation, not a measured performance ranking. No authenticated API calls, coding benchmark tasks or privacy review have been completed.

## Findings: coding runtimes

### 1. OpenCode — lead runtime candidate

Official documentation describes:
- `opencode run` for non-interactive scripted/CI execution.
- A background server that owns sessions, configuration, integrations, permissions and tool execution.
- A supported SDK for driving OpenCode from scripts, CI jobs and tools.
- Provider catalogue and custom OpenAI-compatible provider configuration.
- MCP server integration and permission controls.

Sources:
- https://opencode.ai/docs/cli/
- https://opencode.ai/docs/providers/
- https://opencode.ai/docs/mcp-servers/
- https://opencode.ai/

Why it leads: its headless invocation/server/SDK surfaces map more naturally to a durable Agent Phone job worker than an editor-only workflow.

Risks and checks:
- Test whether the SDK exposes the lifecycle, progress, cancellation, artifact and session APIs Agent Phone needs.
- Confirm exact permission semantics and whether all consequential operations can be held for Agent Phone approval.
- Do not expose OpenCode's own API directly to the public internet.
- Run in a disposable workspace/container with resource and network restrictions.
- Its broad provider support does not guarantee that every provider implements tools, streaming or usage reporting identically.

### 2. Kilo CLI — strong second candidate

Official CLI documentation lists:
- `kilo run` for non-interactive tasks.
- `kilo serve` for a headless server.
- `kilo acp` for Agent Client Protocol.
- `kilo models` and `kilo roll-call` for model discovery/connectivity and latency tests.
- `kilo stats` for usage/cost statistics.
- MCP support and per-tool allow/ask/deny permissions.

Official sandbox documentation says its OS sandbox restricts write locations and by default blocks outbound network access from model-originated commands. However, sandboxing is disabled by default, does not restrict filesystem reads, and currently has platform limitations. We must explicitly configure and test it; never assume it is active.

Sources:
- https://kilo.ai/docs/code-with-ai/platforms/cli
- https://kilo.ai/docs/automate/mcp/using-in-cli
- https://kilo.ai/docs/getting-started/settings/sandboxing

Why evaluate: good operational interface for automated jobs and model connectivity testing. It may also be useful as a benchmark harness independent of Agent Phone's own model adapter.

### 3. Freebuff — promising product/framework, not yet a confirmed free API

Official repository describes Freebuff as a multi-agent framework with tools and an SDK, plus desktop, CLI and browser products. Official MCP documentation describes local/remote MCP server connections, project trust, tool search/invocation and per-tool permissions.

Sources:
- https://github.com/CodebuffAI/freebuff
- https://docs.freebuff.page/mcp-servers/

Important distinction:
- Freebuff's included hosted models and consumer coding experience are not evidence of a public OpenAI-compatible inference endpoint.
- The framework/SDK may be embeddable, but its authentication, service entitlement, pricing and headless execution must be confirmed directly.
- A third-party community MCP bridge reports that Freebuff CLI login does not currently grant free headless SDK execution; it reports that SDK calls require a Codebuff API key. Treat this as an unverified third-party report and validate before relying on it: https://github.com/RNK-Enterprise/freebuff-mcp-server

Decision: keep Freebuff in the evaluation, but don't make Agent Phone depend on it until a supported, affordable programmatic integration is proven.

## Findings: hosted inference

### Groq — first free-tier API to test

Official rate-limit documentation lists account/model-specific limits and shows the free-plan table. The page currently includes, among other options, `openai/gpt-oss-120b` and `openai/gpt-oss-20b` at 10 requests/minute, 100 requests/day, 8K tokens/minute and 200K tokens/day. Exact quotas can vary by account and are shown in the console.

Source:
- https://console.groq.com/docs/rate-limits

Implications:
- Good candidate for a fast, low-cost API integration and repeatable benchmark.
- 100 requests/day and 8K TPM are not enough to assume unlimited autonomous coding. Multi-step agent loops can consume the quota quickly.
- Test tool-call argument correctness and multi-turn coding performance, not just raw response speed.
- Capture 429 handling, retry headers and usage where available.

### Google AI Studio / Gemini API — second hosted API to test

Official API documentation and AI Studio console must be used to verify model IDs, free-tier quotas, tool calling and data terms for the actual account before adoption:
- https://ai.google.dev/gemini-api/docs
- https://ai.google.dev/gemini-api/docs/rate-limits
- https://ai.google.dev/gemini-api/docs/pricing

Caution:
- Quotas are project/account/tier/model dependent and can change.
- A published free-tier limit is not a guarantee that a particular project will receive that capacity; inspect the actual AI Studio limits page.
- Do not send private code or client data until the applicable data terms are reviewed.

### Other candidates — hold pending verification

- SambaNova Cloud: https://docs.sambanova.ai/ — retain as a possible alternative, but do not call it a confirmed free tier until current official pricing, quotas and account eligibility are checked.
- Cloudflare Workers AI: https://developers.cloudflare.com/workers-ai/ — evaluate the account billing model, free allocation, model list, tool-use support and data terms. Do not assume it is unlimited or zero-cost.
- Hugging Face Inference Providers: https://huggingface.co/docs/inference-providers/ — useful discovery/routing option; quotas and billing may depend on the underlying provider.
- OpenRouter: https://openrouter.ai/docs — useful for model switching, but free model availability and rate limits can change. Treat free routes as opportunistic, not guaranteed infrastructure.

## Proposed first benchmark pairing

Use one runtime and two APIs first. Avoid spreading the benchmark effort too thin.

| Layer | First candidate | Second candidate | Reason |
|---|---|---|---|
| Coding runtime | OpenCode | Kilo CLI | Both have documented non-interactive/server/automation surfaces |
| Hosted model API | Groq | Gemini API | Both are practical API candidates; verify actual account quotas |
| External coding product | Freebuff | — | Evaluate SDK/MCP and privacy/entitlement separately |

Do not compare Freebuff consumer product experience against raw model API performance. Compare like with like:
- API benchmark: same prompt, tools, context, temperature and task.
- Runtime benchmark: same repository snapshot, task contract, filesystem/network restrictions and acceptance tests.
- End-to-end benchmark: Agent Phone dispatches a job, worker produces a patch, tests are independently run, and Agent Phone records/requests approval.

## Recommended next actions

1. **Verify official account-level API access.** User creates/uses provider accounts only if willing; never paste keys into chat. Record the model IDs and quota screens, not secrets.
2. **Inspect OpenCode SDK/server API and Kilo headless/ACP lifecycle.** Build a small integration proof in an isolated branch/workspace, not production.
3. **Create the benchmark fixture repository.** Synthetic codebase with known bug, scoped feature, tests, deliberately flawed patch and strict mock tools.
4. **Run three trials per coding task.** Capture complete diffs, test logs, latency, errors, token usage and quota.
5. **Review data terms.** Especially repository access, prompt retention, training, telemetry and third-party subprocessors.
6. **Publish a scorecard and architecture decision record.** Only then choose the default runtime and provider adapters.

## Proposed architecture decision (provisional)

- Agent Phone is the control plane and source of truth.
- OpenCode is the first coding-runtime proof of concept; Kilo is the independent comparison.
- Groq is the first API smoke-test candidate; Gemini is the second.
- Freebuff remains an optional external worker/product until its supported programmatic access and data terms are confirmed.
- No paid fallback by default.
- No provider key in frontend code.
- No direct public exposure of coding runtime endpoints.
- No worker may merge, deploy, publish, spend, delete or send external communications without Agent Phone policy and required owner approval.
- Every worker task must have an isolated workspace, bounded resources, timeout, checkpoint, cancellation and verified artifact.
- Provider/runtime can be replaced without losing Agent Phone memory, task state or audit records.

**No code, provider configuration, secrets, deployment, merge or production data were changed as part of this research.**
