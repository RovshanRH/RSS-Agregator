
import re


def classify_article(
    title: str,
    summary: str | None,
    themes
):
    text = f"{title} {summary or ''}".lower()

    matched_themes = []

    for theme in themes:
        keywords = [theme.name, *(theme.keywords or [])]

        for keyword in keywords:
            keyword = keyword.strip().lower()

            if not keyword:
                continue

            pattern = rf"(?<!\w){re.escape(keyword)}(?!\w)"

            if re.search(pattern, text):
                matched_themes.append(theme.id)
                break

    return matched_themes
