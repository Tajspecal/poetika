import argparse
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


SYSTEM_INSTRUCTION = """Ты эксперт по таджикской и персидской литературе и транслитератор.
Перепиши один и тот же текст тремя алфавитами: tg (таджикская кириллица),
lat (таджикская латиница), fa (персидское письмо). Это транслитерация, не перевод.
Сохрани все строки, пустые строки, повторы и порядок слов.
Верни JSON с полями source, tg, lat, fa, unsure; unsure должен быть списком.
Используй латиницу: а a, б b, в v, г g, ғ ğ, д d, ё yo, ж ž, з z,
и i, ӣ ī, й y, к k, қ q, л l, м m, н n, о o, п p, р r, с s, т t,
у u, ӯ ū, ф f, х x, ҳ h, ч č, ҷ j, ш š, ъ ʼ, э e, ю yu, я ya.
Для fa используй обычную персидскую орфографию и знаки ، ؛ ؟.
Верни только JSON."""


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
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{quote(model, safe='-_.')}:generateContent"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": [{"role": "user", "parts": [{"text": " ".join(args.text)}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    request = Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=60) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        print(f"Gemini вернул HTTP {error.code}:\n{details}", file=sys.stderr)
        return 1
    except URLError as error:
        print(f"Не удалось подключиться к Gemini: {error.reason}", file=sys.stderr)
        return 1
    except (TimeoutError, json.JSONDecodeError) as error:
        print(f"Не удалось прочитать ответ Gemini: {error}", file=sys.stderr)
        return 1

    parts = result.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    response_text = "".join(part.get("text", "") for part in parts)
    if not response_text:
        feedback = result.get("promptFeedback", {})
        print(f"Gemini не вернул текстовый ответ: {feedback or result}", file=sys.stderr)
        return 1

    try:
        data = json.loads(response_text)
    except json.JSONDecodeError as error:
        print(f"Ответ Gemini не является корректным JSON: {error}", file=sys.stderr)
        print(response_text, file=sys.stderr)
        return 1

    missing = [key for key in ("tg", "lat", "fa") if not isinstance(data.get(key), str) or not data[key]]
    if missing:
        print(f"В ответе нет непустых строковых полей: {', '.join(missing)}", file=sys.stderr)
        print(json.dumps(data, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1

    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
