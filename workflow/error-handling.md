# Adding Error Handling

## Pattern
- Raise typed errors in services via the error factory in `app/errors/error_factory.py`.
- Factory groups: `error_factory.auth.unauthorized()`, `error_factory.auth.forbidden()`, `error_factory.not_found('Resource')`, `error_factory.validation.generic()`.

## Constraints
- Global error handler in `app/middlewares/` catches all - no try/except in handlers.
- Error classes in `app/errors/` - check factory coverage before adding new ones.
