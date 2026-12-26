"""Compatibility annotations for local adapters, independent of registry pins."""


def reviewed_local_adapter(original, rule):
    adapter = rule.get("local_adapter")
    if adapter is None:
        return None
    if (adapter["project_id"], adapter["file_id"]) != (original["projectID"], original["fileID"]):
        return None
    return adapter
