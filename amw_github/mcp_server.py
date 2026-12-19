"""The upstream side: this service as a registered AMW MCP tool server.

AMW governs a tool call by dispatching it, once, to a registered upstream
MCP tool. This module is that upstream for the tool `github.engine_review`:
when AMW dispatches a governed call to the service's POST /mcp endpoint,
the review actually runs here — behind AMW, not beside it.

Supported JSON-RPC methods: initialize, ping, tools/list, tools/call.
Notifications (no id) are acknowledged with no body.
"""
from __future__ import annotations

from . import __version__

TOOL_NAME = "github.engine_review"

TOOL = {
    "name": TOOL_NAME,
    "description": "Run the Agent Middleware Engine Review Pass on one pull "
                   "request head and report the verdict as a GitHub check run.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "repo": {"type": "string", "description": "owner/name"},
            "pr": {"type": "integer"},
            "head_sha": {"type": "string"},
            "installation_id": {"type": "integer"},
        },
        "required": ["repo", "pr", "head_sha"],
    },
}


def _result(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id,
            "error": {"code": code, "message": message}}


def run_engine_review(arguments: dict, engine, github=None) -> dict:
    """Execute one review. Returns the tools/call structured result."""
    repo = arguments.get("repo", "")
    pr = int(arguments.get("pr", 0))
    head_sha = arguments.get("head_sha", "")
    verdict = engine.review(repo, pr, head_sha)

    check_run_id = None
    if github is not None:
        run = github.create_check_run(repo, head_sha)
        check_run_id = run.get("id")
        github.complete_check_run(repo, check_run_id, verdict["conclusion"],
                                  verdict["summary"])
    return {
        "content": [{"type": "text", "text": verdict["summary"]}],
        "structuredContent": {
            "conclusion": verdict["conclusion"],
            "summary": verdict["summary"],
            "check_run_id": check_run_id,
            "repo": repo,
            "pr": pr,
            "head_sha": head_sha,
        },
        "isError": False,
    }


def handle_mcp(payload: dict, engine, github=None):
    """Handle one JSON-RPC payload. Returns a response dict, or None for
    notifications (which must not be answered)."""
    method = payload.get("method", "")
    req_id = payload.get("id")
    if req_id is None:  # notification, e.g. notifications/initialized
        return None

    if method == "initialize":
        return _result(req_id, {
            "protocolVersion": "2025-03-26",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "amw-github-integration",
                           "version": __version__},
        })
    if method == "ping":
        return _result(req_id, {})
    if method == "tools/list":
        return _result(req_id, {"tools": [TOOL]})
    if method == "tools/call":
        params = payload.get("params") or {}
        if params.get("name") != TOOL_NAME:
            return _error(req_id, -32602,
                          f"unknown tool: {params.get('name')!r}")
        arguments = params.get("arguments") or {}
        if not arguments.get("repo") or not arguments.get("head_sha"):
            return _error(req_id, -32602, "repo and head_sha are required")
        return _result(req_id, run_engine_review(arguments, engine, github))
    return _error(req_id, -32601, f"method not found: {method}")
