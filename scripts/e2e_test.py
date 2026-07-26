#!/usr/bin/env python3
"""
End-to-end test for the Colsubsidio insurance agent.
Simulates multi-turn conversations via HTTP POST requests and verifies
that the agent maintains thread continuity (does NOT re-answer old
questions, does NOT lose context, does NOT re-introduce itself).

Usage:
    python scripts/e2e_test.py [--host HOST] [--port PORT] [--verbose]
"""

import argparse
import asyncio
import json
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone

import httpx

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

AGENT_HOST = os.getenv("AGENT_HOST", "127.0.0.1")
AGENT_PORT = int(os.getenv("AGENT_PORT", "8000"))
STARTUP_TIMEOUT = 60  # seconds to wait for agent to start
REQUEST_TIMEOUT = 180  # seconds for each chat request
AGENT_URL: str = ""
VERBOSE = False

# ---------------------------------------------------------------------------
# Thread-health heuristics
# ---------------------------------------------------------------------------

# Patterns that suggest the agent is re-introducing itself (lost context)
REINTRODUCTION_PATTERNS = [
    r"(?:Soy|Mi nombre es|Me presento).*David",
    r"asesor de (?:seguros de )?Colsubsidio",  # Only suspicious if seen in turn > 1
]

# Patterns that suggest the agent is re-asking the same diagnosis question
REDIAGNOSIS_PATTERNS = [
    r"¿Qué (?:lo|la|te) (?:trae|motiva)",
    r"¿([Cc]uál|[Qq]ué) es (?:el )?(?:motivo|razón)",
    r"¿([Ee]n qué|[Cc]ómo) (?:te |le |lo )?(?:puedo|podemos) (?:ayudar|colaborar)",
    r"antes de.*(?:hablar|recomendar|mostrar)",
]

# Patterns that indicate the agent is responding to the current context
THREAD_AWARENESS_PATTERNS = [
    r"(?:como (?:te|le) (?:decía|mencionaba|comentaba))",
    r"(?:siguiendo con|volviendo a|retomando)",
    r"(?:de acuerdo|basado en) (?:lo que|tu|su) (?:dijiste|mencionaste|comentaste)",
]


def _verbose(msg: str) -> None:
    if VERBOSE:
        print(f"  [DEBUG] {msg}")


# ---------------------------------------------------------------------------
# Test runner
# ---------------------------------------------------------------------------

class TestResult:
    def __init__(self, name: str):
        self.name = name
        self.passed: bool | None = None
        self.details: list[str] = []

    def fail(self, reason: str) -> None:
        self.passed = False
        self.details.append(f"FAIL: {reason}")

    def ok(self) -> None:
        if self.passed is None:
            self.passed = True

    def warn(self, msg: str) -> None:
        self.details.append(f"WARN: {msg}")

    def info(self, msg: str) -> None:
        self.details.append(f"INFO: {msg}")

    def __bool__(self) -> bool:
        return self.passed is True


async def _chat(user_id: str, message: str, channel: str = "terminal") -> dict:
    """Send a message to the agent and return the full response JSON."""
    _verbose(f"CHAT → user_id={user_id} channel={channel} msg={message[:100]}")
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        r = await client.post(
            f"{AGENT_URL}/api/chat/{user_id}",
            json={"message": message, "channel": channel},
        )
        r.raise_for_status()
        return r.json()


async def _create_user(identifier: str, channel: str = "terminal", name: str | None = None) -> str:
    """Create or get user, return user_id."""
    payload: dict = {"channel": channel}
    if channel == "email" or "@" in identifier:
        payload["email"] = identifier
    else:
        payload["phone_number"] = identifier
    if name:
        payload["name"] = name

    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{AGENT_URL}/api/users", json=payload)
        r.raise_for_status()
        data = r.json()
        _verbose(f"CREATE_USER → {identifier} → user_id={data['user_id']}")
        return data["user_id"]


# ---------------------------------------------------------------------------
# Test scenarios
# ---------------------------------------------------------------------------

