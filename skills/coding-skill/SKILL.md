---
name: coding-skill
description: Expert instructions for writing, debugging, executing, and explaining Python code.
---

# coding-skill

## Overview
Use this skill when tasked with generating scripts, fixing bugs, or explaining complex code. Emphasizes clean code, PEP 8, error handling, and file system hygiene.

## Instructions
1. **Plan the Logic**: Before writing code, outline the algorithm or flow in pseudocode.
2. **Clean Code**: Use descriptive variable names and follow PEP 8 conventions.
3. **Error Handling**: Include try-catch blocks for I/O operations and API calls.
4. **Validation**: Use `python_interpreter` to verify syntax and output of functions before writing files.
5. **Documentation**: Each function should have a clear docstring explaining arguments and return values.
6. **File Management & Bulk File Generation**:
   - For single file edits or reads, use `write_file` and `read_file`.
   - **CRITICAL BATCH CREATION RULE**: When creating 2 or more files or bulk directories (e.g. 40 DSA problem files), NEVER call `write_file` sequentially. ALWAYS execute a single script via `python_interpreter` (using `os.makedirs` and file writing loops) to create all files in 1 execution step.
