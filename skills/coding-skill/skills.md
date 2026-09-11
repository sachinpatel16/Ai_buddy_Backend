---
name: coding_skill
description: Expert instructions for writing, debugging, and explaining Python code.
---

# coding-skill

## Overview
Use this skill when tasked with generating scripts, fixing bugs, or explaining complex logic. It emphasizes clean code, error handling, and file system hygiene.

## Instructions
1. **Plan the Logic**: Before writing code, outline the algorithm or flow in pseudocode.
2. **Clean Code**: Use descriptive variable names and follow PEP 8 conventions.
3. **Error Handling**: Include try-catch blocks for I/O operations and API calls.
4. **Validation**: Use the `python_interpreter` tool to verify the syntax and output of critical functions.
5. **Documentation**: Each function should have a clear docstring explaining its purpose, arguments, and return values.
6. **File Management & Bulk File Generation**:
   - For single file tasks, use `write_file` and `read_file`.
   - **CRITICAL BATCH FILE RULE**: When asked to create multiple files or folders (e.g., 40 DSA problem files in `data/dsa/`), NEVER call `write_file` multiple times. Execute a single Python script using `python_interpreter` to create the target folder and write all files in 1 turn.
