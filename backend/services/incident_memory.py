"""Verified post-mortem memory. Hindsight is optional; local mode is explicitly labeled."""
import os
import hashlib
import re
import logging
from contextlib import contextmanager


def words(value):
    stop = {"the", "and", "with", "from", "that", "this", "after", "was", "for", "is", "are", "in", "on", "to", "of"}
    return set(re.findall(r"[a-z0-9]{2,}", value.lower())) - stop


def local_recall(query, service, records, source="manual", limit=4):
    """Only closed records supplied by the caller; match on symptoms, not an AI guess."""
    out = []
    q = words(query)
    for record in records:
        overlap = q & words(record["title"] + " " + record["symptoms"])
        if not overlap or service.casefold() != record["service"].casefold() or (source == "demo") != (record["source"] == "demo"):
            continue
        out.append((len(overlap), record))
    out.sort(key=lambda x: (-x[0], x[1]["id"]))
    return [r for _, r in out[:limit]]


def provider():
    return "hindsight" if os.getenv("HINDSIGHT_API_URL", "").strip() else "local"


@contextmanager
def hindsight_client():
    from hindsight_client import Hindsight
    with Hindsight(
        base_url=os.environ["HINDSIGHT_API_URL"].rstrip("/"),
        api_key=os.getenv("HINDSIGHT_API_KEY") or None,
        timeout=float(os.getenv("HINDSIGHT_TIMEOUT_SECONDS", "20")),
    ) as client:
        yield client


def bank():
    # This single-workspace MVP intentionally uses a dedicated configured bank.
    return os.getenv("HINDSIGHT_BANK_ID", "resolvemind-incidents-demo")


def tags(service, source):
    service_tag = hashlib.sha256(service.casefold().encode()).hexdigest()[:20]
    return ["verified-postmortem", f"service-{service_tag}", "demo" if source == "demo" else "operational"]


def retain(record):
    if provider() == "local":
        return "local_retained"
    pm = record["postmortem"]
    # Do not transmit raw logs, ticket/customer data or credential-bearing metadata.
    body = (
        f"Engineer-verified post-mortem for incident {record['id']}; "
        f"service: {record['service']}; title: {record['title']}; "
        f"symptoms: {record['symptoms']}; "
        f"confirmed root cause: {pm['root_cause']}; "
        f"successful resolution steps: {'; '.join(pm['resolution_steps'])}; "
        f"runbook used: {pm['runbook']}; runbook outcome: {pm['runbook_outcome']}; "
        f"failed attempts: {pm['failed_attempts'] or 'None reported'}; "
        f"verification: {pm['verification']}; "
        f"preventive lesson: {pm['lessons'] or 'None reported'}."
    )
    try:
        with hindsight_client() as client:
            response = client.retain(
                bank_id=bank(), content=body, context="Engineer-verified incident post-mortem",
                document_id=f"incident-{record['id']}", retain_async=False,
                tags=tags(record["service"], record["source"]), update_mode="replace",
            )
        return "hindsight_retained" if response.success and not response.var_async else "sync_failed"
    except Exception as exc:
        # Never log credentials, response bodies or incident data.
        logging.getLogger(__name__).warning("Hindsight retain failed: %s (HTTP %s)", type(exc).__name__, getattr(exc, "status", "unknown"))
        # Resolution remains persisted; operator can retry. Never mark a failed sync as success.
        return "sync_failed"


def recall(query, service, records, enabled=True, source="manual"):
    if not enabled:
        return {"provider": "disabled", "matches": [], "hindsight_facts": [], "reflection": None, "warning": None}
    matches = local_recall(query, service, records, source)
    result = {"provider": "local", "matches": matches, "hindsight_facts": [], "reflection": None, "warning": None}
    if provider() != "hindsight":
        return result
    prompt = f"Find previously engineer-verified incidents for service {service}. Symptoms: {query}. Recall root causes, successful and failed steps, runbook outcomes."
    try:
        with hindsight_client() as client:
            response = client.recall(bank_id=bank(), query=prompt, max_tokens=2048, budget="low", tags=tags(service, source), tags_match="all_strict")
            result["hindsight_facts"] = [r.text[:1500] for r in response.results[:8] if r.text]
            result["provider"] = "hindsight"
            if result["hindsight_facts"]:
                try:
                    answer = client.reflect(
                        bank_id=bank(), query=prompt + " Summarize lessons, distinguish failed attempts and cite incident IDs when available. Do not claim the present root cause is confirmed.",
                        tags=tags(service, source), tags_match="all_strict"
                    )
                    result["reflection"] = answer.text[:3000] if answer.text else None
                except Exception:
                    result["warning"] = "Hindsight recall succeeded; reflection unavailable."
    except Exception:
        result["warning"] = "Hindsight unavailable; showing local verified post-mortems only."
    return result