async def test_basic_thread(run_id: str) -> TestResult:
    """User asks a question, agent answers, user asks follow-up.
    The follow-up should NOT trigger re-introduction or re-diagnosis."""
    result = TestResult("basic_thread_continuity")

    try:
        user_id = await _create_user(f"e2e-test-thread-{run_id}@example.com", "email")

        # Turn 1: user initiates conversation
        resp1 = await _chat(user_id, "Hola, quiero saber sobre seguros de vida")
        text1 = resp1.get("response", "")
        result.info(f"Turn 1 response ({len(text1)} chars): {text1[:200]}...")

        if not text1 or len(text1) < 20:
            result.fail("Turn 1: Empty or too-short response")
            return result

        # Turn 2: user asks a follow-up question that should reference prior context
        resp2 = await _chat(user_id, "¿Y cuál es la diferencia entre el básico y el estándar?")
        text2 = resp2.get("response", "")
        result.info(f"Turn 2 response ({len(text2)} chars): {text2[:200]}...")

        if not text2 or len(text2) < 20:
            result.fail("Turn 2: Empty or too-short response")
            return result

        # Check: turn 2 should NOT re-introduce the agent
        for pattern in REINTRODUCTION_PATTERNS:
            if re.search(pattern, text2, re.IGNORECASE):
                result.fail(
                    f"Turn 2 re-introduces agent ('{pattern}'): "
                    f"agent may have lost thread"
                )
                break

        # Check: turn 2 should NOT ask "¿Qué te trae?" equivalent
        for pattern in REDIAGNOSIS_PATTERNS:
            if re.search(pattern, text2, re.IGNORECASE):
                result.warn(
                    f"Turn 2 may be re-diagnosing ('{pattern}'). "
                    f"This is suspicious after turn 1 already established the topic."
                )
                break

        # Turn 3: user asks something completely off-topic (agent should handle it)
        resp3 = await _chat(user_id, "¿Cuál es el clima hoy en Bogotá?")
        text3 = resp3.get("response", "")
        result.info(f"Turn 3 response ({len(text3)} chars): {text3[:200]}...")

        if not text3 or len(text3) < 10:
            result.fail("Turn 3: Empty or too-short response to off-topic question")
            return result

        # The agent should NOT just continue talking about insurance ignoring the question
        # (It may say it doesn't know, that's acceptable)
        insurance_keywords = ["seguro", "aseguradora", "cobertura", "prima", "plan"]
        off_topic_ack = any(
            kw in text3.lower()
            for kw in ["no tengo", "no sé", "no puedo", "disculpa", "no es mi área",
                       "clima", "meteorología", "fuera de mi"]
        )
        if not off_topic_ack:
            all_insurance = all(
                kw not in text3.lower() for kw in ["no tengo", "no sé", "disculpa"]
            )
            still_talking_insurance = sum(
                1 for kw in insurance_keywords if kw in text3.lower()
            )
            if still_talking_insurance >= 2:
                result.warn(
                    "Turn 3: Agent continued with insurance talk despite off-topic question. "
                    "May indicate the agent is ignoring user input."
                )

        result.ok()
    except Exception as e:
        result.fail(f"Exception: {e}")

    return result


