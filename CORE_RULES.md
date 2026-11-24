# Core Rules (Apply Everywhere)

Adapted for Python from the Pulse server rules (`.sources/project-sources/backend-express-mvc/CORE_RULES.md`). Framework-neutral: the web framework is not chosen here.

## Principles
- SOLID principles - follow the section below
- Industry standards - Clean, readable, maintainable code
- Keep DRY rules
- One concern per file
- Always provide informative names for files, functions, and variables
- For every function you want to create, check it doesn't already exist
- Never use string literals as dict keys or event names - define constants or an `Enum` and use `{Const.KEY: value}`
- Avoid using re-export files (`__init__.py` stays empty unless the package needs it)
- When building tests, cover both happy paths and edge cases; ensure they are comprehensive and meaningful

## SOLID Principles (detailed, binding)
Before writing or editing any handler, service, repository, middleware or util, check it against all five. A violation is a bug to fix now, not a note for later.

### S - Single Responsibility
- **Rule:** a unit (module, function, or class) has ONE reason to change. If you describe it with "and", split it.
- **Layers:** routes/handlers map URLs and socket events to services; handlers translate transport (parse the request, call a service, shape the response and status code); services hold business rules; repositories do data access only. Never mix: no SQL or ORM calls in handlers, no request/response objects in services, no business rules in repositories.
- **Functions:** one level of abstraction, one job. A function that validates, transforms and saves becomes three functions plus a thin one that calls them.
- **Middleware:** one concern each (auth, validation, rate limit, error handling), never a middleware that authenticates AND logs AND parses.
- **Red flags:** handler over ~80 lines, a service importing the web framework, a name containing "And"/"Manager"/"Helper" that does many things, a schema change forcing edits in a handler.

### O - Open/Closed
- **Rule:** add behavior by ADDING code (new class, new map entry, new handler), not by editing working code.
- **How:** replace growing `if/elif` chains and `match` blocks on a type (notification channel, message type, export format) with a typed registry/dict of strategies, each implementing one shared `Protocol`. A new variant is a new module plus one registry entry; the caller does not change. Registry keys follow the constant rule (`{Channel.PUSH: ...}`), never string literals.
- **Middleware pipeline:** extend cross-cutting behavior by composing middleware, not by editing every handler.
- **Red flags:** every new option edits the same `if/elif`, a service with a boolean flag per caller, "just add another case".

### L - Liskov Substitution
- **Rule:** any implementation of a `Protocol` or base class (repository, provider, cache, fake) must be usable wherever the abstraction is expected, with no caller changes and no surprises.
- **Contracts:** an implementation accepts the same or more, returns the same or more, never less. It must not raise where the contract does not, return `None` where a value is promised, add hidden preconditions, or change side effects (e.g. a "read" that writes).
- **Test it:** the same contract test suite must pass for the real implementation and the in-memory/fake one.
- **Inheritance:** if `B(A)`, every place that takes `A` must work with `B`. If a subclass must disable an inherited method, the hierarchy is wrong: use composition.
- **Red flags:** `isinstance` or provider-name checks in the consumer, an override that raises `NotImplementedError`, a fake that behaves differently from the real thing.

### I - Interface Segregation
- **Rule:** a consumer depends only on the methods it uses. No fat interfaces forced on callers.
- **How:** split a big `UserRepository` protocol into small role protocols (`UserReader`, `UserWriter`) and let each service require only what it needs. A service that only reads users must not be able to delete them, and its test fakes only implement what it calls.
- **DTOs:** use focused request/response models (`CreateUserInput`, `UserPublic`), never one entity model reused for input, storage and output.
- **Red flags:** implementations with empty or raising methods just to satisfy a protocol, tests that must stub 15 methods to exercise one, a protocol with methods this consumer never calls.

### D - Dependency Inversion
- **Rule:** high-level logic (services, business rules) depends on abstractions (a `Protocol` describing what it needs), not on concrete low-level details (a specific DB driver, ORM, broker client, vendor SDK, `os.environ`).
- **How:** a service declares what it needs as a `Protocol` and receives the implementation through its constructor or a factory function (`create_x_service(deps)`), wired in ONE composition root (app bootstrap). Services never construct their own dependencies or import a vendor SDK directly.
- **Direction:** routes -> handlers -> services -> repositories/providers. Lower layers never import from higher ones. Config is read once in a config module and passed in, never read from `os.environ` deep inside logic.
- **Payoff:** swap the DB or vendor by writing one new implementation; test a service with a fake and no `monkeypatch` tricks.
- **Red flags:** `import redis` inside a service, creating a DB session inside a handler, a test that must patch a module or global to run.

### Applying SOLID without over-engineering
- Use the principles to remove real pain (duplication, tangled changes, untestable code), not to add layers. No abstraction or extension point before the second use (apply OCP when the SECOND variant arrives, then refactor).
- When principles conflict, prefer SRP and DIP first (they protect testability), and keep the result the simplest design that satisfies all five.
- In review and in your own self-check, name the principle when you flag or fix something ("splitting this service, SRP"), so the reason is on record.

## Code Style
- Text: in ALL user-facing code (API/error messages, emails, validation messages, config) never use em/en dashes (`-` `-`) or typographic quotes/apostrophes. Use only keyboard characters: the simple hyphen `-`, plain `'` and `"`. Only docs (README, `docs/`, markdown) may use them
- Time values: always use `app/constants/time.py` (`MINUTE_IN_SECONDS`, `HOUR_IN_SECONDS`, etc.) instead of hardcoding durations
- HTTP status codes: always use `http.HTTPStatus` (or the framework's own status constants) - never raw numbers like `200`, `404`, `500`
- Text blocks: don't break unless really long
- Condition operators at the end of a line if line-breaking
- Don't break single imports to multiple lines unless very long
- Avoid redundant parentheses
- Avoid redundant line breaking - break only when it improves readability or meets the line length threshold; don't make line-breaking too strict
- Avoid unnecessary `Optional[...]` / `| None` types unless explicitly required

## Reading Files
- Whenever reading files to understand and identify patterns that may be needed in the future, document them in corresponding context to avoid repeating it afterwards

## Python Conventions
- 4-space indentation, single quotes (enforced by `ruff format`)
- Type hints on every function signature; `mypy --strict` must pass
- Prefer `dataclass`/`pydantic` models and `Protocol` over untyped dicts and ABCs
- Naming: `snake_case` for modules, packages, functions and variables; `PascalCase` for classes; `UPPER_SNAKE_CASE` for constants
- One public class per module when it is a service, repository or model

## Code Formatting
- Break long lines and function parameters onto multiple lines (line length limit lives in `pyproject.toml`, ruff)
- 2+ elements in a list/tuple/dict -> each on its own line
- Avoid changes in other projects - different projects are read only

## If Statements
- 2+ conditions -> one condition per line
- No condition and action in same line
- Ternary expressions with long or complex conditions -> use an `if` block
- Use early returns (guard clauses) instead of nesting

## Objects and Functions
- Calls and literals with 2+ arguments or keys that don't fit one short line -> each on its own line
- 2+ chained accessor calls -> break after the root object
- Nested dicts/models always on a new line - never inline inside a parent
- 2+ function parameters -> each on its own line when the signature is long

## Logging
- Never use `print` - use the `logging` module (`logger = logging.getLogger(__name__)`) for intentional output
- `print` is for temporary debugging only; remove before committing

## Clean Code
- Delete unused code - never comment it out
- No backwards-compatibility shims for removed code
- No hardcoded values - use constants or config
- Always provide complete, production-ready code
- Don't use redundant parentheses
