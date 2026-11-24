# Global Constraints

These constraints apply to all scenarios. Project-specific rules in `CLAUDE.md`.

## Architecture
- Layers: handler -> service -> repository -> database/broker client
- Never skip layers
- Dependencies point down only; wired in one composition root (see DIP in `CORE_RULES.md`)

## Naming Conventions
- Modules: `snake_case` with a layer suffix (e.g. `message_handler.py`, `message_service.py`, `message_repository.py`)
- Classes: `PascalCase` (e.g. `MessageService`)
- Schemas (request/response models): `snake_case` module with `_schema` suffix, in `app/schemas/<feature>/`

## Error Handling
- Global error handler catches all - no try/except in handlers
- Services raise typed errors via the error factory
- Use `app/errors/error_factory.py` for all error creation

## Response Format
- One response helper shapes every success response - never build response dicts in handlers
- Handlers return responses; services and repositories never touch transport objects

## File Structure
- Handlers/routes: `app/routes/`
- Services: `app/services/`
- Repositories: `app/repositories/`
- Schemas: `app/schemas/<feature>/`
- Constants: `app/constants/`
- Config: `app/config/`
- Tests: `tests/` (mirrors `app/`)
