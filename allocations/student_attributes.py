"""Shared interpretation of the coded, self-reported student attributes."""

ATTRIBUTE_CHOICES = {
    'schedule': [('1', 'Yes'), ('2', 'No')],
    'ambition': [('1', 'Exceed workload'), ('2', 'Meet workload')],
}


def attribute_value(column, value):
    """Compare codes and CSV labels alike, without changing arbitrary extra columns.

    Historical imports retain labels such as '1: Yes'. A zero denotes an
    undisclosed answer in the supplied CSVs. Unknown values are kept distinct.
    """
    if column not in ATTRIBUTE_CHOICES or value is None:
        return value
    code = str(value).split(':', 1)[0].strip()
    if code in ('', '0'):
        return None
    if code in dict(ATTRIBUTE_CHOICES[column]):
        return code
    return value
