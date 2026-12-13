"""mastery_v1 uses 10,000 score units per point and 10,000 units per weight."""
VERSION = "mastery_v1"
MAX_SCORE = 1_000_000
INITIAL = 500_000


def score_after(before, weight_bp, result):
    if type(before) is not int or not 0 <= before <= MAX_SCORE:
        raise ValueError("Invalid score")
    if type(weight_bp) is not int or not 1 <= weight_bp <= 10000:
        raise ValueError("Invalid weight")
    if result == "correct":
        numerator = before * MAX_SCORE + 20 * weight_bp * (MAX_SCORE - before)
    elif result == "incorrect":
        numerator = before * (MAX_SCORE - 15 * weight_bp)
    elif result == "unassessed":
        return before
    else:
        raise ValueError("Invalid result")
    return (numerator + MAX_SCORE // 2) // MAX_SCORE


def mastery_status(score, attempts):
    if type(attempts) is not int or attempts < 0:
        raise ValueError("Invalid evidence count")
    if attempts == 0:
        return "unassessed", False
    if type(score) is not int or not 0 <= score <= MAX_SCORE:
        raise ValueError("Invalid score")
    if score < 500000:
        level = "weak"
    elif score < 750000:
        level = "consolidating"
    elif score < 900000:
        level = "proficient"
    else:
        level = "high"
    return level, attempts >= 3
