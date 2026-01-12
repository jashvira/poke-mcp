# Apple Reminders MCP (Poke)

This MCP server lets Poke control Apple Reminders on macOS via AppleScript.

## Setup

```bash
cd /Users/jashvira/code/poke-mcp
uv venv
source .venv/bin/activate
uv sync
python src/server.py
```

The server runs at `http://localhost:8000/mcp` (Streamable HTTP).

## Poke connection

Expose the server so Poke can reach it (e.g., ngrok or Tailscale), then add the `/mcp` endpoint in Poke settings.

## Permissions

The first time you run it, macOS will prompt for Automation permissions for Reminders. Allow access.

## Tools

- `list_reminders(list_name?, status?, limit?)`
- `add_reminder(title, list_name?, notes?, due_date?, priority?)`
- `edit_reminder(reminder_id?, match_title?, match_list?, new_title?, notes?, due_date?, completed?, priority?, new_list?, clear_due_date?, clear_notes?)`
- `complete_reminder(reminder_id?, match_title?, match_list?)`

## Due date format

Use ISO-like strings, for example:

- `2025-01-12`
- `2025-01-12 14:30`
- `2025-01-12T14:30:00`
- `2025-01-12T14:30:00-05:00`

## Notes

- If multiple reminders match by title, `edit_reminder` will ask you to use an ID instead.
- To clear a due date or notes, use `clear_due_date=true` or `clear_notes=true`.
