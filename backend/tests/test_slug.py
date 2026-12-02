import pytest

from app.core.slug import SLUG_MAX, is_valid_slug, slugify


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Royal Wedding 2026", "royal-wedding-2026"),
        ("  Vinutha & Mayuresh  ", "vinutha-mayuresh"),
        ("Ça va très bien", "ca-va-tres-bien"),
        ("--hello--", "hello"),
        ("ಮದುವೆ", ""),
    ],
)
def test_slugify(text, expected):
    assert slugify(text) == expected


def test_slugify_truncates_long_text():
    assert len(slugify("a" * 100)) <= SLUG_MAX
    assert is_valid_slug(slugify("a" * 100))