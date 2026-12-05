import json
from types import SimpleNamespace

from django.test import SimpleTestCase

from allocations.policies.attainment import AttainmentPolicy
from allocations.policies.base import Policy
from allocations.policies.ethnicity import EthnicityPolicy
from allocations.policies.gender import GenderPolicy
from allocations.policies.registry import (
    POLICY_TYPES,
    policies_from_list,
    policies_to_list,
    policy_from_dict,
)
from allocations.policies.same_attribute import SameAttributePolicy
from allocations.policies.team_size import TeamSizePolicy


def make_team(name, *scores):
    students = [SimpleNamespace(c_score=s, extra={"programme": "CS"}) for s in scores]
    return SimpleNamespace(name=name, students=students)


def sample_policies():
    return [
        TeamSizePolicy(min_size=4, max_size=5),
        AttainmentPolicy(max_spread=15, priority=2),
        SameAttributePolicy(column="programme", priority=4),
        GenderPolicy(priority=1),
        EthnicityPolicy(priority=3),
    ]


class ToDictTests(SimpleTestCase):
    def test_team_size_to_dict(self):
        policy = TeamSizePolicy(min_size=4, max_size=5)
        self.assertEqual(policy.to_dict(), {
            "type": "team_size",
            "is_hard": True,
            "priority": None,
            "settings": {"min_size": 4, "max_size": 5},
        })

    def test_attainment_to_dict(self):
        policy = AttainmentPolicy(max_spread=15, priority=2)
        self.assertEqual(policy.to_dict()["settings"], {"max_spread": 15})

    def test_same_attribute_to_dict(self):
        policy = SameAttributePolicy(column="programme", priority=4)
        self.assertEqual(policy.to_dict()["settings"], {"column": "programme"})

    def test_can_be_saved_as_json(self):
        data = policies_to_list(sample_policies())
        self.assertEqual(json.loads(json.dumps(data)), data)


class FromDictTests(SimpleTestCase):
    def test_round_trip_keeps_type_and_settings(self):
        for policy in sample_policies():
            rebuilt = policy_from_dict(policy.to_dict())
            self.assertIsInstance(rebuilt, type(policy))
            self.assertEqual(rebuilt.to_dict(), policy.to_dict())

    def test_round_trip_gives_same_violations(self):
        policy = AttainmentPolicy(max_spread=15, priority=2)
        teams = [make_team("Team 1", 40.0, 62.0)]
        rebuilt = policy_from_dict(policy.to_dict())
        self.assertEqual(rebuilt.evaluate(teams), policy.evaluate(teams))

    def test_list_round_trip(self):
        data = policies_to_list(sample_policies())
        self.assertEqual(policies_to_list(policies_from_list(data)), data)

    def test_unknown_type_raises(self):
        with self.assertRaises(ValueError):
            policy_from_dict({"type": "astrology", "is_hard": False, "settings": {}})

    def test_every_registered_key_matches_its_class(self):
        for key, policy_class in POLICY_TYPES.items():
            self.assertEqual(policy_class.type_name, key)

    def test_every_policy_class_is_registered(self):
        policy_classes = [
            policy_class for policy_class in Policy.__subclasses__()
            if policy_class.__module__.startswith("allocations.policies.")
        ]
        self.assertTrue(policy_classes)
        for policy_class in policy_classes:
            self.assertIs(POLICY_TYPES.get(policy_class.type_name), policy_class)
