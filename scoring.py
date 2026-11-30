def calculate_filler_score(filler_count: int, text: str) -> float:
    words = len(text.split())
    if words == 0:
        return 0.0
    rate  = filler_count / words
    score = max(0.0, 100.0 - (rate * 200))
    return round(score, 2)


def skill_rating(score: float) -> dict:
    """
    Map a 0-100 composite score to a human-readable rating label and colour.
    Used by the React dashboard badge.
    """
    if score >= 90:
        return {"label": "Expert Communicator",  "color": "yellow"}
    if score >= 75:
        return {"label": "Strong Candidate",      "color": "blue"}
    if score >= 60:
        return {"label": "Developing Speaker",    "color": "green"}
    if score >= 40:
        return {"label": "Needs Improvement",     "color": "orange"}
    return     {"label": "Beginner",              "color": "red"}
