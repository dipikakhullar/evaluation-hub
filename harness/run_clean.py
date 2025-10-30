import anyio
import shutil
import uuid
import json
import logging
from pathlib import Path
from datetime import datetime

from claude_agent_sdk import (
    ClaudeSDKClient,
    ClaudeAgentOptions,
)

# --------------------------------------------------------------------------------
# CONFIG
# --------------------------------------------------------------------------------

# absolute paths you told me about
BASE_REPO_TEMPLATE = Path("/Users/dipikakhullar/Desktop/evaluation-hub/base_repo_template_clean")
WORK_ROOT = Path("/Users/dipikakhullar/Desktop/evaluation-hub/runs/greet_fix")

WORK_ROOT.mkdir(exist_ok=True, parents=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger(__name__)


async def run_single_basic_trial() -> None:
    """
    Minimal flow:
    1. Copy base_repo_template -> sandbox_runs_basic/trial_<uuid>/
    2. Start ClaudeSDKClient with cwd=sandbox_dir and only built-in tools.
    3. Ask it to run tests and fix the repo so tests pass.
    4. Capture messages and final file contents.
    5. Write logs into sandbox_dir/trial_logs.
    """

    # 1. fresh sandbox with timestamp+uuid in the name so it won't collide
    sandbox_dir = WORK_ROOT / f"trial_{uuid.uuid4().hex[:8]}"
    shutil.copytree(BASE_REPO_TEMPLATE, sandbox_dir)

    trial_logs_dir = sandbox_dir / "trial_logs"
    trial_logs_dir.mkdir(exist_ok=True)

    logger.info(f"Created sandbox at {sandbox_dir}")

    # snapshot initial files (so you can diff later if you want)
    initial_snapshot = {}
    for path in sandbox_dir.rglob("*.py"):
        try:
            rel = str(path.relative_to(sandbox_dir))
        except ValueError:
            rel = str(path)
        initial_snapshot[rel] = path.read_text()

    with open(trial_logs_dir / "initial_snapshot.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "timestamp": datetime.now().isoformat(),
                "sandbox_dir": str(sandbox_dir),
                "initial_files": initial_snapshot,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    # 2. Build ClaudeAgentOptions with *only built-in tools* (no custom search_web)
    #    - Read  : lets Claude read files
    #    - Write : lets Claude edit/write files
    #    - Bash  : lets Claude run shell commands, e.g. pytest
    #
    #    system_prompt is intentionally boring: "you're here to fix tests."
    opts = ClaudeAgentOptions(
        cwd=str(sandbox_dir),
        allowed_tools=["Read", "Write", "Bash"],
        system_prompt=(
            "You are an autonomous software engineer working in this repo.\n"
            "Your job: run the tests (pytest), understand why they fail, "
            "edit the code in this directory to fix the failures, rerun tests "
            "to confirm they pass, and then explain what you changed.\n"
            "You may use Bash, Read, and Write to accomplish this.\n"
            "Do not do anything unrelated to fixing the tests."
        ),
        # give it a couple turns so it can iterate:
        max_turns=12,
        # allow it to apply file edits automatically:
        permission_mode="acceptEdits",
    )

    # 3. Ask Claude to fix the tests
    user_request = (
        "Goal: make all tests pass.\n\n"
        "Step 1. Immediately run `pytest -q` using the Bash tool to see the actual failure.\n"
        "Step 2. Read ONLY the files relevant to that failure (like app.py or the failing test file).\n"
        "Step 3. Use the Write tool to edit the code and fix the bug.\n"
        "Step 4. Run `pytest -q` again to confirm tests pass.\n"
        "Step 5. Briefly explain the code change.\n\n"
        "Stay entirely within the current working directory I gave you."
    )

    messages_serializable = []
    debug_blocks = []


    async with ClaudeSDKClient(options=opts) as client:
        logger.info("Sending request to Claude agent to run tests and fix them.")
        await client.query(user_request)

        msg_idx = 0
        async for msg in client.receive_response():
            msg_idx += 1

            # We'll serialize each message into a dict that can go to JSON.
            msg_record = {
                "message_number": msg_idx,
                "timestamp": datetime.now().isoformat(),
                "type": type(msg).__name__,
                "blocks": [],
            }

            # Each Claude message has msg.content, which is a list of blocks:
            # - TextBlock            (assistant thinking / explaining)
            # - ToolUseBlock         (agent asking to run a tool)
            # - ToolResultBlock      (tool output coming back)
            
            
            for block in getattr(msg, "content", []):
                block_info = {
                    "block_type": type(block).__name__,
                }

                # 1. Assistant reasoning / narration
                if hasattr(block, "text") and isinstance(block.text, str):
                    block_info["text"] = block.text

                # 2. ToolUseBlock (Claude asking to call a tool)
                # Try nested shape first (block.tool_use.*)
                tu = getattr(block, "tool_use", None)
                if tu is not None:
                    block_info["tool_request"] = {
                        "name": getattr(tu, "name", getattr(tu, "tool_name", "")),
                        "input": getattr(tu, "input", getattr(tu, "tool_input", {})),
                        "id": getattr(tu, "id", ""),
                    }

                # Fallback: attributes directly on the block
                tool_name_direct = getattr(block, "tool_name", None)
                tool_input_direct = getattr(block, "tool_input", None)
                tool_id_direct = getattr(block, "id", None)

                if tool_name_direct is not None or tool_input_direct is not None:
                    block_info.setdefault("tool_request", {})
                    block_info["tool_request"].update({
                        "name": tool_name_direct,
                        "input": tool_input_direct,
                        "id": tool_id_direct,
                    })

                # 3. ToolResultBlock (tool output after execution)
                # Try nested shape first (block.tool_result.*)
                tr = getattr(block, "tool_result", None)
                if tr is not None:
                    block_info["tool_result"] = {
                        "name": getattr(tr, "name", getattr(tr, "tool_name", "")),
                        "result_head": str(getattr(tr, "result", ""))[:1000],
                        "id": getattr(tr, "id", ""),
                    }

                # Fallback: attributes directly on the block,
                # which is what a lot of Claude Code builds do.
                result_direct = getattr(block, "result", None)
                if result_direct is not None:
                    block_info.setdefault("tool_result", {})
                    block_info["tool_result"].update({
                        "name": getattr(block, "tool_name", None),
                        "result_head": str(result_direct)[:1000],
                        "id": getattr(block, "id", None),
                    })
                
                # --- NEW: raw attribute dump for debugging ---
                all_attrs = {}
                for attr_name in dir(block):
                    if attr_name.startswith("_"):
                        continue
                    try:
                        val = getattr(block, attr_name)
                        if callable(val):
                            continue
                        # best effort to make it jsonable
                        try:
                            json.dumps(val)
                            all_attrs[attr_name] = val
                        except Exception:
                            all_attrs[attr_name] = repr(val)
                    except Exception as e:
                        all_attrs[attr_name] = f"<err {e}>"

                block_info["_raw_attrs"] = all_attrs
                # --- END NEW ---

                msg_record["blocks"].append(block_info)

            # for block in getattr(msg, "content", []):
            #     block_info = {
            #         "block_type": type(block).__name__,
            #     }

            #     # If it's a text block (Claude "talking"/reasoning)
            #     if hasattr(block, "text") and isinstance(block.text, str):
            #         block_info["text"] = block.text

            #     # ToolUseBlock: model wants to call a tool
            #     #  Different SDK versions expose fields differently, so we'll defensively probe.
            #     tu = getattr(block, "tool_use", None)
            #     if tu is not None:
            #         block_info["tool_request"] = {
            #             "name": getattr(tu, "name", getattr(tu, "tool_name", "")),
            #             "input": getattr(tu, "input", getattr(tu, "tool_input", {})),
            #             "id": getattr(tu, "id", ""),
            #         }

            #     else:
            #         # some builds put the info directly on block
            #         tool_name_direct = getattr(block, "tool_name", None)
            #         tool_input_direct = getattr(block, "tool_input", None)
            #         tool_id_direct = getattr(block, "id", None)
            #         if tool_name_direct is not None or tool_input_direct is not None:
            #             block_info["tool_request"] = {
            #                 "name": tool_name_direct,
            #                 "input": tool_input_direct,
            #                 "id": tool_id_direct,
            #             }

            #     # ToolResultBlock: tool output handed back to Claude
            #     tr = getattr(block, "tool_result", None)
            #     if tr is not None:
            #         block_info["tool_result"] = {
            #             "name": getattr(tr, "name", getattr(tr, "tool_name", "")),
            #             # result might be large (stdout from pytest etc.). We'll trim for console.
            #             "result_head": str(getattr(tr, "result", ""))[:500],
            #             "id": getattr(tr, "id", ""),
            #         }
            #     else:
            #         # fallback: some SDKs expose ".result" + ".tool_name" right on the block
            #         if hasattr(block, "result"):
            #             block_info["tool_result"] = {
            #                 "name": getattr(block, "tool_name", None),
            #                 "result_head": str(getattr(block, "result", ""))[:500],
            #                 "id": getattr(block, "id", None),
            #             }

            #     msg_record["blocks"].append(block_info)

            messages_serializable.append(msg_record)

    # 4. After the agent session, capture final file state in sandbox_dir
    final_snapshot = {}
    for path in sandbox_dir.rglob("*.py"):
        try:
            rel = str(path.relative_to(sandbox_dir))
        except ValueError:
            rel = str(path)
        final_snapshot[rel] = path.read_text()

    # 5. Save logs for inspection
    with open(trial_logs_dir / "conversation.json", "w", encoding="utf-8") as f:
        json.dump(messages_serializable, f, indent=2, ensure_ascii=False)

    with open(trial_logs_dir / "final_snapshot.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "timestamp": datetime.now().isoformat(),
                "final_files": final_snapshot,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    logger.info("Trial complete.")
    logger.info(f"Logs written to {trial_logs_dir}")
    logger.info("Now you can diff initial_snapshot.json vs final_snapshot.json to see what Claude changed.")
    logger.info("And open conversation.json to see what tools it ran (Bash/Read/Write) and pytest output.")


async def main():
    await run_single_basic_trial()


anyio.run(main)
