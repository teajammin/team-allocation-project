from .attainment import AttainmentPolicy
from .same_attribute import SameAttributePolicy
from .team_size import TeamSizePolicy
from .ethnicity import EthnicityPolicy
from .gender import GenderPolicy

POLICY_CLASSES = [
    TeamSizePolicy,
    GenderPolicy,
    AttainmentPolicy,
    SameAttributePolicy,
    EthnicityPolicy,
]

POLICY_TYPES = {
    policy_class.type_name: policy_class
    for policy_class in POLICY_CLASSES
}


def policy_from_dict(data):
    policy_type = data["type"]
    if policy_type not in POLICY_TYPES:
        raise ValueError(f"Unknown policy type: {policy_type}")
    policy_class = POLICY_TYPES[policy_type]
    return policy_class(
        **data.get("settings", {}),
        is_hard=data["is_hard"],
        priority=data.get("priority"),
    )


def policies_to_list(policies):
    return [policy.to_dict() for policy in policies]


def policies_from_list(data):
    return [policy_from_dict(item) for item in data]
