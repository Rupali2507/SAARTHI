# Development Failure Log

## SQLite database locked

Possible cause:
Multiple processes are accessing the same SQLite database.

Things to check:
- Stop duplicate backend processes.
- Check whether another process is holding the database.
- Restart the backend.

## Task Pack loading fails

Possible causes:
- Invalid JSON syntax.
- Missing required fields.
- Invalid step references in supplied assets.
- Incorrect field types.

Check the JSON file and validate it before loading.

## Task Session returns 404

Possible causes:
- Worker ID does not exist.
- Worker is inactive.
- Task pack identifier or version does not exist.
- Task pack is inactive.

Check the worker and task pack records.

## API returns 422

Possible cause:
The request body does not match the Pydantic schema.

Check required field names and data types in Swagger.

## Tests fail with database errors

Check that:
- Tests use an isolated SQLite database.
- SQLModel metadata is initialized.
- All models are imported before creating tables.
- Database dependency overrides are cleared after tests.
# Failure log

| Date | Input (said) | Expected | Actual | Cause | Fixed? |
|---|---|---|---|---|---|
| 2026-12-25 | pressure paanch bar hai | ...bar hai | Pressure 5 bar hair | Groq large-v3 misheard "hai" | No |
