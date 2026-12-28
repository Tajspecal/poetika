import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class GeminiTransliterationError(Exception):
    pass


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


def transliterate_text(text: str, *, api_key: str, model: str) -> dict[str, object]:
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{quote(model, safe='-_.')}:generateContent"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": [{"role": "user", "parts": [{"text": text}]}],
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
<<<<<<< HEAD
        try:
            google_error = json.loads(details).get("error", {})
        except json.JSONDecodeError:
            google_error = {}
        reasons = {
            detail.get("reason")
            for detail in google_error.get("details", [])
            if isinstance(detail, dict)
        }
        if "API_KEY_INVALID" in reasons:
            raise GeminiTransliterationError(
                "Gemini отклонил API-ключ (API_KEY_INVALID). "
                "Проверьте GEMINI_API_KEY и ограничения ключа."
            ) from error
        message = google_error.get("message") if isinstance(google_error, dict) else None
        if isinstance(message, str) and message:
            raise GeminiTransliterationError(
                f"Gemini вернул HTTP {error.code}: {message}"
            ) from error
=======
>>>>>>> cad0c3067fdd322eda36d336325bf81124f43a50
        raise GeminiTransliterationError(
            f"Gemini вернул HTTP {error.code}: {details}"
        ) from error
    except (URLError, TimeoutError) as error:
        raise GeminiTransliterationError(f"Не удалось подключиться к Gemini: {error}") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise GeminiTransliterationError(f"Не удалось прочитать ответ Gemini: {error}") from error

    candidates = result.get("candidates") if isinstance(result, dict) else None
    if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
        feedback = result.get("promptFeedback", {}) if isinstance(result, dict) else {}
        raise GeminiTransliterationError(f"Gemini не вернул текстовый ответ: {feedback or result}")

    content = candidates[0].get("content", {})
    parts = content.get("parts", []) if isinstance(content, dict) else []
    response_text = "".join(
        part.get("text", "") for part in parts if isinstance(part, dict)
    )
    if not response_text:
        raise GeminiTransliterationError("Gemini вернул пустой ответ.")

    try:
        data = json.loads(response_text)
    except json.JSONDecodeError as error:
        raise GeminiTransliterationError(
            f"Ответ Gemini не является корректным JSON: {error}"
        ) from error

    if not isinstance(data, dict):
        raise GeminiTransliterationError("Ответ Gemini должен быть JSON-объектом.")

    missing = [
        key for key in ("tg", "lat", "fa")
        if not isinstance(data.get(key), str) or not data[key]
    ]
    if missing:
        raise GeminiTransliterationError(
            f"В ответе нет непустых строковых полей: {', '.join(missing)}"
        )

    source = data.get("source")
    data["source"] = source if isinstance(source, str) and source in {"tg", "lat", "fa"} else ""
    data["unsure"] = data.get("unsure") if isinstance(data.get("unsure"), list) else []
    return data
