def average_marks(marks):
    total=0
    count=0
    for m in marks:
        if m>=0:
            total += m
            count += 1
    if count==0:
        return 0
    return total/count

def find_highest(marks):
    best = None
    for m in marks:
        if best is None or m > best:
            best = m
    return best


def grade_letter(score):
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    elif score >= 70:
        return "C"
    return "F"
