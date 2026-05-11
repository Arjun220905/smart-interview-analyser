"""
scoring.py  —  score aggregation helpers
"""


def calculate_emotion_score(emotion_counts: dict) -> float:
    total = sum(emotion_counts.values())
    if total == 0:
        return 0.0
    happy   = emotion_counts.get("happy",   0)
    neutral = emotion_counts.get("neutral", 0)
    score   = ((happy * 1.0) + (neutral * 0.5)) / total
    return round(score * 100, 2)


def calculate_filler_score(filler_count: int, text: str) -> float:
    words = len(text.split())
    if words == 0:
        return 0.0
    rate  = filler_count / words
    score = max(0.0, 100.0 - (rate * 200))
    return round(score, 2)


def final_score(
    emotion_score:    float,
    filler_score:     float,
    grammar_score:    float = 0.0,
    eye_contact:      float = 0.0,
    keyword_score:    float = 0.0,
    answer_score:     float = 0.0,
) -> float:
    """
    Weighted composite score across all six dimensions.

    Weights (must sum to 1.0):
      emotion    0.20
      filler     0.15
      grammar    0.20
      eye        0.15
      keyword    0.15
      answer     0.15
    """
    score = (
        emotion_score  * 0.20 +
        filler_score   * 0.15 +
        grammar_score  * 0.20 +
        eye_contact    * 0.15 +
        keyword_score  * 0.15 +
        answer_score   * 0.15
    )
    return round(score, 2)


def communication_score(text: str) -> int:
    words = len(text.split())
    if words > 50:
        return 90
    if words > 20:
        return 70
    return 50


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
