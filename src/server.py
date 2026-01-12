from __future__ import annotations

import json
import subprocess
from datetime import datetime
from typing import Any, Optional

from fastmcp import FastMCP

mcp = FastMCP("Apple Reminders MCP")

APPLE_SCRIPT_UTILS = r'''
on replace_text(find, replace, subject)
    set AppleScript's text item delimiters to find
    set parts to text items of subject
    set AppleScript's text item delimiters to replace
    set subject to parts as text
    set AppleScript's text item delimiters to ""
    return subject
end replace_text

on json_escape(t)
    if t is missing value then return ""
    set t to t as string
    set bs to character id 92
    set t to my replace_text(bs, bs & bs, t)
    set t to my replace_text(quote, bs & quote, t)
    set t to my replace_text(return, bs & "n", t)
    set t to my replace_text(linefeed, bs & "n", t)
    set t to my replace_text(tab, bs & "t", t)
    return t
end json_escape

on reminder_to_json(r)
    set rid to id of r
    set rname to name of r
    set rbody to body of r
    if rbody is missing value then set rbody to ""
    set rcompleted to completed of r
    set rpriority to priority of r
    set rlist to name of container of r
    set rduedate to due date of r
    if rduedate is missing value then
        set rdue to ""
    else
        set rdue to rduedate as string
    end if

    set itemJson to "{"
    set itemJson to itemJson & "\"id\":\"" & my json_escape(rid) & "\","
    set itemJson to itemJson & "\"title\":\"" & my json_escape(rname) & "\","
    set itemJson to itemJson & "\"notes\":\"" & my json_escape(rbody) & "\","
    set itemJson to itemJson & "\"due_date\":\"" & my json_escape(rdue) & "\","
    set itemJson to itemJson & "\"completed\":" & (rcompleted as string) & ","
    set itemJson to itemJson & "\"priority\":" & rpriority & ","
    set itemJson to itemJson & "\"list\":\"" & my json_escape(rlist) & "\""
    set itemJson to itemJson & "}"
    return itemJson
end reminder_to_json
'''

LIST_SCRIPT = APPLE_SCRIPT_UTILS + r'''
on run argv
    set listName to item 1 of argv
    set statusFilter to item 2 of argv
    set limitStr to item 3 of argv

    tell application "Reminders"
        if listName is not "" then
            if not (exists list listName) then return "[]"
            set targetList to list listName
            set rems to reminders in targetList
        else
            set rems to reminders
        end if

        if statusFilter is "completed" then
            set rems to rems whose completed is true
        else if statusFilter is "incomplete" then
            set rems to rems whose completed is false
        end if

        set out to "["
        set countOut to 0
        repeat with r in rems
            set itemJson to my reminder_to_json(r)
            if countOut > 0 then set out to out & ","
            set out to out & itemJson
            set countOut to countOut + 1
            if limitStr is not "" then
                set limitNum to limitStr as integer
                if countOut >= limitNum then exit repeat
            end if
        end repeat
        set out to out & "]"
    end tell

    return out
end run
'''

ADD_SCRIPT = APPLE_SCRIPT_UTILS + r'''
on run argv
    set titleText to item 1 of argv
    set listName to item 2 of argv
    set notesText to item 3 of argv
    set dueDateStr to item 4 of argv
    set priorityStr to item 5 of argv

    tell application "Reminders"
        if listName is not "" then
            if exists list listName then
                set targetList to list listName
            else
                set targetList to make new list with properties {name:listName}
            end if
        else
            set targetList to default list
        end if

        set newRem to make new reminder in targetList with properties {name:titleText}
        if notesText is not "" then set body of newRem to notesText
        if dueDateStr is not "" then set due date of newRem to date dueDateStr
        if priorityStr is not "" then set priority of newRem to priorityStr as integer

        return my reminder_to_json(newRem)
    end tell
end run
'''

