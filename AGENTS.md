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

## Testing
- Use pytest.
- Tests must never modify the production database.
- Prefer tests that run independently of Raspberry Pi hardware.
- Use a temporary SQLite database for integration tests.
- Mock hardware dependencies when needed.

## Workflow
- Analyze the existing code before making changes.
- Explain the proposed design and request approval before implementing it.
- Make small, focused changes.
- Do not modify unrelated files.
- Do not install packages without approval.
- Maintain compatibility with Python 3.7.3.
- Briefly explain important Python concepts when introducing new practices.
