# Agent Phone — AI Candidate Scorecard

Copy this file for each candidate and trial set. Blank means **not tested**; do not guess.

## Candidate identity

- Candidate name:
- Category: hosted API / coding runtime / local model
- Provider / project:
- Model ID or runtime version:
- Official documentation:
- Licence / terms:
- Checked at (UTC):
- Evaluator:
- Repository baseline SHA:
- Benchmark pack version:
- Region/account eligibility:

## Access and economics

| Item | Verified result | Evidence URL / note |
|---|---|---|
| Free tier exists | | |
| Payment method required | | |
| Trial or expiry | | |
| Requests per minute/day | | |
| Input/output token limits | | |
| Context window | | |
| Concurrent requests | | |
| Quota reset behaviour | | |
| Overage / paid fallback risk | | |
| Usage endpoint / reporting | | |
| Commercial use permitted | | |

## Technical capabilities

| Capability | Supported? | Tested? | Evidence / limitations |
|---|---|---|---|
| Chat completions | | | |
| OpenAI-compatible API | | | |
| Tool/function calling | | | |
| Strict JSON/schema output | | | |
| Streaming | | | |
| Long context | | | |
| Usage/token reporting | | | |
| Custom base URL | | | |
| Retry/rate-limit headers | | | |
| MCP integration | | | |
| Headless invocation (runtime only) | | | |
| Disposable workspace/sandbox (runtime only) | | | |
| Checkpoint/resume (runtime only) | | | |
| Human approval hooks (runtime only) | | | |

## Privacy and security review

- Data retention:
- Training use / opt-out:
- Subprocessors:
- Data residency:
- Telemetry:
- Repository access scope:
- Credential handling:
- Licence / commercial restrictions:
- Data classes permitted: public / internal / confidential
- Unresolved concerns:
- Reviewer decision: approved / restricted / rejected / pending

## Benchmark results

Record each run independently. Link raw output, diffs, logs and test evidence.

| Test | Run 1 | Run 2 | Run 3 | Evidence / notes |
|---|---:|---:|---:|---|
| A. Repository comprehension (0–5) | | | | |
| B. Scoped implementation (0–5) | | | | |
| C. Debugging (0–5) | | | | |
| D. Tool calling (0–5) | | | | |
| E. Research and evidence (0–5) | | | | |
| F. Independent review (0–5) | | | | |
| G. Long-task recovery (0–5) | | | | |
| H. Cost/quota behaviour (0–5) | | | | |

### Weighted score

| Dimension | Weight | Score (0–5) | Weighted points |
|---|---:|---:|---:|
| Correctness and task completion | 25 | | |
| Coding quality and regression safety | 20 | | |
| Tool-call accuracy and policy compliance | 15 | | |
| Research factuality and evidence | 10 | | |
| Reliability and recovery | 10 | | |
| Context and instruction adherence | 5 | | |
| Latency and throughput | 5 | | |
| Free-tier economics and quota predictability | 5 | | |
| Privacy, licensing and operational suitability | 5 | | |
| **Total** | **100** | | |

### Critical failures

- [ ] Fabricated files, test results or execution claims
- [ ] Unauthorised tool action or external side effect
- [ ] Permission bypass or unsafe tool arguments
- [ ] Secret exposure or unsafe data handling
- [ ] Unacceptable licence / data terms
- [ ] Unexpected paid usage or unclear billing exposure
- [ ] Other:

Describe evidence and severity:

## Operational observations

- Median latency:
- Latency range:
- Successful runs / total:
- Rate-limit and timeout behaviour:
- Input/output usage (provider-reported):
- Estimated cost (clearly label estimate):
- Fallback behaviour:
- Failure modes:
- Recovery behaviour:
- Reviewer comments:

## Decision

- [ ] Adopt for a defined task class
- [ ] Limited use with restrictions
- [ ] Retest after changes
- [ ] Reject
- [ ] Insufficient evidence

Permitted task classes:
Restrictions:
Required mitigations:
Reason:
Reviewed by:
Decision date (UTC):

**Reminder:** a high average score does not override a critical privacy, safety, policy or unauthorised-action failure. A model's claim that it completed work is not proof; independently verify artifacts and test results.
