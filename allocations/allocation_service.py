"""Run an allocation for a project and save the outcome as an AllocationRun."""

from django.conf import settings

from allocations.allocator.engine import allocate
from allocations.models import AllocationRun


def run_allocation(project, policies, policy_settings):
    """Allocate the project's cohort with given policies and save the run.

    The search finishes before anything is written, so no database transaction is held open while it works.
    policy_settings is the configuration the user chose, kept so the run can be explained later.
    """
    students = list(project.students.all())
    result = allocate(students, policies, time_limit=settings.ALLOCATION_TIME_LIMIT)
    return AllocationRun.objects.create(
        project=project,
        status=result.status.value,
        message=result.message,
        min_team_size=policy_settings['min_team_size'],
        max_team_size=policy_settings['max_team_size'],
        policies=policy_settings,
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