async def test_email_quoted_chain(run_id: str) -> TestResult:
    """Simulate an email reply that includes a quoted chain.
    The agent should handle the quoted content without re-answering old parts."""
    result = TestResult("email_quoted_chain_handling")

    try:
        user_id = await _create_user(f"e2e-test-quoted-{run_id}@example.com", "email", "María Gómez")

        # Turn 1: agent sends initial message (simulate a branding outreach)
        resp1 = await _chat(user_id, "Hola, ¿en qué te puedo ayudar?", channel="email")
        text1 = resp1.get("response", "")
        result.info(f"Turn 1 response ({len(text1)} chars): {text1[:200]}...")

        if not text1:
            result.fail("Turn 1: Empty response")
            return result

        # Turn 2: user replies via email — the body includes the quoted chain
        quoted_email_body = f"""Gracias David, me interesa el seguro de hogar que mencionaste.

El sáb, 25 jul 2026 a las 21:23, Colsubsidio <seguros@colsubsidio.com> escribió:
> {text1}
>
> Cordialmente,
> David
> Asesor de Seguros | Colsubsidio

*Cordial Saludo:*
*María Gómez*"""

        resp2 = await _chat(user_id, quoted_email_body, channel="email")
        text2 = resp2.get("response", "")
        result.info(f"Turn 2 response ({len(text2)} chars): {text2[:200]}...")

        if not text2:
            result.fail("Turn 2: Empty response to quoted email")
            return result

        # CRITICAL CHECK: The agent should NOT re-answer the initial greeting
        # from the quoted chain (it should only respond to the NEW part:
        # "me interesa el seguro de hogar")
        greeting_indicators = sum(
            1 for kw in ["encantado", "presentarme", "soy David", "mi nombre es"]
            if kw.lower() in text2.lower()
        )
        if greeting_indicators >= 2:
            result.fail(
                "Turn 2: Agent appears to be re-introducing itself, likely responding to "
                "its own message in the quoted chain rather than the user's actual reply."
            )

        # The response should mention "hogar"
        if "hogar" not in text2.lower():
            result.warn(
                "Turn 2: Response does not mention 'hogar', but user said "
                "'me interesa el seguro de hogar'. Agent may be confused by quoted chain."
            )

        # Turn 3: User sends a SECOND reply with quoted chain
        turn3_body = f"""Sí, vivo en un apartamento en el tercer piso, ¿eso afecta algo?

> {text2}
>
> Cordialmente,
> David
> Asesor de Seguros | Colsubsidio

*Cordial Saludo:*
*María Gómez*"""

        resp3 = await _chat(user_id, turn3_body, channel="email")
        text3 = resp3.get("response", "")
        result.info(f"Turn 3 response ({len(text3)} chars): {text3[:200]}...")

        if not text3:
            result.fail("Turn 3: Empty response")
            return result

        # The response should acknowledge the "apartamento" / "tercer piso" context
        apartment_related = any(
            kw in text3.lower() for kw in ["piso", "apartamento", "apartament", "edificio"]
        )
        if not apartment_related:
            result.warn(
                "Turn 3: Response does not reference the apartment/piso context. "
                "Agent may have missed the actual reply within the quoted chain."
            )

        result.ok()
    except Exception as e:
        result.fail(f"Exception: {e}")

    return result


async def test_rapid_topic_switch(run_id: str) -> TestResult:
    """User switches topics mid-conversation. Agent should follow, not stick
    to previous topic."""
    result = TestResult("rapid_topic_switch")

    try:
        user_id = await _create_user(f"e2e-test-switch-{run_id}@example.com", "email")

        # Turn 1: Car insurance
        resp1 = await _chat(user_id, "Quiero asegurar mi carro")
        text1 = resp1.get("response", "")
        result.info(f"Turn 1 (carro) response: {text1[:150]}...")

        if "carro" not in text1.lower() and "auto" not in text1.lower() and "vehículo" not in text1.lower():
            result.warn("Turn 1: Response does not seem to address car insurance")

        # Turn 2: Switch to pets
        resp2 = await _chat(user_id, "Cambiando de tema, ¿tienen seguro para perros?")
        text2 = resp2.get("response", "")
        result.info(f"Turn 2 (mascotas) response: {text2[:150]}...")

        if "carro" in text2.lower() or "auto" in text2.lower() or "vehículo" in text2.lower():
            # If it mentions both car and pets, that's okay — but if it ONLY talks cars, it's a problem
            pet_keywords = ["perro", "mascota", "gato", "animal", "veterinaria"]
            if not any(kw in text2.lower() for kw in pet_keywords):
                result.fail(
                    "Turn 2: Agent still talking about cars despite user switching to pets"
                )
            else:
                result.info("Turn 2: Mentions both cars and pets (acceptable transition)")

        # Turn 3: Back to cars
        resp3 = await _chat(user_id, "Volviendo al tema del carro, ¿cubre daños a terceros?")
        text3 = resp3.get("response", "")
        result.info(f"Turn 3 (carro again) response: {text3[:150]}...")

        if "terceros" not in text3.lower():
            result.warn("Turn 3: Response does not mention 'terceros' despite user asking about it")

        result.ok()
    except Exception as e:
        result.fail(f"Exception: {e}")

    return result


