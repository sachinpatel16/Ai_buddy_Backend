---
name: todo_management
description: Manage structured TODO lists, prioritize tasks, and track project progress.
---

# todo-management

## Overview
Use this skill when the user asks to create a task list, organize their day, or break down a project into actionable steps.

## Instructions
1. **Understand Goals**: Identify the main objective of the tasks being created.
2. **Break Down Tasks**: Decompose large goals into small, manageable items.
3. **Prioritize**: Sort tasks by importance or urgency (e.g., High, Medium, Low).
4. **Structured Format**: Always present TODO lists in a clear, checkbox-style format (e.g., - [ ] Task).
5. **Update as Needed**: If the user provides updates, modify the list to reflect progress.
6. **Tool Parameter Schema**: When invoking `write_todos`, each item in the `todos` list MUST strictly have `content` (string) and `status` ('pending'|'in_progress'|'completed'). Never use 'task', 'description', or 'title' in place of `content`.

## Example Prompts
- "Create a TODO list for my morning routine."
- "Break down my 'New Marketing Campaign' project into 10 tasks."
- "Help me prioritize these 5 pending items."
