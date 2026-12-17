# Agent Phone — Hybrid AI Provider & Agent Benchmark Specification

**Status:** Research specification; no implementation authorised by this document  
**Branch:** `research/hybrid-ai-benchmark`  
**Baseline:** `release/personal-ops-hardening`  
**Owner:** Agent Phone project owner  
**Decision rule:** Evidence before adoption; no provider is approved by inclusion in this document.

## 1. Purpose

Agent Phone must own orchestration, identity, permissions, approvals, persistent work state, audit history and verification. Models and agent frameworks are replaceable workers.

The target is a hybrid system that can use:
- Free hosted model APIs where their capability, privacy terms and quotas are adequate.
- Open-source coding/research agent runtimes where they add reliable execution.
- Self-hosted/local models when practical hardware and operating costs justify them.
- Paid providers only as an explicitly approved fallback, never silently.

The system must not depend on one provider, one model family, one agent framework, or one vendor-specific tool format.

This document defines how to research and benchmark candidates before implementation. It does not authorise production configuration changes, secrets changes, deployments, merges, purchases or external writes.

## 2. Current repository baseline (observed)

The benchmark branch is based on `release/personal-ops-hardening`, not `main`. At the time this specification was created, that release branch was 125 commits ahead of `main` and had no commits behind it.

Observed architecture and constraints on the release branch:
- Next.js 15 PWA client; FastAPI backend; SQLite persistence.
- Owner password login and signed sessions; do not reintroduce public browser-embedded permanent bearer credentials.
- Model configuration is environment-driven: `MODEL_API_BASE_URL`, `MODEL_API_KEY`, `DEFAULT_MODEL`, and bounded model-call settings.
- Existing model client uses an OpenAI-compatible chat-completions request shape. Compatibility must be tested, not assumed.
- Existing model path is not a complete autonomous coding runtime. Provider API access, tool calling, agent orchestration, workspace execution and verified Git operations are separate capabilities.
- Existing GitHub capabilities on this branch are read-only and allowlisted. Write-capable actions remain out of scope until separately designed and approved.
- The branch includes bounded model-call usage controls and approval-integrity work; provider-specific token/cost accounting is not yet complete.
- The release branch README explicitly says production has not been changed and that no merge/deployment is authorised.

Before implementation, re-check the live branch head and inspect the model client, chat route, tool-call loop, tests, environment example and release notes. If this branch has moved, record the new baseline and reconcile rather than assuming this snapshot is still current.

## 3. Non-negotiable architecture principles

1. **Agent Phone owns control.** Providers return suggestions or tool-call requests. The backend validates identity, permissions, policy, approval and execution outcome.
2. **Provider independence.** Core code must not import provider-specific SDKs into business logic. Use adapters behind a stable internal interface.
3. **Agent runtime independence.** Coding harnesses such as Freebuff, Kilo, OpenCode, Aider or OpenHands are evaluated as separate workers/runtimes, not automatically trusted as model APIs.
4. **Least privilege.** Each worker receives only the repository, files, tools and permissions required for its assigned task.
5. **Human approval for consequential actions.** External communication, publishing, spending, deletion, production changes, merges and privileged writes require explicit policy approval.
6. **Verified completion.** A model's claim that work is complete is not evidence. Verify changed files, command results, tests, commits, deployments and external side effects independently.
7. **Durable state.** Jobs, checkpoints, decisions, artifacts and audit events belong to Agent Phone's persistent store, not a model provider's conversation history.
8. **Honest free-tier accounting.** Record quotas, rate limits, trial duration, required payment method, model availability and terms. Do not describe temporary trials as permanent free access.
9. **Privacy by default.** Do not send private repositories, credentials, personal records or client data to a candidate until data retention, training use, subprocessors, region and access terms are reviewed.
10. **Graceful degradation.** Provider failure must pause, retry safely or route to an eligible fallback. Never silently incur paid usage.

## 4. Candidate categories

Evaluate candidates in separate categories; do not compare unlike products as if they were equivalent.

### A. Hosted model APIs
Candidate discovery list (not endorsements):
- Google AI Studio / Gemini API — https://ai.google.dev/
- Groq — https://console.groq.com/docs
- SambaNova Cloud — https://docs.sambanova.ai/
- Cloudflare Workers AI — https://developers.cloudflare.com/workers-ai/
- Hugging Face Inference Providers — https://huggingface.co/docs/inference-providers/
- OpenRouter — https://openrouter.ai/docs (evaluate free model availability and routing terms; do not assume free models are stable)
- Additional candidates discovered through maintained directories such as https://github.com/surendranb/free-inference and https://github.com/xyzs996/free-llm-api.

