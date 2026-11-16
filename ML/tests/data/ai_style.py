def calculate_statistics(numbers: list) -> dict:
    """Calculate the mean and variance of a list of numbers.

    Args:
        numbers: A list of numeric values.

    Returns:
        A dictionary with the mean and the variance.
    """
    if not numbers:
        return {"mean": 0.0, "variance": 0.0}
    mean = sum(numbers) / len(numbers)
    variance = sum((n - mean) ** 2 for n in numbers) / len(numbers)
    return {"mean": mean, "variance": variance}


def normalize_text(text: str) -> str:
    """Lowercase the text and remove extra whitespace."""
    words = [word.strip().lower() for word in text.split() if word.strip()]
    return " ".join(words)