EDIT_SCRIPT = APPLE_SCRIPT_UTILS + r'''
on run argv
    set reminderId to item 1 of argv
    set matchTitle to item 2 of argv
    set matchList to item 3 of argv
    set newTitle to item 4 of argv
    set newNotes to item 5 of argv
    set dueDateStr to item 6 of argv
    set completedStr to item 7 of argv
    set priorityStr to item 8 of argv
    set newList to item 9 of argv
    set clearDueDateStr to item 10 of argv
    set clearNotesStr to item 11 of argv

    tell application "Reminders"
        if reminderId is not "" then
            set matches to reminders whose id is reminderId
        else if matchTitle is not "" then
            if matchList is not "" then
                if not (exists list matchList) then
                    return "{\"matched\":0,\"error\":\"list not found\"}"
                end if
                set matches to reminders in list matchList whose name is matchTitle
            else
                set matches to reminders whose name is matchTitle
            end if
        else
            return "{\"matched\":0,\"error\":\"no identifier\"}"
        end if

        set matchCount to count of matches
        if matchCount is 0 then return "{\"matched\":0,\"error\":\"not found\"}"
        if matchCount > 1 then return "{\"matched\":" & matchCount & ",\"error\":\"multiple matches\"}"

        set r to item 1 of matches

        if newTitle is not "" then set name of r to newTitle
        if clearNotesStr is "true" then
            set body of r to ""
        else if newNotes is not "" then
            set body of r to newNotes
        end if

        if clearDueDateStr is "true" then
            set due date of r to missing value
        else if dueDateStr is not "" then
            set due date of r to date dueDateStr
        end if

        if completedStr is "true" then set completed of r to true
        if completedStr is "false" then set completed of r to false
        if priorityStr is not "" then set priority of r to priorityStr as integer

        if newList is not "" then
            if exists list newList then
                set targetList to list newList
            else
                set targetList to make new list with properties {name:newList}
            end if
            move r to targetList
        end if

        set resultJson to "{\"matched\":" & matchCount & ",\"reminder\":" & my reminder_to_json(r) & "}"
        return resultJson
    end tell
end run
'''


def run_osascript(script: str, args: list[str]) -> str:
    result = subprocess.run(
        ["osascript", "-"] + args,
        input=script,
        text=True,
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "osascript failed")
    return result.stdout.strip()


def parse_due_date(value: Optional[str]) -> str:
    if not value:
        return ""
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"

    dt: Optional[datetime] = None
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(raw, fmt)
                break
            except ValueError:
                continue

    if dt is None:
        raise ValueError("Unsupported due_date format. Use ISO like 2025-01-12 or 2025-01-12T14:30:00.")

    if dt.tzinfo is None:
        local_tz = datetime.now().astimezone().tzinfo
        dt = dt.replace(tzinfo=local_tz)
    else:
        dt = dt.astimezone()

    return dt.strftime("%a %b %d %H:%M:%S %Z %Y")


@mcp.tool
def list_reminders(
    list_name: Optional[str] = None,
    status: str = "incomplete",
    limit: Optional[int] = 50,
) -> dict[str, Any]:
    status_norm = status.lower().strip()
    if status_norm not in {"all", "completed", "incomplete"}:
        raise ValueError("status must be one of: all, completed, incomplete")

    limit_str = "" if limit is None else str(limit)
    output = run_osascript(LIST_SCRIPT, [list_name or "", status_norm, limit_str])
    data = json.loads(output) if output else []
    return {"reminders": data}


@mcp.tool
def add_reminder(
    title: str,
    list_name: Optional[str] = None,
    notes: Optional[str] = None,
    due_date: Optional[str] = None,
    priority: Optional[int] = None,
) -> dict[str, Any]:
    due_date_str = parse_due_date(due_date)
    priority_str = "" if priority is None else str(priority)
    output = run_osascript(
        ADD_SCRIPT,
        [title, list_name or "", notes or "", due_date_str, priority_str],
    )
    data = json.loads(output) if output else {}
    return {"reminder": data}


@mcp.tool
def edit_reminder(
    reminder_id: Optional[str] = None,
    match_title: Optional[str] = None,
    match_list: Optional[str] = None,
    new_title: Optional[str] = None,
    notes: Optional[str] = None,
    due_date: Optional[str] = None,
    completed: Optional[bool] = None,
    priority: Optional[int] = None,
    new_list: Optional[str] = None,
    clear_due_date: bool = False,
    clear_notes: bool = False,
) -> dict[str, Any]:
    if not reminder_id and not match_title:
        raise ValueError("Provide reminder_id or match_title to identify the reminder.")

    due_date_str = parse_due_date(due_date) if due_date else ""
    completed_str = "" if completed is None else ("true" if completed else "false")
    priority_str = "" if priority is None else str(priority)

    output = run_osascript(
        EDIT_SCRIPT,
        [
            reminder_id or "",
            match_title or "",
            match_list or "",
            new_title or "",
            notes or "",
            due_date_str,
            completed_str,
            priority_str,
            new_list or "",
            "true" if clear_due_date else "false",
            "true" if clear_notes else "false",
        ],
    )
    data = json.loads(output) if output else {}
    if isinstance(data, dict) and data.get("error"):
        raise ValueError(f"{data.get('error')}")
    return data


@mcp.tool
def complete_reminder(
    reminder_id: Optional[str] = None,
    match_title: Optional[str] = None,
    match_list: Optional[str] = None,
) -> dict[str, Any]:
    return edit_reminder(
        reminder_id=reminder_id,
        match_title=match_title,
        match_list=match_list,
        completed=True,
    )


if __name__ == "__main__":
    mcp.run()
