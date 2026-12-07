from dataclasses import dataclass

from .registry import POLICY_TYPES


@dataclass
class RuleChange:
    kind: str
    rule_type: str
    message: str


def compare_rule_sets(old_rules, new_rules):
    old_by_type = {rule["type"]: rule for rule in old_rules}
    new_by_type = {rule["type"]: rule for rule in new_rules}
    changes = []
    for rule_type in sorted(old_by_type.keys() | new_by_type.keys()):
        label = _label(rule_type)
        old = old_by_type.get(rule_type)
        new = new_by_type.get(rule_type)
        if old is None:
            changes.append(RuleChange("added", rule_type, f"Added {label}"))
        elif new is None:
            changes.append(RuleChange("removed", rule_type, f"Removed {label}"))
        else:
            for difference in _differences(old, new):
                changes.append(RuleChange("changed", rule_type, f"{label}: {difference}"))
    return changes


def _differences(old, new):
    differences = []
    if old["is_hard"] != new["is_hard"]:
        differences.append(f"{_hardness(old)} to {_hardness(new)}")
    if old.get("priority") != new.get("priority"):
        differences.append(f"priority {old.get('priority')} to {new.get('priority')}")
    old_settings = old.get("settings", {})
    new_settings = new.get("settings", {})
    for key in sorted(old_settings.keys() | new_settings.keys()):
        if old_settings.get(key) != new_settings.get(key):
            differences.append(f"{key} {old_settings.get(key)} to {new_settings.get(key)}")
    return differences


def _hardness(rule):
    return "hard" if rule["is_hard"] else "soft"


def _label(rule_type):
    policy_class = POLICY_TYPES.get(rule_type)
    return policy_class.name if policy_class else rule_type


def describe_rule(rule):
    """One line summary of a saved rule, e.g. 'Prior attainment (soft, priority 2): max_spread 15'."""
    details = _hardness(rule)
    if rule.get("priority") is not None:
        details += f", priority {rule['priority']}"
    text = f"{_label(rule['type'])} ({details})"
    settings = rule.get("settings", {})
    if settings:
        text += ": " + ", ".join(f"{key} {value}" for key, value in sorted(settings.items()))
    return text
