# US13b - Authorised Live AI Integration

## Purpose

HeatShield supports an optional live LLM integration
using Groq alongside the existing mock and recorded
triage adapters.

The integration is intended exclusively for authorised
educational demonstrations using approved fictional data.

## Provider configuration

- Provider: Groq
- Tested model: openai/gpt-oss-20b
- Interface: REST API using requests
- Request timeout: 10 seconds
- Automatic retries: None
- Default live AI state: Disabled

## Environment variables

| Variable | Purpose |
| --- | --- |
| HEATSHIELD_LIVE_AI_ENABLED | Enables live AI when set to 1 |
| HEATSHIELD_FICTIONAL_DEMO | Enables fictional demonstrations when set to 1 |
| HEATSHIELD_LIVE_AI_API_KEY | Provider credential |
| HEATSHIELD_LIVE_AI_MODEL | Selected provider model |

Credentials must remain outside source control.
Never commit API keys or include them in screenshots.

## Architecture

The GroqTriageAdapter implements the existing triage
adapter interface and returns a shared TriageResult.

The Flask application selects the live adapter when
explicitly enabled and configured.

Missing credentials, unapproved payloads, provider
failures and invalid responses trigger the existing
deterministic mock fallback.

## Data protection

Only explicitly approved fictional area and description
combinations may be transmitted to Groq.

Requester names, database identifiers and other
personal fields are excluded from the provider payload.

Provider exception logging excludes raw exception
messages and credentials.

HTTP redirects are disabled.

## Operational safety

AI-generated category and priority values are validated.

Application-controlled summaries, rationales and support
options replace unrestricted generated clinical wording.

Existing urgent keywords enforce high operational
priority and prevent live centre recommendations
until staff review.

Centre recommendations otherwise use current application
availability rather than AI-generated centre identifiers.

All suggestions remain pending until an authorised
staff member makes a decision.

The live adapter cannot confirm bookings or independently
change confirmed support request fields.

## Provenance

Suggestions distinguish between:

- authored_fixture: deterministic mock output
- recorded_ai_output: previously recorded AI output
- live_ai_output: live AI-assisted output

Live output includes deterministic application safety
controls and is not an unmodified model response.

A database migration extends the provenance constraint.

## Verification results

- 13 operational safety and validation tests passed.
- 61 combined targeted regression tests passed.
- 323 Flask API regression tests passed.
- 28 final live AI automated tests passed.
- Ruff linting passed.
- Ruff formatting passed for 58 files.
- Mypy passed for 37 source files.
- Actual Groq authentication and model availability verified.
- Actual live adapter smoke test passed.
- Live Flask suggestion persistence verified.
- Pending human approval verified.
- Final live versus mock comparison passed.

The test counts overlap and must not be added together.

## Critical evaluation

The initial live response exceeded the application
support option length constraint.

Prompt refinement improved structural compliance,
but subsequent output still contained clinical wording.

Deterministic safety controls were therefore introduced
using test-driven development.

This demonstrates that valid structured AI output
does not necessarily constitute appropriate guidance.

## Known limitations

- Only an explicitly approved fictional scenario is
  currently supported for live transmission.
- Live model outputs may vary between requests.
- Keyword matching is not a clinical assessment.
- The request timeout is not a guaranteed total deadline.
- The mock adapter retains its existing behaviour.
- Application-wide emergency flag enforcement within
  the suggestion workflow requires separate team review.
- The urgent centre restriction is a conservative design
  decision requiring team review.
- The initial end-to-end smoke test passed its application
  assertions but encountered a temporary database cleanup
  import error afterwards.

HeatShield is an educational prototype, not a medical
or emergency response system.

## Human oversight

The existing US10e simulated emergency protocol remains
independent of live AI.

Staff retain final decision authority. AI suggestions
must never override established emergency procedures.
