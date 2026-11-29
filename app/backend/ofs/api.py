"""The job API. Reads are scoped by role: a tech sees only their own queue (T1). Writes go through commands only."""

from __future__ import annotations

import random
import time
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import Select, false, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from . import intake, recommend, schemas, sources
from .auth import CURRENT, Caller, check_origin
from .commands import Actor, envelope, execute, job_out
from .db import SESSION
from .hub import WRITE_LOCK, Message, hub
from .models import Client, Contract, FleetPosition, Invoice, Job, JobEvent, Person, QbLedger, Site, Tech
from .states import QUEUE, ActorKind, Role, State

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


async def _scoped(session: AsyncSession, caller: Caller) -> Select[Job]:
    q = select(Job)
    if caller.role is Role.TECH:
        tech = await session.scalar(select(Tech).where(Tech.person_id == caller.person.id))
        q = q.where(Job.tech_id == tech.id) if tech else q.where(false())  # no tech row: nothing, never IS NULL
    return q


@router.get("", response_model=list[schemas.JobOut])
async def list_jobs(
    caller: Caller = CURRENT,
    session: AsyncSession = SESSION,
    state: State | None = None,
    queue: str | None = None,
    mine: bool = Query(False, description="The coordinator's own jobs (C1)"),
) -> list[schemas.JobOut]:
    q = await _scoped(session, caller)
    if state:
        q = q.where(Job.state == state.value)
    if queue:
        q = q.where(Job.state.in_([s.value for s, name in QUEUE.items() if name == queue]))
    if mine:
        q = q.where(Job.owner_id == caller.person.id)
    jobs = (await session.execute(q.order_by(Job.number))).scalars().all()
    return [await job_out(session, j) for j in jobs]


async def _one(session: AsyncSession, caller: Caller, job_id: uuid.UUID) -> Job:
    job = await session.scalar((await _scoped(session, caller)).where(Job.id == job_id))
    if job is None:
        raise HTTPException(404, "There's no such job in your view")
    return job


@router.get("/{job_id}", response_model=schemas.JobOut)
async def get_job(job_id: uuid.UUID, caller: Caller = CURRENT, session: AsyncSession = SESSION) -> schemas.JobOut:
    return await job_out(session, await _one(session, caller, job_id))


@router.get("/{job_id}/events", response_model=list[schemas.EventEnvelope])
async def job_events(
    job_id: uuid.UUID, caller: Caller = CURRENT, session: AsyncSession = SESSION
) -> list[schemas.EventEnvelope]:
    job = await _one(session, caller, job_id)
    events = (await session.execute(select(JobEvent).where(JobEvent.job_id == job.id).order_by(JobEvent.id))).scalars()
    return [envelope(e, job.number) for e in events]


_REFUSALS: dict[int | str, dict[str, Any]] = {
    code: {"model": schemas.Refusal, "description": why}
    for code, why in (
        (403, "Your role can't do this"),
        (404, "Not a job you can see"),
        (409, "Stale, or the wrong state"),
        (422, "The payload or a rail"),
    )
}


@router.post("/{job_id}/commands", response_model=schemas.CommandResult, responses=_REFUSALS)
async def run_command(
    job_id: uuid.UUID,
    cmd: schemas.CommandIn,
    request: Request,
    caller: Caller = CURRENT,
    session: AsyncSession = SESSION,
) -> schemas.CommandResult:
    check_origin(request)
    if caller.role is Role.EXEC:
        raise HTTPException(403, "The overview is read-only")
    async with WRITE_LOCK:  # write, commit, then publish, one command at a time (hub.py)
        before = await session.scalar(select(Job.tech_id).where(Job.id == job_id))
        job, events = await execute(session, job_id, cmd, Actor(ActorKind.PERSON, caller.person, caller.role))
        result = schemas.CommandResult(
            job=await job_out(session, job), events=[envelope(e, job.number) for e in events]
        )
        await session.commit()  # a commit that fails raises here, and nothing is published
        hub.publish(messages(result, before))
    return result


