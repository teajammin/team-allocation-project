"""Run an allocation for a project and save the outcome as an AllocationRun."""

from django.conf import settings

from allocations.allocator.engine import allocate
from allocations.models import FORM_POLICY_LABEL, AllocationRun
from allocations.policies.registry import policies_to_list
from allocations.policies.team_size import TeamSizePolicy


def run_allocation(project, policies, policy_version=None):
    """Allocate the project's cohort with given policies and save the run.

    The search finishes before anything is written, so no database transaction is held open while it works.
    policy_version is the saved policy version the policies were built from, or None if they came from the form.
    The run keeps its own copy of the cohort and rules, so it can be explained even after either changes.
    """
    students = list(project.students.all())
    result = allocate(students, policies, time_limit=settings.ALLOCATION_TIME_LIMIT)
    team_size = next(policy for policy in policies if isinstance(policy, TeamSizePolicy))
    return AllocationRun.objects.create(
        project=project,
        status=result.status.value,
        message=result.message,
        min_team_size=team_size.min_size,
        max_team_size=team_size.max_size,
        policies=policies_to_list(policies),
        policy_version=policy_version,
        policy_label=str(policy_version) if policy_version else FORM_POLICY_LABEL,
        cohort=[_student_snapshot(student) for student in students],
        teams=[_team_snapshot(team) for team in result.teams or []],
        violations=[_violation_snapshot(violation) for violation in result.violations],
    )


def _team_snapshot(team):
    """Copy a team with each student's policy data so the run stays interpretable if the cohort changes."""
    return {'name': team.name, 'students': [_student_snapshot(student) for student in team.students]}


def _student_snapshot(student):
    """Copy the student fields that export and the policies use."""
    return {
        'first_name': student.first_name,
        'last_name': student.last_name,
        'email': student.email,
        'gender': student.gender,
        'ethnicity': student.ethnicity,
        'c_score': student.c_score,
        'extra': student.extra,
    }


def _violation_snapshot(violation):
    """Copy an unmet condition into plain data that can be saved."""
    return {
        'policy_name': violation.policy_name,
        'team_name': violation.team_name,
        'message': violation.message,
        'is_hard': violation.is_hard,
    }
