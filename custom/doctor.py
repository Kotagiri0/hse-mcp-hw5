import asyncio
import hashlib
import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import httpx2
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client


def load_peers(path: Path) -> dict:
    peers = json.loads(path.read_text(encoding="utf-8"))
    for alias, peer in peers.items():
        url = urlsplit(peer["url"])
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
            raise ValueError(f"Некорректный адрес узла {alias}")
    return peers


def fingerprint(schema: dict | None) -> str | None:
    if schema is None:
        return None
    canonical = json.dumps(schema, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def schema_diff(reference: dict, candidate: dict) -> dict:
    old_properties = reference.get("properties", {})
    new_properties = candidate.get("properties", {})
    old_required = set(reference.get("required", []))
    new_required = set(candidate.get("required", []))
    common = old_properties.keys() & new_properties.keys()
    return {
        "required_added": sorted(new_required - old_required),
        "required_removed": sorted(old_required - new_required),
        "properties_added": sorted(new_properties.keys() - old_properties.keys()),
        "properties_removed": sorted(old_properties.keys() - new_properties.keys()),
        "type_changes": {
            key: {"reference": old_properties[key].get("type"), "candidate": new_properties[key].get("type")}
            for key in sorted(common)
            if old_properties[key].get("type") != new_properties[key].get("type")
        },
    }


def error_types(error: BaseException) -> list[str]:
    if isinstance(error, BaseExceptionGroup):
        return sorted({kind for cause in error.exceptions for kind in error_types(cause)})
    return [type(error).__name__]


@asynccontextmanager
async def connect(peer: dict):
    headers = {}
    if token_env := peer.get("token_env"):
        token = os.environ.get(token_env)
        if not token:
            raise KeyError("credential_missing")
        headers["Authorization"] = f"Bearer {token}"
    async with httpx2.AsyncClient(headers=headers, trust_env=False, follow_redirects=False) as http:
        async with streamable_http_client(peer["url"], http_client=http) as (read, write):
            async with ClientSession(read, write) as session:
                info = await session.initialize()
                yield session, info


async def inspect_peer(alias: str, peer: dict) -> dict:
    start = time.monotonic()
    try:
        async with asyncio.timeout(8):
            async with connect(peer) as (session, info):
                tools = {}
                visited = set()
                cursor = None
                while True:
                    page = await session.list_tools(params=types.PaginatedRequestParams(cursor=cursor))
                    for tool in page.tools:
                        if tool.name in tools:
                            raise ValueError("Повторяющееся имя инструмента")
                        tools[tool.name] = {
                            "input": tool.input_schema,
                            "output": tool.output_schema,
                        }
                    cursor = page.next_cursor
                    if cursor is None:
                        break
                    if cursor in visited or len(visited) >= 30:
                        raise ValueError("Некорректная или слишком длинная пагинация")
                    visited.add(cursor)

        return {
            "alias": alias,
            "status": "online",
            "server": info.server_info.name,
            "version": info.server_info.version,
            "protocol_version": info.protocol_version,
            "elapsed_ms": round((time.monotonic() - start) * 1000),
            "tools": tools,
        }
    except asyncio.TimeoutError:
        return {"alias": alias, "status": "timeout", "elapsed_ms": round((time.monotonic() - start) * 1000)}
    except Exception as error:
        return {"alias": alias, "status": "unavailable", "error_types": error_types(error),
                "elapsed_ms": round((time.monotonic() - start) * 1000)}


async def run_canaries(peer: dict, cases: list[dict]) -> dict:
    results = []
    try:
        async with asyncio.timeout(8):
            async with connect(peer) as (session, _):
                for case in cases:
                    response = await session.call_tool(case["tool"], case["arguments"])
                    text = [part.text for part in response.content if isinstance(part, types.TextContent)]
                    results.append({
                        "case": case["name"],
                        "expected": case["expected_text"],
                        "observed": text,
                        "is_error": response.is_error,
                        "passed": not response.is_error and text == [case["expected_text"]],
                    })
    except Exception as error:
        return {"status": "failed", "checks": results, "error_types": error_types(error)}
    return {"status": "passed" if all(result["passed"] for result in results) else "failed", "checks": results}


def compare(reference: dict, candidate: dict) -> dict:
    common = reference.keys() & candidate.keys()
    changes = []
    for name in sorted(common):
        old = reference[name]
        new = candidate[name]
        if old != new:
            changes.append({
                "tool": name,
                "input_changed": fingerprint(old["input"]) != fingerprint(new["input"]),
                "output_changed": fingerprint(old["output"]) != fingerprint(new["output"]),
                **schema_diff(old["input"], new["input"]),
            })
    missing = sorted(reference.keys() - candidate.keys())
    added = sorted(candidate.keys() - reference.keys())
    return {"missing_tools": missing, "added_tools": added, "changed_tools": changes,
            "same_contract": not missing and not changes}


def public_summary(peer: dict) -> dict:
    summary = {k: v for k, v in peer.items() if k != "tools"}
    if "tools" in peer:
        summary["tool_names"] = sorted(peer["tools"])
        summary["contract_sha256"] = fingerprint(peer["tools"])
    return summary


async def audit(peers: dict, reference: str, candidates: list[str], check_behavior: bool = False) -> dict:
    aliases = [reference, *candidates]
    if not candidates or len(candidates) > 8 or len(set(aliases)) != len(aliases):
        raise ValueError("Укажите эталон и от одного до восьми разных резервных узлов")
    unknown = sorted(set(aliases) - peers.keys())
    if unknown:
        raise ValueError(f"Неизвестные псевдонимы: {', '.join(unknown)}")

    main, *backups = await asyncio.gather(*(inspect_peer(alias, peers[alias]) for alias in aliases))
    results = []
    for backup in backups:
        item = public_summary(backup)
        if main["status"] == "online" and backup["status"] == "online":
            item.update(compare(main["tools"], backup["tools"]))
            item["verdict"] = "same_contract" if item["same_contract"] else "schema_drift"
        elif backup["status"] != "online":
            item["verdict"] = "unavailable"
        else:
            item["verdict"] = "reference_unavailable"
        results.append(item)
    compatible = [item["alias"] for item in results if item["verdict"] == "same_contract"]
    report = {"reference": public_summary(main), "candidates": results, "compatible_aliases": compatible}
    if not check_behavior:
        return report

    cases = peers[reference].get("canaries", [])
    if not cases:
        report["behavior_status"] = "no_canaries_configured"
        return report
    if len(cases) > 8:
        raise ValueError("Допускается не больше восьми контрольных примеров")
    if main["status"] != "online" or any(case["tool"] not in main["tools"] for case in cases):
        report["behavior_status"] = "reference_unavailable_or_tool_missing"
        return report

    baseline, *checks = await asyncio.gather(
        run_canaries(peers[reference], cases),
        *(run_canaries(peers[alias], cases) for alias in compatible),
    )
    report["reference"]["canaries"] = baseline
    by_alias = dict(zip(compatible, checks))
    for item in results:
        if item["alias"] in by_alias:
            item["canaries"] = by_alias[item["alias"]]
        else:
            item["canaries"] = {"status": "skipped_schema_or_connection"}
    report["behavior_status"] = "reference_passed" if baseline["status"] == "passed" else "reference_failed"
    report["verified_aliases"] = [alias for alias, outcome in by_alias.items()
                                  if baseline["status"] == "passed" and outcome["status"] == "passed"]
    return report