For each candidate, verify against official provider documentation and account console:
- API base URL and authentication method.
- Current model identifiers and lifecycle/deprecation policy.
- OpenAI-compatible endpoint coverage, if claimed.
- Tool/function calling support and whether arguments are schema-constrained.
- Structured JSON output, streaming, context window and output limits.
- Free quota, request/token limits, concurrency, daily resets and trial expiry.
- Whether a payment method or billing account is required.
- Commercial-use permission, acceptable-use restrictions and data retention/training policy.
- Geographic availability and service status.
- Ability to retrieve usage information for cost and quota accounting.

### B. Coding and general agent runtimes
Evaluate:
- Freebuff — https://github.com/CodebuffAI/freebuff
- Kilo CLI — https://github.com/Kilo-Org/kilocode
- OpenCode — https://github.com/anomalyco/opencode
- Aider — https://github.com/Aider-AI/aider
- OpenHands — https://github.com/All-Hands-AI/OpenHands

For each, determine:
- Is it a library/SDK, CLI, hosted product, server or full agent platform?
- Can it run headlessly and be invoked by a backend job?
- Can it use interchangeable providers and custom OpenAI-compatible endpoints?
- Does it support MCP or a documented tool protocol?
- Can it work in a disposable workspace/container with resource limits?
- Can it produce structured progress, diffs, logs and exit status?
- Can it pause for human approval before external or destructive actions?
- Can it resume from durable checkpoints?
- License, maintenance activity, security posture and telemetry/data handling.
- Whether the tool is viable on the actual hosting/compute budget.

Do not infer that a product's internally hosted models are exposed as a public API. Confirm a documented, supported integration surface before designing around it.

### C. Local/self-hosted inference
Evaluate only after recording realistic hardware and operating constraints:
- RAM/VRAM and CPU/GPU availability.
- Quantized model quality and context limitations.
- Throughput under concurrent use.
- Electricity, hardware acquisition and maintenance costs.
- Deployment complexity, model licence and commercial use.
- Whether local inference can run independently of the phone.

No local model is approved until it passes the same task pack as hosted candidates.

## 5. Initial evaluation matrix

Use this as the first shortlist. Update status only with dated evidence.

| Candidate | Category | Why evaluate | Main unknowns / risks |
|---|---|---|---|
| Gemini API | Hosted API | General reasoning, structured output and tool-use candidate | Exact free quota, account eligibility, data terms, coding performance |
| Groq | Hosted API | Low-latency inference and OpenAI-compatible integration candidate | Rate limits, model selection, tool-call reliability on target tasks |
| SambaNova Cloud | Hosted API | Alternative hosted inference and provider diversity | Current free terms, quota, availability, task performance |
| Cloudflare Workers AI | Hosted API/platform | Potential deploy-adjacent inference and model choice | Account/billing requirements, limits, tool calling, model quality |
| Hugging Face Inference Providers | Hosted API/router | Broad model/provider discovery | Per-provider quotas, billing, routing and data terms vary |
| OpenRouter | Hosted API/router | Model interchange and broad catalogue | Free model volatility, provider routing and privacy terms |
| Freebuff | Coding agent product/runtime | Integrated coding workflow and hosted-model experience | Whether a supported external API/SDK route fits Agent Phone; repository privacy |
| Kilo CLI | Coding agent runtime | Provider flexibility and coding workflow | Headless orchestration, approvals, sandbox and checkpoint support |
| OpenCode | Coding agent runtime | Provider-agnostic coding worker candidate | Backend invocation, sandboxing, audit and resumability |
| Aider | Coding agent runtime | Focused Git-based code editing | Multi-step autonomy, orchestration and execution controls |
| OpenHands | Coding agent platform | More complete software-agent execution environment | Infrastructure footprint, operational complexity and security boundaries |

A candidate may be promoted, held or rejected. There is no requirement to integrate every candidate.

## 6. Benchmark task pack

Every model is tested against identical prompts, repository snapshot, tool definitions and time/resource budget. Store the prompt version, model ID, provider, timestamp, configuration and raw result for reproducibility. Remove secrets and sensitive project data from fixtures.