def messages(result: schemas.CommandResult, tech_before: uuid.UUID | None) -> list[Message]:
    techs = frozenset(t for t in (tech_before, result.job.tech_id) if t)
    return [Message(schemas.LiveEvent(event=e, job=result.job).model_dump(mode="json"), techs) for e in result.events]


overview_router = APIRouter(prefix="/api/overview", tags=["overview"])

# Time in each state: from a state-changing event to the next one on the same job (field edits don't count).
_TURNAROUND = text("""
    WITH moves AS (
        SELECT job_id, to_state, at,
               lead(at) OVER (PARTITION BY job_id ORDER BY id) AS left_at
        FROM job_events
        WHERE from_state IS DISTINCT FROM to_state
    )
    SELECT to_state,
           count(*) FILTER (WHERE left_at IS NULL) AS open,
           avg(extract(epoch FROM (:now - at)) / 3600) FILTER (WHERE left_at IS NULL) AS open_hours_avg,
           count(*) FILTER (WHERE left_at IS NOT NULL) AS done,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM (left_at - at)) / 3600)
               FILTER (WHERE left_at IS NOT NULL) AS done_hours_median
    FROM moves
    GROUP BY to_state
""")


@overview_router.get("", response_model=schemas.Overview)
async def overview(caller: Caller = CURRENT, session: AsyncSession = SESSION) -> schemas.Overview:
    """G3 and Q9: every job by state and queue, and how long each step takes. Office roles and exec only."""
    if caller.role is Role.TECH:
        raise HTTPException(403, "The overview is for the office")
    now = datetime.now(UTC)
    rows = {r.to_state: r for r in (await session.execute(_TURNAROUND, {"now": now})).all()}

    def hours(v: object) -> float | None:
        return None if v is None else round(float(v), 1)  # type: ignore[arg-type]

    steps = []
    for state in State:
        r = rows.get(state.value)
        steps.append(
            schemas.StepTurnaround(
                state=state,
                queue=QUEUE[state],
                open=int(r.open) if r else 0,
                open_hours_avg=hours(r.open_hours_avg) if r else None,
                done=int(r.done) if r else 0,
                done_hours_median=hours(r.done_hours_median) if r else None,
            )
        )
    return schemas.Overview(total=sum(s.open for s in steps), steps=steps, as_of=now)


intake_router = APIRouter(prefix="/api/intake", tags=["intake"])
SIMULATE_EVERY = 3.0  # seconds, per person and address
SIMULATE_GLOBAL = (40, 60.0)  # new requests a minute across every visitor: guests share the logins
_last_request: dict[tuple[uuid.UUID, str], float] = {}
_recent: list[float] = []


