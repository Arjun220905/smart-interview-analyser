import language_tool_python

_tool = None

def _get_tool():
    global _tool
    if _tool is None:
        _tool = language_tool_python.LanguageTool('en-US')
    return _tool

def grammar_score(text):
    matches = _get_tool().check(text)
    error_count = len(matches)
    words = len(text.split())
    if words == 0:
        return 0, 0
    score = max(0, 100 - (error_count / words) * 100)
    return round(score, 2), error_count