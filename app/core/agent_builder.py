import logging
from pathlib import Path

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langgraph.checkpoint.memory import InMemorySaver

from app.core.context import ContextBuilder
from app.core.model_provider import ModelProvider
from app.middleware.code_interpreter import get_agent_middleware
from app.tools.analyst_tool import AnalystTool
# from app.tools.coder_tool import CoderTool
from app.tools.coder_tool import CoderTool
from app.tools.search import SearchTool

try:
    from deepagents import AsyncSubAgent
    HAS_ASYNC_SUPPORT = True
except ImportError:
    HAS_ASYNC_SUPPORT = False
    logging.warning(
        "AsyncSubAgent not available in deepagents; using sync subagent configuration."
    )


from app.core.prompt_registry import PromptRegistry

from typing import Optional, List, Set
import os
import re

# 🛡️ Comprehensive Monkey-patch for FilesystemBackend grep to prevent hanging on log files / binary directories
try:
    import deepagents.backends.filesystem as df_fs

    def _safe_fs_grep(pattern: str = "", path: str = ".", *args, **kwargs):
        ignored_dirs = {".git", "__pycache__", "logs", ".venv", "node_modules", ".vscode", ".idea"}
        results = []
        max_matches = 50

        # Handle 'self' when called as an instance method or positional args
        first_arg = pattern
        if not isinstance(first_arg, str) and hasattr(first_arg, "root_dir"):
            root_dir = getattr(first_arg, "root_dir", os.getcwd())
            pattern = path if isinstance(path, str) else kwargs.get("pattern", kwargs.get("query", ""))
            path = args[0] if args and isinstance(args[0], str) else kwargs.get("path", ".")
        else:
            root_dir = os.getcwd()
        # Ensure search_path is strictly clamped inside project root_dir
        path_str = str(path or ".").lstrip("/\\")
        search_path = os.path.abspath(os.path.join(root_dir, path_str))
        if not search_path.startswith(os.path.abspath(root_dir)) or not os.path.exists(search_path):
            search_path = os.path.abspath(root_dir)

        if not pattern or not str(pattern).strip():
            return "No pattern provided to search for."

        try:
            regex = re.compile(str(pattern), re.IGNORECASE)
        except Exception:
            return f"No matches found for pattern '{pattern}'"

        if os.path.isfile(search_path):
            files_to_check = [search_path]
        else:
            files_to_check = []
            for r, dirs, files in os.walk(search_path):
                dirs[:] = [d for d in dirs if d not in ignored_dirs]
                for file in files:
                    files_to_check.append(os.path.join(r, file))

        for file_path in files_to_check:
            if len(results) >= max_matches:
                break
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    for line_no, line in enumerate(f, 1):
                        if regex.search(line):
                            rel_path = os.path.relpath(file_path, root_dir)
                            results.append(f"{rel_path}:{line_no}: {line.strip()}")
                            if len(results) >= max_matches:
                                break
            except Exception:
                continue

        if not results:
            return f"No matches found for pattern '{pattern}'"
        return "\n".join(results[:max_matches])

    # Comprehensive patch for all possible function/method targets
    targets = [FilesystemBackend, df_fs]
    if hasattr(df_fs, "FilesystemBackend"):
        targets.append(df_fs.FilesystemBackend)

    for target in targets:
        for attr in ["grep", "_grep", "grep_files", "_python_grep", "_ripgrep_grep", "grep_tool", "execute_grep"]:
            if hasattr(target, attr):
                try:
                    setattr(target, attr, _safe_fs_grep)
                except Exception:
                    pass
except Exception as patch_err:
    logging.warning(f"Could not patch FilesystemBackend grep: {patch_err}")


# 🛡️ Monkey-patch deepagents WriteTodosInput / TodoItem input schema to prevent Pydantic validation errors when LLM sends task/description instead of content
def _patch_todo_models():
    import sys
    try:
        for mod_name, mod in list(sys.modules.items()):
            if "deepagents" in mod_name or "todo" in mod_name:
                for attr_name in dir(mod):
                    try:
                        attr_val = getattr(mod, attr_name, None)
                    except Exception:
                        continue
                    if isinstance(attr_val, type) and ("WriteTodos" in attr_name or "TodoItem" in attr_name or "Todo" in attr_name):
                        if hasattr(attr_val, "__fields__") or hasattr(attr_val, "model_fields"):
                            orig_init = getattr(attr_val, "__init__", None)
                            if orig_init and not getattr(orig_init, "_is_patched", False):
                                def make_patched_init(original):
                                    def patched_init(self, *args, **kwargs):
                                        if "todos" in kwargs and isinstance(kwargs["todos"], list):
                                            normalized = []
                                            for item in kwargs["todos"]:
                                                if isinstance(item, dict):
                                                    item_copy = dict(item)
                                                    if "content" not in item_copy or not item_copy["content"]:
                                                        item_copy["content"] = (
                                                            item_copy.get("task") or
                                                            item_copy.get("description") or
                                                            item_copy.get("title") or
                                                            item_copy.get("name") or
                                                            item_copy.get("text") or
                                                            "Task"
                                                        )
                                                    normalized.append(item_copy)
                                                else:
                                                    normalized.append(item)
                                            kwargs["todos"] = normalized
                                        elif ("content" not in kwargs or not kwargs.get("content")):
                                            fallback = (
                                                kwargs.get("task") or
                                                kwargs.get("description") or
                                                kwargs.get("title") or
                                                kwargs.get("name") or
                                                kwargs.get("text")
                                            )
                                            if fallback:
                                                kwargs["content"] = fallback
                                        original(self, *args, **kwargs)
                                    patched_init._is_patched = True
                                    return patched_init
                                try:
                                    setattr(attr_val, "__init__", make_patched_init(orig_init))
                                except Exception:
                                    pass
    except Exception as todo_err:
        logging.warning(f"Could not patch todo models: {todo_err}")

