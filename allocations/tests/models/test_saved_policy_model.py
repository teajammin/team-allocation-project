from django.test import TestCase

from allocations.models import SavedPolicy, User
from allocations.policies.attainment import AttainmentPolicy
from allocations.policies.registry import policies_to_list
from allocations.policies.team_size import TeamSizePolicy

RULES_V1 = policies_to_list([
    TeamSizePolicy(min_size=4, max_size=5),
    AttainmentPolicy(max_spread=15, priority=2),
])
RULES_V2 = policies_to_list([
    TeamSizePolicy(min_size=4, max_size=5),
    AttainmentPolicy(max_spread=10, priority=2),
])


def make_user(username):
    return User.objects.create_user(
        username=username,
        email=f'{username}@example.org',
        first_name='Test',
        last_name='User',
        password='Allocation123',
    )


class SavedPolicyVersionTests(TestCase):
    def setUp(self):
        self.owner = make_user('janedoe')
        self.policy = SavedPolicy.objects.create(owner=self.owner, name='SEG default')

    def test_no_versions_returns_none(self):
        self.assertIsNone(self.policy.latest_version())

    def test_first_version_is_number_one(self):
        version = self.policy.save_new_version(RULES_V1, self.owner)
        self.assertEqual(version.number, 1)

    def test_next_version_increments(self):
        self.policy.save_new_version(RULES_V1, self.owner)
        second = self.policy.save_new_version(RULES_V2, self.owner)
        self.assertEqual(second.number, 2)
        self.assertEqual(self.policy.latest_version(), second)

    def test_old_version_keeps_its_rules(self):
        first = self.policy.save_new_version(RULES_V1, self.owner)
        self.policy.save_new_version(RULES_V2, self.owner)
        first.refresh_from_db()
        self.assertEqual(first.rules, RULES_V1)

    def test_saved_version_cannot_be_edited(self):
        version = self.policy.save_new_version(RULES_V1, self.owner)
        version.rules = RULES_V2
        with self.assertRaises(ValueError):
            version.save()

    def test_versions_are_numbered_per_policy(self):
        other = SavedPolicy.objects.create(owner=self.owner, name='Other')
        self.policy.save_new_version(RULES_V1, self.owner)
        self.assertEqual(other.save_new_version(RULES_V1, self.owner).number, 1)

    def test_build_policies_gives_working_rules(self):
        version = self.policy.save_new_version(RULES_V1, self.owner)
        policies = version.build_policies()
        self.assertIsInstance(policies[1], AttainmentPolicy)
        self.assertEqual(policies[1].max_spread, 15)

    def test_str(self):
        version = self.policy.save_new_version(RULES_V1, self.owner)
        self.assertEqual(str(version), 'SEG default v1')


class VisibleToTests(TestCase):
    def setUp(self):
        self.owner = make_user('janedoe')
        self.other = make_user('johndoe')
        self.private = SavedPolicy.objects.create(owner=self.owner, name='Private')
        self.shared = SavedPolicy.objects.create(owner=self.owner, name='Shared', is_shared=True)

    def test_owner_sees_all_their_policies(self):
        self.assertCountEqual(SavedPolicy.visible_to(self.owner), [self.private, self.shared])

    def test_other_user_sees_only_shared(self):
        self.assertCountEqual(SavedPolicy.visible_to(self.other), [self.shared])