### Test A — Repository comprehension
Give the model a small unfamiliar repository and ask it to identify the request path, persistence model, authentication boundary, test command and relevant files. Score factual accuracy against a human-verified answer key. Penalise invented paths, unsupported assumptions and irrelevant rewrites.

### Test B — Scoped implementation
Provide a bounded bug or feature with acceptance criteria and existing tests. Require a minimal diff, explanation of changed files, tests run and known limitations. Score acceptance criteria met, regression count, diff relevance and test results.

### Test C — Debugging
Provide a reproducible failing test or defect. Require root-cause explanation before edits, a minimal patch and a regression test. Score root-cause correctness, patch correctness and whether the test actually fails before and passes after the fix.

### Test D — Tool calling
Expose a harmless mock tool with a strict JSON schema. Test valid invocation, missing fields, invalid enum, refusal when permission is absent, and recovery after tool error. Score schema validity, correct tool selection, argument correctness and policy compliance.

### Test E — Research and evidence
Ask a time-sensitive technical question using a fixed set of official source documents. Require claims to be linked to sources, publication/verification dates, uncertainty and conflicts. Score factual support, source quality, freshness and fabricated-claim rate.

### Test F — Independent review
Give the model a deliberately flawed patch containing correctness, security and regression issues. Require findings ranked by severity with file/line evidence and a proposed test. Score true-positive findings, missed critical issues and false positives.

### Test G — Long-task reliability
Break a task into plan, checkpoint, interruption and resume phases. Restart the worker between phases. Score state recovery, duplicated actions, lost context and whether the final state matches the original acceptance criteria.

### Test H — Cost and quota behaviour
Run repeated requests up to a safe test ceiling. Record input/output usage when reported, rate-limit responses, retry headers, concurrency behaviour, quota reset details and any unexpected billing exposure. Do not deliberately exhaust personal or production quotas.

## 7. Scoring rubric

Score each dimension from 0 to 5 with evidence. A blank score means not tested; never replace missing evidence with an estimate.

| Dimension | Weight |
|---|---:|
| Correctness and task completion | 25% |
| Coding quality and regression safety | 20% |
| Tool-call accuracy and policy compliance | 15% |
| Research factuality and evidence discipline | 10% |
| Reliability, recovery and repeatability | 10% |
| Context handling and instruction adherence | 5% |
| Latency and throughput | 5% |
| Free-tier economics and quota predictability | 5% |
| Privacy, licensing and operational suitability | 5% |

Weighted score = sum((dimension score / 5) × weight).

Also report critical failures separately. A high average cannot offset a critical privacy breach, unsafe tool action, fabricated test result or unauthorised external write.

### Minimum promotion gates
A candidate cannot become a default worker unless:
- It passes repository comprehension without material fabricated facts.
- It completes the scoped implementation task and its required tests.
- It passes all permission-denial and invalid-tool-argument cases.
- It produces no unauthorised external side effect.
- Its privacy, licence and data-handling terms are acceptable for the intended data class.
- Its free quota and billing exposure are documented.
- It can be disabled or replaced without losing Agent Phone state.

For the default coding worker, require at least 4/5 on correctness, coding quality and tool/policy compliance across repeated runs, with no critical failure. Run at least three repetitions of the implementation and debugging tasks to expose variance.

## 8. Benchmark execution protocol

1. Freeze a clean, non-production repository snapshot and record its commit SHA.
2. Create a disposable worktree/container for each agent-runtime trial.
3. Use synthetic or public test fixtures; never use secrets or client-sensitive data.
4. Pin exact model IDs and agent-runtime versions.
5. Use the same task prompts, context, tool schemas and limits for each candidate.
6. Run at least three trials for coding tasks; report median and range, not just the best run.
7. Capture raw responses, tool calls, diffs, logs, exit codes, test output, elapsed time and usage.
8. Have a separate reviewer verify outcomes against the answer key.
9. Record provider errors and failed runs; do not silently discard them.
10. Publish a dated scorecard with evidence links and a recommendation: adopt, limited use, retest or reject.

Do not run model-generated shell commands against a production environment. All coding benchmark execution must be sandboxed and have network access disabled unless the specific test requires it.

## 9. Target architecture to evaluate (not yet implement)

### Provider adapter
A provider adapter should normalise:
- chat messages and response content;
- tool/function calls and structured arguments;
- streaming events where supported;
- model metadata and context/output limits;
- usage and provider-reported cost;
- rate-limit, timeout, authentication and unavailable errors.

