import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from doctor import audit, compare, fingerprint, load_peers, public_summary


def contract(argument: str, kind: str = "string") -> dict:
    return {"input": {"type": "object", "properties": {argument: {"type": kind}}, "required": [argument]},
            "output": None}


class ContractTests(unittest.TestCase):
    def test_equal_contract(self):
        main = {"lookup": contract("club_id")}
        candidate = {"lookup": contract("club_id"), "status": contract("detail")}
        result = compare(main, candidate)
        self.assertTrue(result["same_contract"])
        self.assertEqual(result["added_tools"], ["status"])

    def test_missing_tool_and_renamed_argument(self):
        main = {"lookup": contract("club_id"), "ping": contract("text")}
        candidate = {"lookup": contract("club")}
        result = compare(main, candidate)
        self.assertFalse(result["same_contract"])
        self.assertEqual(result["missing_tools"], ["ping"])
        change, = result["changed_tools"]
        self.assertEqual(change["required_added"], ["club"])
        self.assertEqual(change["required_removed"], ["club_id"])

    def test_changed_argument_type(self):
        result = compare({"lookup": contract("club_id")}, {"lookup": contract("club_id", "integer")})
        self.assertEqual(result["changed_tools"][0]["type_changes"], {
            "club_id": {"reference": "string", "candidate": "integer"},
        })

    def test_stable_hash_and_summary(self):
        self.assertEqual(fingerprint({"a": 1, "b": 2}), fingerprint({"b": 2, "a": 1}))
        summary = public_summary({"alias": "main", "tools": {"lookup": contract("club_id")}})
        self.assertNotIn("tools", summary)
        self.assertEqual(summary["tool_names"], ["lookup"])
        self.assertTrue(summary["contract_sha256"])

    def test_url_credentials_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "peers.json"
            path.write_text(json.dumps({"main": {"url": "http://user:pass@127.0.0.1/mcp"}}))
            with self.assertRaises(ValueError):
                load_peers(path)


class AuditTests(unittest.IsolatedAsyncioTestCase):
    async def test_unlisted_alias_rejected(self):
        with self.assertRaises(ValueError):
            await audit({"main": {}}, "main", ["unknown"])

    async def test_reference_unavailable(self):
        with patch("doctor.inspect_peer", side_effect=[
            {"alias": "main", "status": "unavailable"},
            {"alias": "backup", "status": "online", "tools": {"lookup": contract("club_id")}},
        ]):
            result = await audit({"main": {}, "backup": {}}, "main", ["backup"])
        self.assertEqual(result["candidates"][0]["verdict"], "reference_unavailable")
        self.assertEqual(result["compatible_aliases"], [])

    async def test_one_matching_and_one_unreachable(self):
        tools = {"lookup": contract("club_id")}
        with patch("doctor.inspect_peer", side_effect=[
            {"alias": "main", "status": "online", "tools": tools},
            {"alias": "mirror", "status": "online", "tools": tools},
            {"alias": "offline", "status": "unavailable"},
        ]):
            result = await audit({"main": {}, "mirror": {}, "offline": {}}, "main", ["mirror", "offline"])
        self.assertEqual(result["compatible_aliases"], ["mirror"])
        self.assertEqual(result["candidates"][1]["verdict"], "unavailable")

    async def test_behavior_checks_only_matching_schemas(self):
        tools = {"lookup": contract("club_id")}
        case = {"name": "orbit", "tool": "lookup", "arguments": {"club_id": "orbit"}, "expected_text": "Б-204"}
        peers = {"main": {"canaries": [case]}, "mirror": {}, "stale": {}, "drift": {}}
        with patch("doctor.inspect_peer", side_effect=[
            {"alias": "main", "status": "online", "tools": tools},
            {"alias": "mirror", "status": "online", "tools": tools},
            {"alias": "stale", "status": "online", "tools": tools},
            {"alias": "drift", "status": "online", "tools": {"lookup": contract("club")}},
        ]), patch("doctor.run_canaries", side_effect=[
            {"status": "passed", "checks": []},
            {"status": "passed", "checks": []},
            {"status": "failed", "checks": []},
        ]) as checks:
            result = await audit(peers, "main", ["mirror", "stale", "drift"], check_behavior=True)
        self.assertEqual(result["compatible_aliases"], ["mirror", "stale"])
        self.assertEqual(result["verified_aliases"], ["mirror"])
        self.assertEqual(result["candidates"][2]["canaries"]["status"], "skipped_schema_or_connection")
        self.assertEqual(checks.await_count, 3)


if __name__ == "__main__":
    unittest.main()
