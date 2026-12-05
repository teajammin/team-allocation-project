"""Safe spreadsheet representation of user-controlled CSV cells."""


def spreadsheet_cell(value):
    """Quote formula prefixes, including those hidden after leading whitespace."""
    text = str(value)
    if text.startswith(('\t', '\r', '\n')) or text.lstrip().startswith(('=', '+', '-', '@')):
        return "'" + text
    return value
