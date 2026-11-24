# Project Instructions

## Environment

- Target hardware: Raspberry Pi 3 with GrovePi+.
- Target runtime: Python 3.7.3 on Raspberry Pi.
- Database: SQLite.
- Development: VS Code on Windows 11.

## Architecture

- Separate hardware access from application logic.
- Separate database operations from sensor reading.
- Prefer simple, maintainable solutions.
- Avoid unnecessary abstractions.
- Do not use cascading deletes in SQLite.
- Use UnitOfWork to manage database connections and transactions in production code.
- Define transaction boundaries at the application or orchestration level.
- Repositories must use the provided database connection and must not manage its lifecycle or transaction boundaries.
- Keep database-specific implementation details within the infrastructure layer.
- Keep application entry points focused on component initialization and orchestration.

## Testing

- Use pytest.
- Tests must never modify the production database.
- Prefer tests that run independently of Raspberry Pi hardware.
- Use a temporary SQLite database for integration tests.
- Mock hardware dependencies when needed.
- Preserve existing test coverage when refactoring.
- Add or update tests to cover new or changed behavior.
- Run the complete automated test suite after implementation.
- Report test results, including any failures or tests that could not be executed.

## Documentation

- Review project documentation whenever implementing changes.
- Update README.md and README.cs.md when changes affect documented functionality, architecture, configuration, installation, or usage.
- Review documentation in docs/ when the architecture or system behavior changes, and update affected content.
- Keep architecture diagrams aligned with the current implementation.
- Keep the English and Czech versions of README and docs/ consistent in content.
- Document implemented behavior, not planned functionality.
- Avoid unnecessary documentation changes.

## Workflow

- Analyze the existing code before making changes.
- Explain the proposed design and request approval before implementing it.
- Make small, focused changes.
- Do not modify unrelated files.
- Do not install packages without approval.
- Maintain compatibility with Python 3.7.3.
- Briefly explain important Python concepts when introducing new practices.
- Consult the user before making significant architectural decisions or deviating from the approved design.
- Do not commit or push changes without explicit approval.
- After implementation, summarize:
  - Changes made and affected files.
  - Test results.
  - Documentation updates.
  - Deviations from the approved design.
  - Known risks, limitations, and unresolved issues.