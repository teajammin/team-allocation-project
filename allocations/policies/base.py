from dataclasses import dataclass


@dataclass
class Violation:
    policy_name: str
    team_name: str
    message: str
    is_hard: bool
    severity: float = 1
    is_unavoidable: bool = False


class Policy:
    name = "Policy"
    type_name = None

    def __init__(self, is_hard=False, priority=None):
        self.is_hard = is_hard
        self.priority = priority

    def evaluate(self, teams):
        raise NotImplementedError

    def settings(self):
        return {}

    def to_dict(self):
        return {
            "type": self.type_name,
            "is_hard": self.is_hard,
            "priority": self.priority,
            "settings": self.settings(),
        }


def hard_violations_found(teams, policies):
    for policy in policies:
        if policy.is_hard and policy.evaluate(teams):
            return True
    return False


def get_violations(teams, policies):
    violations = []
    for policy in policies:
        violations.extend(policy.evaluate(teams))
    return violations


def allocation_penalty(teams, policies):
    hard_total = 0
    soft_totals = {}
    for policy in policies:
        amount = sum(v.severity for v in policy.evaluate(teams))
        if policy.is_hard:
            hard_total += amount
        else:
            priority = policy.priority if policy.priority is not None else 99
            soft_totals[priority] = soft_totals.get(priority, 0) + amount
    ordered = [soft_totals[p] for p in sorted(soft_totals)]
    return (hard_total, *ordered)
