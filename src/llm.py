"""Ollama-Aufruf für die Tonfall-Klassifikation (Stufe 1)."""
import json
import time

import ollama

MODEL = "qwen3.5:9b"

# Reihenfolge = TDW-Labels 0, 1, 2. Vorher in der Dataset Card von
# gtfintechlab/fomc_communication prüfen, nicht raten.
LABELS = ["dovish", "hawkish", "neutral"]

# PLATZHALTER: Definitionen aus dem TDW-Annotationsleitfaden ergänzen, vor dem Lauf committen
PROMPT = """Analyse the following sentence from FOMC communication and categorize into following labels: "dovish", "hawkish", "neutral"."""


def build_schema(think):
    """JSON-Schema für format=.

    Felder: stance (enum = LABELS), confidence (Zahl 0-1), reason (Text), alle required.
    Ohne Thinking: reason, stance, confidence (erst begründen, dann entscheiden).
    Mit Thinking:  stance, confidence, reason (Überlegung steckt schon im Thinking).
    """
    stance_field = {"type": "string", "enum": LABELS}
    confidence_field = {"type": "number", "minimum": 0, "maximum": 1}
    reason_field = {"type": "string"}

    properties = {}
    if think:
        properties["stance"] = stance_field
        properties["confidence"] = confidence_field
        properties["reason"] = reason_field 
    else:
        properties["reason"] = reason_field
        properties["stance"] = stance_field
        properties["confidence"] = confidence_field

    schema = {
        "type": "object",
        "properties": properties,
        "required": ["stance", "reason", "confidence"],
    }
    return schema




def parse_answer(content):
    """JSON-Text des Modells -> (data, error).

    data ist das Dictionary mit stance, confidence, reason, wenn alles passt, sonst None.
    error ist None, wenn alles passt, sonst ein kurzer Text mit dem Grund.
    """

    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return None, "kein gültiges JSON"

    if data["stance"] not in LABELS:
        return None, f"unbekanntes Label: {data["stance"]}"

    return data, None

def classify_sentence(sentence, think):
    """Ein Satz -> dict mit stance, reason, confidence, eval_count, seconds, thinking, error, raw.

    ollama.chat(model, messages, format=build_schema(think), think=think,
                options={"temperature": 0})
    Zeit: time.perf_counter() direkt vor und nach dem Aufruf.
    Thinking über response.message.thinking (nicht response["message"]["thinking"]).
    """

    messages = [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": sentence},
    ]

    start = time.perf_counter()
    response = ollama.chat(
        model = MODEL,
        messages=messages,
        format=build_schema(think),
        think=think,
        options={"temperature": 0},
    )

    seconds = time.perf_counter() - start

    content = response.message.content
    data, error = parse_answer(content=content)

    if data is None:
        stance = None
        reason = None
        confidence = None
    else:
        stance = data["stance"]
        reason = data["reason"]
        confidence = data["confidence"]


    result = {
        "stance": stance,
        "reason": reason,
        "confidence": confidence,
        "seconds": seconds,
        "eval_count": response.eval_count,
        "thinking": response.message.thinking,
        "error": error,
        "raw": content,
    }

    return result