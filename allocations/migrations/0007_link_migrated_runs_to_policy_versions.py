from django.db import migrations

FORM_POLICY_LABEL = 'Options chosen on the allocation form'


def _saved_version(PolicyVersion, run):
    """Find the saved version named by an old run's label, preferring the project owner's policy if names clash."""
    name, separator, number = run.policy_label.rpartition(' v')
    if not separator or not number.isdigit():
        return None
    matches = PolicyVersion.objects.filter(policy__name=name, number=int(number))
    if matches.count() > 1:
        matches = matches.filter(policy__owner=run.project.owner)
    return matches.first() if matches.count() == 1 else None


def link_runs_to_versions(apps, schema_editor):
    """Link runs converted by 0006, which kept the saved policy's name but not a link to its version."""
    AllocationRun = apps.get_model('allocations', 'AllocationRun')
    PolicyVersion = apps.get_model('allocations', 'PolicyVersion')
    unlinked = AllocationRun.objects.filter(policy_version__isnull=True).exclude(policy_label=FORM_POLICY_LABEL)
    for run in unlinked:
        run.policy_version = _saved_version(PolicyVersion, run)
        if run.policy_version is not None:
            run.save(update_fields=['policy_version'])


class Migration(migrations.Migration):

    dependencies = [
        ('allocations', '0006_allocationrun_history'),
    ]

    operations = [
        migrations.RunPython(link_runs_to_versions, migrations.RunPython.noop),
    ]