@intake_router.post("/simulate", response_model=schemas.CommandResult, responses=_REFUSALS)
async def simulate_request(
    request: Request, caller: Caller = CURRENT, session: AsyncSession = SESSION
) -> schemas.CommandResult:
    """The demo's "new request": the simulator writes a synthetic request, and it's drafted like any other (C2).
    Labelled as the simulator on the event (G2). The arrivals every 45 s are POC-15's."""
    check_origin(request)
    if caller.role not in (Role.COORDINATOR, Role.EXEC):
        raise HTTPException(403, "Only the coordinator's view and the demo controls send in a request")
    # One new request every few seconds per person and address (cold review, finding 15), so one visitor can't flood
    # the board, and guests sharing a login don't lock each other out (W2 review, finding 1); plus a global ceiling.
    now = time.monotonic()
    address = intake.bucket(request.client.host if request.client else "unknown")
    key = (caller.person.id, address)
    if now - _last_request.get(key, -SIMULATE_EVERY) < SIMULATE_EVERY:
        raise HTTPException(429, "One new request every few seconds")
    limit, window = SIMULATE_GLOBAL
    _recent[:] = [t for t in _recent if now - t < window]
    if len(_recent) >= limit:
        raise HTTPException(429, "The demo is busy; try again in a minute")
    _recent.append(now)
    _last_request[key] = now
    if len(_last_request) > 10_000:  # bounded memory
        _last_request.clear()
    rng = random.Random()  # noqa: S311 (synthetic demo data, not security)
    rows = (
        await session.execute(
            select(Site, Client, Contract)
            .join(Client, Client.id == Site.client_id)
            .join(Contract, Contract.client_id == Client.id)
        )
    ).all()
    site, client, _contract = rng.choice(rows)
    prefix = {
        "Bullseye": "BE-WO-",
        "Starbrew Coffee": "SB-",
        "Wellgreens Pharmacy": "WG-",
        "CVR Pharmacy": "CVR-",
        "Wegford Markets": "WF-",
        "Aldo Foods": "AF-",
        "Keystone Dental Group": "KD-",
    }.get(client.name, "LVF-")
    src = sources.make(
        rng,
        sources.SiteRef(client.name, client.channel, prefix, site.store_number, site.city, site.state, site.contact),
    )
    # Seconds with Claude: drafted before the lock, so no write waits on it.
    drafted = await intake.draft(session, src.text, address=address, sign_in=caller.session)
    async with WRITE_LOCK:
        try:
            job, event = await intake.draft_job(session, src.text, src.channel, intake.SIMULATOR, drafted=drafted)
        except intake.IntakeError as exc:
            raise HTTPException(422, str(exc)) from exc
        result = schemas.CommandResult(job=await job_out(session, job), events=[envelope(event, job.number)])
        await session.commit()
        hub.publish(messages(result, None))
    return result


@router.get("/{job_id}/contract", response_model=schemas.ContractOut)
async def job_contract(
    job_id: uuid.UUID, caller: Caller = CURRENT, session: AsyncSession = SESSION
) -> schemas.ContractOut:
    job = await _one(session, caller, job_id)
    client, contract = (
        await session.execute(
            select(Client, Contract).join(Contract, Contract.client_id == Client.id).where(Client.id == job.client_id)
        )
    ).one()
    return schemas.ContractOut.model_validate(
        {
            "client_name": client.name,
            "channel": client.channel,
            "invoice_format": client.invoice_format,
            "issue_types": contract.issue_types,
            "rules": contract.rules,
            "net_days": contract.net_days,
        }
    )


ON_BOARD = ("assigned", "onsite", "needs_review")
OFFICE = (Role.COORDINATOR, Role.DISPATCHER, Role.CONTROLLER, Role.EXEC)


async def _roster(session: AsyncSession) -> list[schemas.TechOut]:
    loads = dict(
        (
            await session.execute(
                select(Job.tech_id, func.count())
                .where(Job.state.in_(ON_BOARD), Job.tech_id.is_not(None))
                .group_by(Job.tech_id)
            )
        ).all()
    )
    rows = (
        await session.execute(
            select(Tech, Person, FleetPosition)
            .join(Person, Person.id == Tech.person_id)
            .join(FleetPosition, FleetPosition.truck == Tech.truck)
        )
    ).all()
    out = [
        schemas.TechOut.model_validate(
            {
                "id": t.id,
                "label": p.label,
                "skills": t.skills,
                "licenses": t.licenses,
                "home_city": t.home_city,
                "truck": t.truck,
                "truck_status": f.status,
                "lat": f.lat,
                "lng": f.lng,
                "load": int(loads.get(t.id, 0)),
            }
        )
        for t, p, f in rows
    ]
    return sorted(out, key=lambda t: int(t.label.split()[-1]) if t.label.split()[-1].isdigit() else 0)


