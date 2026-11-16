def count_passed(marks):
    passed = 0
    for m in marks:
        if m >= 50:
            passed += 1
    return passed


def get_largest(items):
    biggest = None
    for it in items:
        if biggest is None or it > biggest:
            biggest = it
    return biggest


def calculate_statistics(numbers: list) -> dict:
    """Calculate the mean and variance of a list of numbers."""
    if not numbers:
        return {"mean": 0.0, "variance": 0.0}
    mean = sum(numbers) / len(numbers)
    variance = sum((n - mean) ** 2 for n in numbers) / len(numbers)
    return {"mean": mean, "variance": variance}