"""Guest sign-in and the Claude caps per sign-in and per address: the public proof's doors, and their limits."""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ofs import intake
from ofs.models import User

ROLES = {
    "coordinator": "Coordinator 1",
    "dispatcher": "Dispatcher",
    "tech": "Tech 1",
    "controller": "Controller",
    "exec": "Executive",
}


async def test_guest_sign_in_is_off_by_default(
    logins: AsyncSession, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GUEST_LOGINS", raising=False)
    assert (await client.get("/api/auth/guest")).json() == {"enabled": False}
    r = await client.post("/api/auth/guest", json={"role": "coordinator"})
    assert r.status_code == 404 and "set-cookie" not in r.headers


@pytest.mark.parametrize(("role", "label"), ROLES.items())
async def test_a_guest_signs_in_as_each_role(
    logins: AsyncSession, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, role: str, label: str
) -> None:
    monkeypatch.setenv("GUEST_LOGINS", "1")
    assert (await client.get("/api/auth/guest")).json() == {"enabled": True}
    r = await client.post("/api/auth/guest", json={"role": role})
    assert r.status_code == 200 and r.json()["role"] == role
    assert "httponly" in r.headers["set-cookie"].lower()
    assert (await client.get("/api/auth/me")).json()["label"] == label


async def test_a_guest_gets_only_what_the_role_gets(
    logins: AsyncSession, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GUEST_LOGINS", "1")
    await client.post("/api/auth/guest", json={"role": "tech"})
    assert (await client.post("/api/intake/simulate")).status_code == 403


async def test_no_guest_for_a_disabled_login_or_an_unknown_role(
    logins: AsyncSession, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GUEST_LOGINS", "1")
    user = await logins.scalar(select(User).where(User.email == "coord@kfs.com"))
    assert user is not None
    user.disabled = True
    await logins.flush()
    assert (await client.post("/api/auth/guest", json={"role": "coordinator"})).status_code == 404
    assert (await client.post("/api/auth/guest", json={"role": "admin"})).status_code == 422


async def test_guest_sign_in_refuses_another_site(
    logins: AsyncSession, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GUEST_LOGINS", "1")
    r = await client.post("/api/auth/guest", json={"role": "coordinator"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


async def test_guest_sign_in_is_rate_limited_per_address(
    logins: AsyncSession, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GUEST_LOGINS", "1")
    codes = [(await client.post("/api/auth/guest", json={"role": "exec"})).status_code for _ in range(61)]
    assert codes[:60] == [200] * 60 and codes[60] == 429


def test_the_address_cap_counts_per_address_and_per_day(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(intake, "PER_ADDRESS_DAY", 2)
    assert [intake.claude_refusal("a") is None for _ in range(3)] == [True, True, False]
    assert intake.claude_refusal("b") is None
    intake._by_address["a"][0] -= 3601  # an hour on: still within the day
    assert intake.claude_refusal("a") == "Your address's 2 Claude drafts for the day are used up"
    intake._by_address["a"][0] -= 86_400
    intake._by_address["a"][1] -= 86_400
    assert intake.claude_refusal("a") is None


def test_the_session_cap_counts_per_sign_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(intake, "PER_SESSION", 3)
    assert [intake.claude_refusal(f"192.0.2.{i}", "s1") for i in range(3)] == [None, None, None]
    assert intake.claude_refusal("192.0.2.9", "s1") == "This session's 3 Claude drafts are used up"
    assert intake.claude_refusal("192.0.2.9", "s2") is None  # a new sign-in starts again; the address cap still holds


def test_a_refused_draft_isnt_counted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(intake, "PER_SESSION", 1)
    monkeypatch.setattr(intake, "PER_ADDRESS_DAY", 2)
    assert intake.claude_refusal("a", "s1") is None
    assert intake.claude_refusal("a", "s1") is not None  # refused by the session cap: the address keeps its second
    assert intake.claude_refusal("a", "s2") is None


async def test_past_the_address_cap_the_rules_draft_and_say_why(
    seeded: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    async def fake_claude(text: str, clients: list[str]) -> intake.Drafted:
        calls.append(text)
        return intake.rules_draft(text, clients, "stand-in for Claude")

    monkeypatch.setattr(intake, "PER_ADDRESS_DAY", 1)
    text = "Bullseye #1735 lighting"
    first = await intake.draft(seeded, text, fake_claude, address="10.0.0.1")
    second = await intake.draft(seeded, text, fake_claude, address="10.0.0.1")
    other = await intake.draft(seeded, text, fake_claude, address="10.0.0.2")
    assert first.fallback_reason == "stand-in for Claude" and other.fallback_reason == "stand-in for Claude"
    assert second.by == "rules"
    assert second.fallback_reason == "Your address's 1 Claude drafts for the day are used up"
    assert len(calls) == 2


def test_an_ipv6_visitor_counts_as_one_slash_64(monkeypatch: pytest.MonkeyPatch) -> None:
    assert intake.bucket("2001:db8:1:2::1") == intake.bucket("2001:db8:1:2:ffff::9") == "2001:db8:1:2::/64"
    assert intake.bucket("203.0.113.7") == "203.0.113.7"
    monkeypatch.setattr(intake, "PER_ADDRESS_DAY", 1)
    assert intake.claude_refusal("2001:db8:1:2::1") is None
    assert intake.claude_refusal("2001:db8:1:2::2") is not None


def test_the_hourly_global_cap_holds_across_addresses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(intake, "GLOBAL_HOUR", 3)
    assert [intake.claude_refusal(f"198.51.100.{i}") is None for i in range(4)] == [True, True, True, False]


async def test_a_guest_gets_three_claude_drafts_a_sign_in(
    logins: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Through the API: the fourth new request in one sign-in is drafted by the rules, and says why."""
    from ofs import api
    from ofs.main import app

    monkeypatch.setenv("GUEST_LOGINS", "1")
    monkeypatch.setattr(api, "SIMULATE_EVERY", 0.0)

    def reasons(body: dict) -> list[str | None]:
        return [e["payload"].get("fallback_reason") for e in body["events"]]

    transport = httpx.ASGITransport(app=app, client=("198.51.100.7", 1234))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        await c.post("/api/auth/guest", json={"role": "coordinator"})
        got = [reasons((await c.post("/api/intake/simulate")).json()) for _ in range(4)]
        assert all("This session's 3 Claude drafts are used up" not in r for r in got[:3])
        assert got[3] == ["This session's 3 Claude drafts are used up"]
        await c.post("/api/auth/guest", json={"role": "coordinator"})  # a new sign-in
        assert reasons((await c.post("/api/intake/simulate")).json()) != got[3]


async def test_guests_sharing_a_login_dont_lock_each_other_out(
    logins: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two visitors at two addresses, one coordinator login: each gets their own few-second throttle."""
    from ofs.main import app

    monkeypatch.setenv("GUEST_LOGINS", "1")
    codes = []
    for address in ("198.51.100.1", "198.51.100.2"):
        transport = httpx.ASGITransport(app=app, client=(address, 1234))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            await c.post("/api/auth/guest", json={"role": "coordinator"})
            codes.append((await c.post("/api/intake/simulate")).status_code)
            codes.append((await c.post("/api/intake/simulate")).status_code)
    assert codes == [200, 429, 200, 429]
