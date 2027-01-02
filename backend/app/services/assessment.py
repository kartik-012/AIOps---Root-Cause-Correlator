"""Evidence checks shared by the incident view and the read-only copilot."""

from datetime import datetime, timedelta, timezone
from sqlalchemy import select, text

from app.services.privacy import redact
from app.models.db_models import DeploymentEvent, Incident, ServiceDependency


def utc(value):
    return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


def check_evidence(db, row, detail):
    root = row.root_cause_service_id
    names = {item.service_id: item.service_name for item in detail.affected_services}
    names[root] = detail.root_cause_service_name or "Unknown"
    alerts = sorted(detail.anomalies, key=lambda a: utc(a.detected_at))
    root_alerts = [a for a in alerts if a.service_id == root]
    checks = []
    if not root or not root_alerts:
        checks.append(("missing", "First signal", "No linked alert for the proposed origin."))
    else:
        first = utc(alerts[0].detected_at)
        lag = (utc(root_alerts[0].detected_at) - first).total_seconds()
        tied = len({a.service_id for a in alerts if utc(a.detected_at) == first}) > 1
        if lag > 0:
            checks.append(
                (
                    "conflict",
                    "First signal",
                    f"The proposed origin alerted {lag:g} seconds after the earliest signal.",
                )
            )
        elif tied or len({a.service_id for a in alerts}) < 2:
            checks.append(
                ("missing", "First signal", "No distinct later service establishes precedence.")
            )
        else:
            checks.append(
                ("support", "First signal", f"{names[root]} recorded the earliest linked anomaly.")
            )
    affected = set(names) - {None}
    edges = db.execute(
        select(ServiceDependency.from_service_id, ServiceDependency.to_service_id, ServiceDependency.last_seen_at).where(
            ServiceDependency.from_service_id.in_(affected),
            ServiceDependency.to_service_id.in_(affected),
        )
    ).all()
    # A call travels from caller to dependency. A failure can travel the opposite way.
    reached = {root} if root else set()
    while True:
        extra = {source for source, target, _ in edges if target in reached} - reached
        if not extra:
            break
        reached.update(extra)
    callers = affected - {root}
    if not callers or not root:
        checks.append(("missing", "Call paths", "No comparable affected callers."))
    else:
        connected = len(callers & reached)
        checks.append(
            (
                "support" if connected == len(callers) else "conflict",
                "Call paths",
                f"{connected} of {len(callers)} affected callers reach the proposed origin in the current graph.",
            )
        )
    start = utc(row.timestamp_start).replace(tzinfo=None)
    deployment = (
        db.scalar(
            select(DeploymentEvent)
            .where(
                DeploymentEvent.environment == row.environment,
                DeploymentEvent.service_id == root,
                DeploymentEvent.deployed_at.between(start - timedelta(minutes=30), start),
            )
            .order_by(DeploymentEvent.deployed_at.desc())
            .limit(1)
        )
        if root
        else None
    )
    if deployment:
        age = (utc(row.timestamp_start) - utc(deployment.deployed_at)).total_seconds()
        change = f"Deployment {deployment.git_sha[:10]} was recorded {age:g} seconds before the incident. Timing alone cannot prove cause."
    else:
        change = "No deployment was recorded for the proposed origin in this environment in the preceding 30 minutes."
    checks.append(("context" if deployment else "missing", "Change window", change))
    if row.is_multi_root_cause:
        checks.append(
            (
                "conflict",
                "Multiple origins",
                "Correlation flagged multiple possible origins. Review each affected dependency.",
            )
        )
    if row.was_false_positive:
        checks.append(("conflict", "Human review", "This incident was marked as a false positive."))
    cause = row.root_cause_type
    alternative, test = {
        "db_connection_exhaustion": (
            "Slow queries may hold connections open.",
            "Compare pool acquisition time with query duration and active leases during the spike.",
        ),
        "memory_leak": (
            "A short-lived allocation burst can resemble a leak.",
            "Compare retained heap after garbage collection across equivalent traffic windows.",
        ),
        "cpu_spike": (
            "A traffic surge can elevate CPU without a code regression.",
            "Compare CPU per request and request rate against a healthy replica.",
        ),
        "network_latency": (
            "Application queueing can look like network delay.",
            "Compare network round-trip time with server processing spans.",
        ),
    }.get(
        cause,
        (
            "An unobserved dependency may have failed first.",
            "Compare independent traces and service health before taking action.",
        ),
    )
    return {
        "checks": [{"state": s, "label": label, "text": message} for s, label, message in checks],
        "edges": [{"from": a, "to": b} for a, b, _ in edges],
        "metadata": dependency_quality(edges),
        "deployment_at": utc(deployment.deployed_at).isoformat() if deployment else None,
        "alternative": alternative,
        "test": test,
    }


def prior_matches(db, row, resolved=False, reviews=False):
    if db.get_bind().dialect.name != "postgresql" or row.anomaly_signature is None:
        return []
    distance = Incident.anomaly_signature.cosine_distance(row.anomaly_signature)
    matches = db.execute(
        select(Incident, distance)
        .where(
            Incident.timestamp_start < row.timestamp_start,
            Incident.tenant_id == row.tenant_id,
            Incident.environment == row.environment,
            Incident.anomaly_signature.is_not(None),
            *((Incident.timestamp_end.is_not(None), Incident.timestamp_end <= row.timestamp_start,
               Incident.was_false_positive.is_(False)) if resolved else ()),
        )
        .order_by(distance)
        .limit(5 if resolved else 2)
    ).all()
    outcomes = {}
    if resolved and reviews and matches:
        from app.services.casebook import key
        candidates = {key(inc.id): inc for inc, _ in matches}
        for book, item in db.execute(text("""
            SELECT id, payload->'resolution' FROM workspace_actions
            WHERE id=ANY(:ids) AND expires_at>now()
        """), {"ids": list(candidates)}):
            inc = candidates[book]
            if (item and item.get("status") in {"confirmed", "disputed"}
                    and item.get("ended") == utc(inc.timestamp_end).isoformat()
                    and item.get("reviewer") and item["reviewer"] != item.get("actor")):
                outcomes[inc.id] = {"outcome": item["status"], "check": redact(item["note"])[:350]}
    return [
        {
            **outcomes.get(inc.id, {}),
            "id": str(inc.id),
            "cause": inc.root_cause_type,
            "flagged": inc.was_false_positive,
            "similarity": round(min(1.0, 1 - delta), 4),
            "start": utc(inc.timestamp_start),
            "resolved": bool(inc.timestamp_end),
            **({"action": redact(inc.resolution_action or "")[:350], "resolved_at": utc(inc.timestamp_end)}
               if resolved else {}),
        }
        for inc, delta in matches
        if delta is not None and -1e-6 <= delta <= 0.25
    ]


def dependency_quality(edges):
    now = datetime.now(timezone.utc)
    times = [utc(t) for _, _, t in edges if t is not None]
    return {"total": len(edges), "unknown": len(edges) - len(times),
            "stale": sum(now - t > timedelta(hours=24) for t in times),
            "future": sum(t - now > timedelta(minutes=5) for t in times),
            "checked_at": now.isoformat()}
