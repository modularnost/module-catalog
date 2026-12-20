import unittest
from copy import deepcopy

from jsonschema import ValidationError

from validate import check_manifest, read_json, validate


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.catalog = read_json("catalog.json")
        self.builder = next(m for m in self.catalog["modules"] if m["id"] == "builder")
        self.fixture = read_json("fixtures/builder.json")

    def test_bad_catalog_metadata(self):
        for key, value in [
            ("id", "Bad_ID"), ("name", " "), ("requires", {"contract": 3}),
            ("permissions", ["stats:read"]), ("permissions", {"required": []}),
            ("permissions", {"required": ["a:b", "a:b"], "optional": []}),
            ("permissions", {"required": ["service::read"], "optional": []}),
        ]:
            with self.subTest(key=key, value=value), self.assertRaises(ValidationError):
                validate({"schema_version": 1, "modules": [dict(self.builder, **{key: value})]})

    def test_grant_overlap(self):
        self.builder["permissions"]["optional"].append("service:read")
        with self.assertRaisesRegex(ValueError, "both required and optional"):
            validate(self.catalog)

    def test_grants_are_sets_with_distinct_roles(self):
        grants = self.fixture["manifest"]["permissions"]
        grants["required"].reverse()
        check_manifest(self.builder, self.fixture)
        grants["optional"] = [grants["required"].pop()]
        with self.assertRaisesRegex(ValueError, "permissions differ"):
            check_manifest(self.builder, self.fixture)

    def test_reject_mismatched_fixtures(self):
        for key, value in [
            ("name", "Builder UI"), ("version", "9.0.0"), ("contract", 3),
            ("permissions", {"required": []}),
            ("permissions", dict(self.builder["permissions"], optional=["stats:read"])),
        ]:
            fixture = deepcopy(self.fixture)
            fixture["manifest"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_manifest(self.builder, fixture)
        for key, value in [("kind", "swarm_service"), ("image", "example.org/m@sha256:" + "a" * 64)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_manifest(self.builder, dict(self.fixture, **{key: value}))

    def test_manual_install_needs_only_instructions(self):
        manual = dict(self.builder, id="demo", install={
            "kind": "manual", "instructions_url": "https://example.org/setup"
        })
        validate({"schema_version": 1, "modules": [manual]})