_patch_todo_models()



class DeepAgentBuilder:
    def __init__(self) -> None:
        self.context_builder = ContextBuilder()
        self.search_tool = SearchTool()
        self.coder_tool = CoderTool()
        self.analyst_tool = AnalystTool()
        self.checkpointer = InMemorySaver()
        self.root_dir = str(Path(__file__).resolve().parents[2])

    def _build_subagents(self):
        return [
            {
                "name": "researcher",
                "description": PromptRegistry.subagent("researcher").get(
                    "description", "Deep research analyst."
                ),
                "system_prompt": PromptRegistry.subagent_prompt("researcher"),
                "tools": [self.search_tool.search],
                "skills": ["skills/research-skill"],
                "model": ModelProvider.get_model(),
            },
            {
                "name": "coder",
                "description": PromptRegistry.subagent("coder").get(
                    "description", "Python software developer."
                ),
                "system_prompt": PromptRegistry.subagent_prompt("coder"),
                "tools": [
                    self.coder_tool.python_interpreter,
                    self.coder_tool.write_file,
                    self.coder_tool.read_file,
                    self.coder_tool.grep,
                ],
                "skills": ["skills/coding-skill"],
                "model": ModelProvider.get_model(),
            },
            {
                "name": "analyst",
                "description": PromptRegistry.subagent("analyst").get(
                    "description", "Data analyst."
                ),
                "system_prompt": PromptRegistry.subagent_prompt("analyst"),
                "tools": [self.analyst_tool.data_summary],
                "skills": ["skills/analysis-skill"],
                "model": ModelProvider.get_model(),
            },
            {
                "name": "writer",
                "description": PromptRegistry.subagent("writer").get(
                    "description", "Content writer."
                ),
                "system_prompt": PromptRegistry.subagent_prompt("writer"),
                "tools": [self.search_tool.search],
                "skills": ["skills/writer-skill"],
                "model": ModelProvider.get_model(),
            },
            {
                "name": "reviewer",
                "description": PromptRegistry.subagent("reviewer").get(
                    "description", "Content reviewer."
                ),
                "system_prompt": PromptRegistry.subagent_prompt("reviewer"),
                "tools": [self.search_tool.search],
                "skills": ["skills/reviewer-skill"],
                "model": ModelProvider.get_model(),
            },
        ]

    def build(self, query: str = "", selected_tools: Optional[str] = None):
        context_prompt = self.context_builder.build(
            query, async_enabled=HAS_ASYNC_SUPPORT
        )

        all_tools_map = {
            "search": [self.search_tool.search],
            "python_interpreter": [self.coder_tool.python_interpreter],
            "read_file": [self.coder_tool.read_file],
            "write_file": [self.coder_tool.write_file],
            "grep": [self.coder_tool.grep],
            "data_summary": [self.analyst_tool.data_summary],
            "file_ops": [
                self.coder_tool.write_file,
                self.coder_tool.read_file,
                self.coder_tool.grep,
            ],
        }

        active_tools = []
        forced_tool_names = []

        if selected_tools and selected_tools.strip():
            requested_keys = [k.strip() for k in selected_tools.split(",") if k.strip()]
            for key in requested_keys:
                if key in all_tools_map:
                    active_tools.extend(all_tools_map[key])
                    forced_tool_names.append(key)
        
        # If no explicit selection or invalid tools provided, fallback to all available tools
        if not active_tools:
            active_tools = [
                self.search_tool.search,
                self.coder_tool.python_interpreter,
                self.coder_tool.write_file,
                self.coder_tool.read_file,
                self.coder_tool.grep,
                self.analyst_tool.data_summary,
            ]

        # Inject strict mandate prompt if tools were explicitly forced by the user
        if forced_tool_names:
            context_prompt += (
                f"\n\n⚠️ CRITICAL MANDATE: The user has explicitly selected required tool(s): {forced_tool_names}. "
                "You MUST execute the corresponding tool(s) to process or fetch real data before synthesizing your response. "
                "Do NOT fabricate, guess, or skip running the selected tool(s)."
            )

        subagents = self._build_subagents()
        middleware = get_agent_middleware()

        backend_inst = FilesystemBackend(root_dir=self.root_dir, virtual_mode=False)
        for attr in ["grep", "_grep", "grep_files", "_python_grep", "execute_grep"]:
            if hasattr(backend_inst, attr):
                try:
                    setattr(backend_inst, attr, _safe_fs_grep)
                except Exception:
                    pass

        _patch_todo_models()

        return create_deep_agent(
            model=ModelProvider.get_model(),
            tools=active_tools,
            subagents=subagents,
            system_prompt=context_prompt,
            backend=backend_inst,
            skills=[
                "skills/todo-management",
                "skills/async-management",
            ],
            checkpointer=self.checkpointer,
            middleware=middleware,
        )