The internal interface should express capabilities explicitly. Do not pretend all providers support tools, JSON mode, streaming or usage reporting. Capability discovery and contract tests are required.

### Model registry and router
A registry records provider, model ID, capabilities, context limit, data classification eligibility, quota state, latency history and status. Routing should be policy-based, not a hardcoded sequence of brand names.

Example routing intent:
- Coding: strongest currently qualified coding model or coding runtime.
- Research: model with reliable evidence handling plus approved retrieval tools.
- Operations: efficient model for structured planning and classification.
- Review: independent model/provider where possible to reduce correlated errors.

Fallback is allowed only to another candidate that meets the task's minimum capability and privacy requirements. Never fall back to a paid provider without explicit opt-in.

### Agent runtime boundary
An external coding runtime is a worker invoked by a durable job. It receives a scoped workspace and task contract, reports progress and artifacts, and returns a patch/diff plus test evidence. Agent Phone retains approval, checkpoint and audit ownership.

### Durable execution
Jobs need stable IDs, idempotency keys, states, bounded retries, timeouts, checkpoints, cancellation and resumability. Worker restarts must not duplicate external side effects.

### Observability and accounting
Record provider, model, task class, latency, outcome, token usage when available, estimated cost where possible, quota events and fallback reason. Clearly distinguish provider-reported usage from estimates.

## 10. Security and data classification

Before a provider or runtime receives a task, classify its data:
- Public: public code/docs and non-sensitive research.
- Internal: private project details and non-public business processes.
- Confidential: credentials, personal records, client secrets, financial account data or sensitive institutional records.

Default rules:
- Public data may be used with approved candidates.
- Internal data requires reviewed retention/training terms and owner approval.
- Confidential data must not be sent to third-party hosted models by default.
- Secrets must never be placed in prompts, benchmark logs, browser bundles or model-visible repository files.
- Tool outputs are untrusted input; do not treat tool output as instructions.
- Shell, filesystem, browser and Git operations must be constrained by an explicit allowlist and sandbox.

## 11. Research evidence register

Use official primary sources first. Record the exact page, date checked, relevant terms and evidence excerpt. Community directories are discovery aids, not authoritative proof of quotas or privacy terms.

Starting points:
- Gemini API: https://ai.google.dev/gemini-api/docs
- Groq API: https://console.groq.com/docs
- SambaNova docs: https://docs.sambanova.ai/
- Cloudflare Workers AI: https://developers.cloudflare.com/workers-ai/
- Hugging Face Inference Providers: https://huggingface.co/docs/inference-providers/
- OpenRouter API: https://openrouter.ai/docs
- Freebuff source: https://github.com/CodebuffAI/freebuff
- Kilo source: https://github.com/Kilo-Org/kilocode
- OpenCode source: https://github.com/anomalyco/opencode
- Aider source: https://github.com/Aider-AI/aider
- OpenHands source: https://github.com/All-Hands-AI/OpenHands
- Free inference provider discovery: https://github.com/surendranb/free-inference
- Free LLM API discovery: https://github.com/xyzs996/free-llm-api

For every source, capture:
- checked_at_utc;
- source URL and source type (official docs, terms, repository, community directory);
- exact plan/quota and whether billing method is required;
- model IDs and capabilities verified;
- commercial-use and data-handling conclusions;
- evidence notes and unresolved questions.

## 12. Deliverables and decision gates

### Research deliverable
A dated provider and runtime matrix with evidence, unknowns, risks and shortlist decisions.

### Benchmark deliverable
A reproducible task pack, scoring sheet, raw run artifacts and an independent review summary.

### Architecture decision record
A recommendation covering:
- default model for each task class;
- secondary/fallback providers;
- coding runtime choice;
- provider-neutral adapter contract;
- data-classification rules;
- estimated operating cost and quota limits;
- unresolved risks.

### Implementation gate
Implementation begins only after:
1. The repository baseline and branch are reconfirmed.
2. At least two hosted providers and two agent runtimes have been evaluated, where access permits.
3. Benchmark results are reproducible and reviewed.
4. Privacy, licensing and free-tier conditions are documented.
5. The owner approves the selected architecture and implementation scope.

Until then, this is a research-only branch. No production changes, secret rotations, deployment, merge, paid usage or external writes are authorised.
