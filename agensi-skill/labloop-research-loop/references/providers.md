# Optional local labloop CLI

The bundled `research_loop.py` is deterministic and does not read API keys. The full labloop Python CLI is optional and is not bundled in this skill.

If the user already has the labloop CLI installed and explicitly wants LLM-assisted hypothesis generation or analysis:

- DeepSeek: set the provider environment variable to `deepseek`, configure the API key only in the user's environment, and use the documented DeepSeek endpoint and model.
- Qwen or another OpenAI-compatible endpoint: configure the endpoint, model, and key only in the user's environment.
- Explicit endpoint/model values override provider defaults.

## Key handling rules

- Never paste an API key, token, or password into `SKILL.md`, a command, a plan, a result, or a report.
- Read credentials from the user's environment at runtime.
- Do not ask for a key for a service already covered by an Agensi tool.
- Do not silently replace an explicit LLM request with offline output.
- The experiment child process must not receive labloop or provider credential environment variables.