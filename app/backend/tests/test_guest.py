"""Guest sign-in and the per-address Claude cap (2026-11-25): the public proof's two new doors, and their limits."""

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


def test_the_address_cap_counts_per_address_and_per_hour(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(intake, "_by_address", {})
    assert [intake.address_allows("a", limit=2) for _ in range(3)] == [True, True, False]
    assert intake.address_allows("b", limit=2)
    intake._by_address["a"][0] -= 3601
    intake._by_address["a"][1] -= 3601
    assert intake.address_allows("a", limit=2)


async def test_past_the_address_cap_the_rules_draft_and_say_why(
    seeded: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    async def fake_claude(text: str, clients: list[str]) -> intake.Drafted:
        calls.append(text)
        return intake.rules_draft(text, clients, "stand-in for Claude")

    monkeypatch.setattr(intake, "_by_address", {})
    monkeypatch.setattr(intake, "PER_ADDRESS_HOUR", 1)
    text = "Bullseye #1735 lighting"
    first = await intake.draft(seeded, text, fake_claude, address="10.0.0.1")
    second = await intake.draft(seeded, text, fake_claude, address="10.0.0.1")
    other = await intake.draft(seeded, text, fake_claude, address="10.0.0.2")
    assert first.fallback_reason == "stand-in for Claude" and other.fallback_reason == "stand-in for Claude"
    assert second.by == "rules" and second.fallback_reason == "The demo's Claude drafts for this hour are used up"
    assert len(calls) == 2


def test_an_ipv6_visitor_counts_as_one_slash_64(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(intake, "_by_address", {})
    assert intake.bucket("2001:db8:1:2::1") == intake.bucket("2001:db8:1:2:ffff::9") == "2001:db8:1:2::/64"
    assert intake.bucket("203.0.113.7") == "203.0.113.7"
    assert intake.address_allows("2001:db8:1:2::1", limit=1)
    assert not intake.address_allows("2001:db8:1:2::2", limit=1)


def test_the_hourly_global_cap_holds_across_addresses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(intake, "_by_address", {})
    monkeypatch.setattr(intake, "GLOBAL_HOUR", 3)
    assert [intake.address_allows(f"198.51.100.{i}", limit=5) for i in range(4)] == [True, True, True, False]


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
