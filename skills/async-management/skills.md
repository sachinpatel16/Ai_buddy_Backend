---
name: async-management
description: Specific instructions for managing background tasks and asynchronous subagent lifecycles.
---

# async-management

## Overview
Use this skill when performing long-running or resource-intensive tasks that do not require an immediate blocking response. It covers task launching, status polling, and interrupt management.

## Instructions
1. **Identify Candidates**: Any task that takes more than 10 seconds or involves extensive web research or complex data analysis should be considered for background execution.
2. **Launch with `start_async_task`**: Clearly state the task description and instructions to the subagent. Inform the user of the Task ID immediately.
3. **Return Control**: After launching a task, do NOT block. Provide a summary of what's happening and ask the user if they'd like to perform other actions or wait.
4. **List & Monitor**: Use `list_async_tasks` to check for completed operations during idle time or when requested.
5. **Report & Integrate**: When a task is successful, fetch and summarize the output. If it fails, report the error and propose a correction.
6. **Cancellation**: If a task is no longer needed, cancel it promptly to save resources.
