"""The workload from the brief: about 300 students and every policy family."""

import random
import time

from django.test import SimpleTestCase

from allocations.allocator.engine import allocate
from allocations.allocator.initial_allocation import initial_allocation
from allocations.allocator.result import Status
from allocations.allocator.team_sizes import team_sizes
from allocations.policies.attainment import AttainmentPolicy
from allocations.policies.base import allocation_penalty
from allocations.policies.ethnicity import EthnicityPolicy
from allocations.policies.gender import MAN, NON_BINARY, WOMAN, GenderPolicy
from allocations.policies.same_attribute import SameAttributePolicy
from allocations.policies.team_size import TeamSizePolicy
from allocations.tests.allocator.helpers import make_student

REFERENCE_POLICIES = [
    TeamSizePolicy(min_size=4, max_size=5),
    GenderPolicy(priority=1),
    AttainmentPolicy(max_spread=15, priority=2),
    EthnicityPolicy(priority=3),
    SameAttributePolicy(column='schedule', priority=4),
]
SHORT_LIMIT = 2


def reference_cohort(size):
    """Return a cohort shaped like the sample data, including undisclosed values and a few non-binary students."""
    rng = random.Random(size)
    return [
        make_student(
            number,
            c_score=rng.randint(30, 90),
            gender=rng.choices([WOMAN, MAN, NON_BINARY, None], weights=[40, 50, 3, 7])[0],
            ethnicity=rng.choice(['1', '2', '3', '4', '5', None]),
            extra={'schedule': rng.choice(['1', '2'])},
        )
        for number in range(size)
    ]


class ReferenceWorkloadTestCase(SimpleTestCase):

    def setUp(self):
        self.students = reference_cohort(300)
        start = time.monotonic()
        self.result = allocate(self.students, REFERENCE_POLICIES, seed=1, time_limit=SHORT_LIMIT)
        self.elapsed = time.monotonic() - start

    def test_search_stops_at_its_time_limit(self):
        self.assertLess(self.elapsed, SHORT_LIMIT + 1)

    def test_every_student_is_in_exactly_one_valid_team(self):
        self.assertEqual(self.result.status, Status.SUCCESS)
        allocated = [student for team in self.result.teams for student in team.students]
        self.assertCountEqual(allocated, self.students)
        self.assertTrue(all(4 <= len(team.students) <= 5 for team in self.result.teams))

    def test_search_improves_on_the_first_allocation(self):
        first = initial_allocation(self.students, team_sizes(300, 4, 5))
        before = allocation_penalty(first, REFERENCE_POLICIES)
        self.assertLess(allocation_penalty(self.result.teams, REFERENCE_POLICIES), before)
