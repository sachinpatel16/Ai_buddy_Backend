---
name: todo-management
description: Manage structured TODO lists, prioritize tasks, and track project progress.
---

# todo-management

## Overview
Use this skill when the user asks to create a task list, organize their work, or break down a project into actionable steps.

## Instructions
1. **Understand Goals**: Identify the main objective of the tasks being created.
2. **Break Down Tasks**: Decompose large goals into small, manageable items.
3. **Prioritize**: Sort tasks by importance or urgency (High, Medium, Low).
4. **Structured Format**: Always present TODO lists in a clear checkbox format (`- [ ] Task`).
5. **Update as Needed**: Modify the list as progress updates are provided.
6. **Tool Parameter Schema**: When calling `write_todos`, each item in the `todos` array MUST be an object with the exact keys:
   - `content` (string): The task description. (CRITICAL: Do NOT use 'task', 'description', or 'title'—you MUST name this field `content`!)
   - `status` (string): 'pending', 'in_progress', or 'completed'.
   Example: `write_todos(todos=[{"content": "Generate 40 DSA problem files", "status": "in_progress"}])`