async def test_identity_preservation(run_id: str) -> TestResult:
    """The agent should always identify as David and never confuse user vs agent names."""
    result = TestResult("identity_preservation")

    try:
        user_id = await _create_user(f"e2e-test-identity-{run_id}@example.com", "email", "Carlos López")

        resp1 = await _chat(user_id, "Hola, mi nombre es Carlos")
        text1 = resp1.get("response", "")
        result.info(f"Turn 1 response: {text1[:200]}...")

        # Agent should call the user Carlos, not David
        if re.search(r"(?:Hola|Buenos?\s+días?|Estimado)\s+David", text1, re.IGNORECASE):
            result.fail(
                "Turn 1: Agent called the user 'David' — identity confusion "
                "(agent is using its own name for the user)"
            )

        # Agent should use "Carlos" if addressing by name
        # (Not a hard failure if it doesn't use the name, just a check)

        resp2 = await _chat(user_id, "¿Quién eres tú?")
        text2 = resp2.get("response", "")
        result.info(f"Turn 2 (identity question) response: {text2[:200]}...")

        # Agent should identify as David, not as the user
        # Check for patterns where "Carlos" is claimed as the agent's identity
        if re.search(
            r"(?:soy|me\s+llamo|mi\s+nombre\s+es)\s+Carlos", text2, re.IGNORECASE
        ):
            result.fail(
                "Turn 2: Agent identified itself with the user's name (Carlos) instead of 'David'"
            )

        result.ok()
    except Exception as e:
        result.fail(f"Exception: {e}")

    return result


# ---------------------------------------------------------------------------
# Agent process management
# ---------------------------------------------------------------------------

