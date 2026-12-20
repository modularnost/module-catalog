import json
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parent


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(filename):
    return json.loads((ROOT / filename).read_text(encoding="utf-8"), object_pairs_hook=reject_duplicate_keys)


def check_manifest(module, fixture):
    module_id = module["id"]
    install = module["install"]
    manifest = fixture.get("manifest")
    if not isinstance(manifest, dict):
        raise ValueError(f"{module_id}: missing manifest")
    if fixture.get("image") != install["image"] or fixture.get("kind") != install["kind"]:
        raise ValueError(f"{module_id}: fixture image or install kind differs")
    for key, expected in (("contract", module["requires"]["contract"]),
                          ("name", module["name"]), ("version", install["version"])):
        if manifest.get(key) != expected:
            raise ValueError(f"{module_id}: manifest {key} differs")
    grants = manifest.get("permissions", {})
    if not isinstance(grants, dict) or grants.keys() - {"required", "optional"}:
        raise ValueError(f"{module_id}: invalid manifest permissions")
    for group in ("required", "optional"):
        actual = grants.get(group, [])
        expected = module["permissions"][group]
        if not isinstance(actual, list) or not all(isinstance(p, str) for p in actual):
            raise ValueError(f"{module_id}: invalid {group} permissions")
        if sorted(actual) != sorted(expected):
            raise ValueError(f"{module_id}: manifest {group} permissions differ")


def validate(catalog=None):
    schema = read_json("catalog.schema.json")
    if catalog is None:
        catalog = read_json("catalog.json")
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(catalog)

    seen_ids = set()
    for module in catalog["modules"]:
        module_id = module["id"]
        if module_id.casefold() in seen_ids:
            raise ValueError(f"Duplicate module ID: {module_id}")
        seen_ids.add(module_id.casefold())
        permissions = module["permissions"]
        if set(permissions["required"]).intersection(permissions["optional"]):
            raise ValueError(f"{module_id}: a permission cannot be both required and optional")
        if module["install"]["kind"] != "manual":
            check_manifest(module, read_json(f"fixtures/{module_id}.json"))
        directory = ROOT / "screenshots" / module_id
        for screenshot in module.get("screenshots", []):
            path = ROOT / screenshot["path"]
            if path.parent != directory or not path.resolve().is_relative_to(directory) or not path.is_file():
                raise ValueError(f"Missing screenshot or screenshot outside screenshots/{module_id}/: {screenshot['path']}")


if __name__ == "__main__":
    validate()
    print("Catalog is valid.")
