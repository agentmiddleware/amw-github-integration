"""Pull-request event handling: claim once -> authorize once -> review -> receipt."""
from __future__ import annotations

from .amw_client import idempotency_key_for

TRIGGER_ACTIONS = {"opened", "synchronize", "reopened", "ready_for_review"}


class NullReviewEngine:
    """Default engine: performs no review of its own.

    A real review engine (the Engine Review Pass) plugs in by implementing
    review(repo, pr_number, head_sha) -> {"conclusion": ..., "summary": ...}.
    Until one is configured the check completes as `neutral`, never a
    fabricated PASS.
    """

    name = "none"

    def review(self, repo: str, pr_number: int, head_sha: str) -> dict:
        return {
            "conclusion": "neutral",
            "summary": "No review engine configured. AMW authorized this run "
                       "exactly once; configure a review engine to produce a verdict.",
        }


def handle_pull_request(payload: dict, delivery_id: str, store, amw_backend,
                        github=None, engine=None) -> dict:
    action = payload.get("action", "")
    pr = payload.get("pull_request") or {}
    repo = (payload.get("repository") or {}).get("full_name", "")
    pr_number = pr.get("number") or payload.get("number") or 0
    head_sha = ((pr.get("head") or {}).get("sha")) or ""

    if action not in TRIGGER_ACTIONS:
        return {"status": "ignored", "reason": f"action={action}", "repo": repo}

    # Exactly-once gate #1: one claim per GitHub delivery.
    if not store.claim(delivery_id):
        return {"status": "duplicate", "delivery_id": delivery_id, "repo": repo,
                "pr": pr_number}

    # Exactly-once gate #2: one AMW authorization per logical action on this
    # PR head — the key is a pure function of the work (installation, repo,
    # PR, head SHA, action), never of the delivery GUID, so a redelivery
    # under a new GUID still maps to the same authorization.
    installation_id = (payload.get("installation") or {}).get("id", 0)
    idem = idempotency_key_for(installation_id, repo, pr_number, head_sha)
    receipt = amw_backend.authorize(
        idempotency_key=idem,
        action={"type": "engine_review", "repo": repo, "pr": pr_number,
                "head_sha": head_sha, "delivery_id": delivery_id,
                "installation_id": installation_id},
    )

    # Denied authorization: post nothing, ever.
    if not receipt.get("authorized", True):
        return {"status": "denied", "repo": repo, "pr": pr_number,
                "head_sha": head_sha, "delivery_id": delivery_id,
                "receipt": receipt}

    # Governed mode: AMW already dispatched this call to the registered
    # upstream tool (this service's /mcp endpoint), where the review ran
    # and the check run was posted. Report the dispatch; post nothing here.
    if receipt.get("mode") == "amw":
        structured = (receipt.get("dispatch") or {}).get("structuredContent") or {}
        return {"status": "reviewed", "repo": repo, "pr": pr_number,
                "head_sha": head_sha, "delivery_id": delivery_id,
                "check_run_id": structured.get("check_run_id"),
                "conclusion": structured.get("conclusion", "neutral"),
                "receipt": receipt, "dispatched": True}

    engine = engine or NullReviewEngine()
    verdict = engine.review(repo, pr_number, head_sha)

    check_run_id = None
    if github is not None:
        run = github.create_check_run(repo, head_sha)
        check_run_id = run.get("id")
        github.complete_check_run(repo, check_run_id, verdict["conclusion"],
                                  verdict["summary"])

    return {
        "status": "reviewed",
        "repo": repo,
        "pr": pr_number,
        "head_sha": head_sha,
        "delivery_id": delivery_id,
        "check_run_id": check_run_id,
        "conclusion": verdict["conclusion"],
        "receipt": receipt,
    }
