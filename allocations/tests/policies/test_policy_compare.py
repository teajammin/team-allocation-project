from django.test import SimpleTestCase

from allocations.policies.compare import compare_rule_sets, describe_rule

TEAM_SIZE = {
    "type": "team_size", "is_hard": True, "priority": None,
    "settings": {"min_size": 4, "max_size": 5},
}
ATTAINMENT = {
    "type": "attainment", "is_hard": False, "priority": 2,
    "settings": {"max_spread": 15},
}


def messages(changes):
    return [change.message for change in changes]


class CompareRuleSetsTests(SimpleTestCase):
    def test_identical_sets_have_no_changes(self):
        self.assertEqual(compare_rule_sets([TEAM_SIZE, ATTAINMENT], [TEAM_SIZE, ATTAINMENT]), [])

    def test_order_does_not_matter(self):
        self.assertEqual(compare_rule_sets([TEAM_SIZE, ATTAINMENT], [ATTAINMENT, TEAM_SIZE]), [])

    def test_added_rule(self):
        changes = compare_rule_sets([TEAM_SIZE], [TEAM_SIZE, ATTAINMENT])
        self.assertEqual(messages(changes), ["Added Prior attainment"])
        self.assertEqual(changes[0].kind, "added")

    def test_removed_rule(self):
        changes = compare_rule_sets([TEAM_SIZE, ATTAINMENT], [TEAM_SIZE])
        self.assertEqual(messages(changes), ["Removed Prior attainment"])
        self.assertEqual(changes[0].kind, "removed")

    def test_changed_setting(self):
        stricter = {**ATTAINMENT, "settings": {"max_spread": 10}}
        changes = compare_rule_sets([ATTAINMENT], [stricter])
        self.assertEqual(messages(changes), ["Prior attainment: max_spread 15 to 10"])

    def test_soft_to_hard(self):
        hard = {**ATTAINMENT, "is_hard": True}
        changes = compare_rule_sets([ATTAINMENT], [hard])
        self.assertEqual(messages(changes), ["Prior attainment: soft to hard"])

    def test_priority_change(self):
        higher = {**ATTAINMENT, "priority": 1}
        changes = compare_rule_sets([ATTAINMENT], [higher])
        self.assertEqual(messages(changes), ["Prior attainment: priority 2 to 1"])

    def test_several_changes_to_one_rule(self):
        new = {**ATTAINMENT, "priority": 1, "settings": {"max_spread": 10}}
        self.assertEqual(len(compare_rule_sets([ATTAINMENT], [new])), 2)

    def test_unregistered_type_uses_raw_name(self):
        rule = {"type": "mystery", "is_hard": False, "priority": 1, "settings": {}}
        self.assertEqual(messages(compare_rule_sets([], [rule])), ["Added mystery"])


class DescribeRuleTests(SimpleTestCase):
    def test_soft_rule_with_priority_and_settings(self):
        self.assertEqual(describe_rule(ATTAINMENT), "Prior attainment (soft, priority 2): max_spread 15")

    def test_hard_rule_without_priority(self):
        self.assertEqual(describe_rule(TEAM_SIZE), "Team size (hard): max_size 5, min_size 4")
