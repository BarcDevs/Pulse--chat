# Writing Tests

**Files:**
- Unit: `tests/<domain>/test_<file>.py`
- Integration (route): `tests/routes/test_<domain>.py`

## Constraints
- Unit tests use in-memory fakes of the repository protocols - never a real DB or broker.
- Route tests use the framework's test client with an authenticated-request helper (auth + CSRF where the API uses them).
- Cover happy path + all validation errors + auth failures.
- The same contract test suite runs against the real and the fake implementation of every repository.