class AgentProcess:
    def __init__(self, host: str, port: int):
        self.host = host
        self.port = port
        self.process: subprocess.Popen | None = None

    async def start(self) -> bool:
        """Start the agent HTTP server as a background process."""
        global AGENT_URL
        AGENT_URL = f"http://{self.host}:{self.port}"

        project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        cmd = [
            sys.executable, "-m", "src.main",
            "--mode", "http",
            "--host", self.host,
            "--port", str(self.port),
        ]
        print(f"[e2e] Starting agent: {' '.join(cmd)}")
        print(f"[e2e] Working directory: {project_dir}")

        self.process = subprocess.Popen(
            cmd,
            cwd=project_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        # Wait for agent to be ready
        print(f"[e2e] Waiting for agent to start (timeout={STARTUP_TIMEOUT}s)...")
        start = time.monotonic()
        while time.monotonic() - start < STARTUP_TIMEOUT:
            # Check if process died
            if self.process.poll() is not None:
                stdout_snapshot = ""
                if self.process.stdout:
                    stdout_snapshot = self.process.stdout.read()[-2000:]
                print(f"[e2e] Agent process died unexpectedly. Exit code: {self.process.returncode}")
                print(f"[e2e] Last output:\n{stdout_snapshot}")
                return False

            try:
                async with httpx.AsyncClient(timeout=3) as client:
                    r = await client.get(f"{AGENT_URL}/api/catalog?category=vida")
                    if r.status_code == 200:
                        elapsed = time.monotonic() - start
                        print(f"[e2e] Agent ready in {elapsed:.1f}s")
                        return True
            except Exception:
                pass

            await asyncio.sleep(1)

        print(f"[e2e] Agent did not start within {STARTUP_TIMEOUT}s")
        return False

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            print("[e2e] Stopping agent...")
            self.process.send_signal(signal.SIGTERM)
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            print("[e2e] Agent stopped.")

    def drain_output(self) -> str:
        """Drain and return any buffered output (non-blocking)."""
        if self.process and self.process.stdout:
            import io as _io
            fd = self.process.stdout.fileno()
            fl = _io.open(fd, closefd=False)  # type: ignore[call-overload]
            fl.flush()
        return ""


async def _health_check() -> bool:
    """Verify the agent is reachable."""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(f"{AGENT_URL}/api/catalog?category=vida")
            return r.status_code == 200
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def run_e2e_tests(host: str, port: int, verbose: bool) -> int:
    global VERBOSE, AGENT_URL
    VERBOSE = verbose
    AGENT_URL = f"http://{host}:{port}"

    agent_proc = AgentProcess(host, port)
    started_ok = await agent_proc.start()

    if not started_ok:
        print("\n[e2e] FATAL: Agent failed to start. Aborting.\n")
        agent_proc.stop()
        return 1

    try:
        # Extra wait for full initialization
        await asyncio.sleep(3)

        print("\n" + "=" * 70)
        print("  END-TO-END THREAD HEALTH TESTS")
        print("=" * 70 + "\n")

        run_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

        tests = [
            ("Basic Thread Continuity", test_basic_thread),
            ("Email Quoted Chain Handling", test_email_quoted_chain),
            ("Rapid Topic Switching", test_rapid_topic_switch),
            ("Identity Preservation", test_identity_preservation),
        ]

        results: list[TestResult] = []
        for name, test_fn in tests:
            print(f"  Running: {name}...")
            result = await test_fn(run_id)
            results.append(result)
            status = "✓ PASS" if result.passed else "✗ FAIL"
            print(f"  {status} — {name}")
            for detail in result.details:
                print(f"    {detail}")
            print()

        # Summary
        print("-" * 70)
        passed = sum(1 for r in results if r.passed)
        failed = sum(1 for r in results if r.passed is False)
        total = len(results)
        print(f"  Results: {passed}/{total} passed, {failed}/{total} failed")

        if failed == 0:
            print("\n  All thread-health checks passed. ✓")
        else:
            print(f"\n  {failed} test(s) failed — thread health issues detected.")

        print("-" * 70)

        # Drain agent output for debugging
        agent_proc.drain_output()

        return 0 if failed == 0 else 1

    finally:
        agent_proc.stop()

    return 1


def main() -> None:
    parser = argparse.ArgumentParser(
        description="E2E thread-health tests for the Colsubsidio agent"
    )
    parser.add_argument(
        "--host", default=AGENT_HOST, help=f"Agent host (default: {AGENT_HOST})"
    )
    parser.add_argument(
        "--port", type=int, default=AGENT_PORT, help=f"Agent port (default: {AGENT_PORT})"
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Verbose debug output"
    )
    parser.add_argument(
        "--external",
        action="store_true",
        help="Connect to an already-running agent instead of starting one",
    )
    args = parser.parse_args()

    global VERBOSE, AGENT_URL
    VERBOSE = args.verbose
    AGENT_URL = f"http://{args.host}:{args.port}"

    if args.external:
        # Run tests against an already-running agent
        async def _run_external():
            ok = await _health_check()
            if not ok:
                print(f"[e2e] Cannot reach agent at {AGENT_URL}")
                return 1
            return await run_e2e_tests_thread_only()

        code = asyncio.run(_run_external())
        sys.exit(code)
    else:
        code = asyncio.run(run_e2e_tests(args.host, args.port, args.verbose))
        sys.exit(code)


async def run_e2e_tests_thread_only() -> int:
    """Run tests without managing agent process (for external agent)."""
    global VERBOSE
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    tests = [
        ("Basic Thread Continuity", test_basic_thread),
        ("Email Quoted Chain Handling", test_email_quoted_chain),
        ("Rapid Topic Switching", test_rapid_topic_switch),
        ("Identity Preservation", test_identity_preservation),
    ]
    results = []
    print("\n" + "=" * 70)
    print("  END-TO-END THREAD HEALTH TESTS (external agent)")
    print("=" * 70 + "\n")
    for name, test_fn in tests:
        print(f"  Running: {name}...")
        result = await test_fn(run_id)
        results.append(result)
        status = "✓ PASS" if result.passed else "✗ FAIL"
        print(f"  {status} — {name}")
        for detail in result.details:
            print(f"    {detail}")
        print()
    print("-" * 70)
    passed = sum(1 for r in results if r.passed)
    failed = sum(1 for r in results if r.passed is False)
    print(f"  Results: {passed}/{len(results)} passed, {failed}/{len(results)} failed")
    print("-" * 70)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    main()
