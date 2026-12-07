import django.db.models.deletion
from django.db import migrations, models


def _rules_from_form_options(options):
    """Rebuild the rule list that the allocation form's options produced before runs saved their rules."""
    rules = [{
        'type': 'team_size', 'is_hard': True, 'priority': None,
        'settings': {'min_size': options['min_team_size'], 'max_size': options['max_team_size']},
    }]
    if options.get('check_gender'):
        rules.append({'type': 'gender', 'is_hard': False, 'priority': 1, 'settings': {}})
    if options.get('check_attainment'):
        rules.append({
            'type': 'attainment', 'is_hard': False, 'priority': 2,
            'settings': {'max_spread': options['max_spread']},
        })
    return rules


def convert_saved_settings(apps, schema_editor):
    """Turn runs saved with the old settings dictionary into the rule list and label used now."""
    AllocationRun = apps.get_model('allocations', 'AllocationRun')
    for run in AllocationRun.objects.all():
        if not isinstance(run.policies, dict):
            continue
        options = {'min_team_size': run.min_team_size, 'max_team_size': run.max_team_size, **run.policies}
        if 'rules' in options:
            run.policies = options['rules']
            run.policy_label = f"{options['saved_policy']} v{options['version']}"
        else:
            run.policies = _rules_from_form_options(options)
        run.save(update_fields=['policies', 'policy_label'])


class Migration(migrations.Migration):

    dependencies = [
        ('allocations', '0005_savedpolicy_policyversion'),
    ]

    operations = [
        migrations.AddField(
            model_name='allocationrun',
            name='cohort',
            field=models.JSONField(default=list),
        ),
        migrations.AddField(
            model_name='allocationrun',
            name='policy_label',
            field=models.CharField(default='Options chosen on the allocation form', max_length=220),
        ),
        migrations.AddField(
            model_name='allocationrun',
            name='policy_version',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name='allocation_runs', to='allocations.policyversion',
            ),
        ),
        migrations.AlterField(
            model_name='allocationrun',
            name='policies',
            field=models.JSONField(default=list),
        ),
        migrations.RunPython(convert_saved_settings, migrations.RunPython.noop),
    ]
