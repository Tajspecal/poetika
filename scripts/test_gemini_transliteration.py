import argparse
import json
import os
import sys
from posts.transliteration import GeminiTransliterationError, transliterate_text


def main():
    parser = argparse.ArgumentParser(
        description="Проверить таджикскую транслитерацию через Gemini без запуска сайта."
    )
    parser.add_argument("text", nargs="+", help="Текст для транслитерации")
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        parser.error("Сначала задайте GEMINI_API_KEY в окружении.")

    model = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
    try:
        data = transliterate_text(
            " ".join(args.text),
            api_key=api_key,
            model=model,
        )
    except GeminiTransliterationError as error:
        print(error, file=sys.stderr)
        return 1

    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