@router.get("/{job_id}/recommendation", response_model=schemas.Recommendation)
async def job_recommendation(
    job_id: uuid.UUID, caller: Caller = CURRENT, session: AsyncSession = SESSION
) -> schemas.Recommendation:
    """D2: the recommended tech for this job, with the reasons (ofs/recommend.py)."""
    if caller.role not in OFFICE:
        raise HTTPException(403, "Recommendations are for dispatch")
    job = await _one(session, caller, job_id)
    site = (await session.execute(select(Site).where(Site.id == job.site_id))).scalar_one()
    roster = await _roster(session)
    techs = [
        recommend.TechIn(str(t.id), t.label, frozenset(t.skills), frozenset(t.licenses), t.truck, t.lat, t.lng, t.load)
        for t in roster
    ]
    ranked = recommend.recommend(
        job.issue_type,
        recommend.Place(site.lat, site.lng, site.state),
        techs,
        issue_label=ISSUE_LABEL.get(job.issue_type, job.issue_type),
    )
    out = [
        schemas.CandidateOut(
            tech_id=uuid.UUID(c.tech.id),
            label=c.tech.label,
            truck=c.tech.truck,
            eligible=c.eligible,
            distance_km=c.distance_km,
            load=c.tech.load,
            score=c.score,
            reasons=c.reasons,
            gaps=c.gaps,
        )
        for c in ranked
    ]
    return schemas.Recommendation(job_id=job.id, top=out[0] if out and out[0].eligible else None, candidates=out)


techs_router = APIRouter(prefix="/api/techs", tags=["techs"])


@techs_router.get("", response_model=list[schemas.TechOut])
async def techs(caller: Caller = CURRENT, session: AsyncSession = SESSION) -> list[schemas.TechOut]:
    """The roster for dispatch: skills, licenses, the truck's last position, and the load."""
    if caller.role not in OFFICE:
        raise HTTPException(403, "The roster is for the office")
    return await _roster(session)


ISSUE_LABEL = {"hvac": "HVAC", "doors_locks": "doors and locks", "general": "general repair"}


BILLING = (Role.CONTROLLER, Role.COORDINATOR, Role.EXEC)


@router.get("/{job_id}/invoice", response_model=schemas.InvoiceOut)
async def job_invoice(
    job_id: uuid.UUID, caller: Caller = CURRENT, session: AsyncSession = SESSION
) -> schemas.InvoiceOut:
    if caller.role not in BILLING:
        raise HTTPException(403, "Invoices are for billing")
    job = await _one(session, caller, job_id)
    invoice = await session.scalar(select(Invoice).where(Invoice.job_id == job.id))
    if invoice is None:
        raise HTTPException(404, "This job has no invoice yet: it's drafted when the job closes")
    return schemas.InvoiceOut.model_validate(invoice, from_attributes=True)


qb_router = APIRouter(prefix="/api/qb", tags=["quickbooks (simulated)"])

# Days past due: current is not yet due (zero or less); then four 30-day bands.
_BANDS = (("Current", None, 0), ("1 to 30", 1, 30), ("31 to 60", 31, 60), ("61 to 90", 61, 90), ("Over 90", 91, None))


@qb_router.get("/aging", response_model=schemas.Aging)
async def aging(caller: Caller = CURRENT, session: AsyncSession = SESSION) -> schemas.Aging:
    """B3, from qb_ledger: every open invoice, by days past due. Paid invoices aren't aging."""
    if caller.role not in (Role.CONTROLLER, Role.EXEC):
        raise HTTPException(403, "Aging is for the controller")
    now = datetime.now(UTC)
    open_rows = (await session.execute(select(QbLedger).where(QbLedger.paid_at.is_(None)))).scalars().all()
    buckets = []
    for label, lo, hi in _BANDS:
        rows = [
            r
            for r in open_rows
            if (lo is None or (now - r.due_at).days >= lo) and (hi is None or (now - r.due_at).days <= hi)
        ]
        buckets.append(
            schemas.AgingBucket(label=label, count=len(rows), amount_cents=sum(r.amount_cents for r in rows))
        )
    return schemas.Aging(
        as_of=now, buckets=buckets, open_count=len(open_rows), open_cents=sum(r.amount_cents for r in open_rows)
    )
