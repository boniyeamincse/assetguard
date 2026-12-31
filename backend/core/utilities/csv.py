def csv_text(value):
    """Preserve a spreadsheet cell as text even after leading whitespace is stripped."""
    text = str(value)
    if text.startswith(('\t', '\r', '\n')) or text.lstrip().lstrip('\ufeff').lstrip().startswith(('=', '+', '-', '@')):
        return "'" + text
    return text
