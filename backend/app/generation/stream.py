"""Extrai o texto de `answer` de um JSON que ainda está sendo gerado.

O LLM devolve JSON restrito ao schema `GeneratedAnswer`, em fragmentos que
podem cortar qualquer posição. O `AnswerDecoder` recebe os fragmentos e devolve
só o texto novo de `answer`, já sem os escapes do JSON.

Depende de `answer` ser o primeiro campo, que é a ordem do schema enviado ao
Ollama. Se não for, nada é entregue aos poucos, e a validação do JSON completo
(app.generation.answer) continua valendo.
"""
from __future__ import annotations

import json
import re

_OPENING = re.compile(r'\s*\{\s*"answer"\s*:\s*"')


def _complete_prefix(s: str) -> tuple[int, bool]:
    """(quantos caracteres de `s` já podem ser decodificados, a string fechou?)."""
    i = 0
    while i < len(s):
        if s[i] == '"':
            return i, True
        if s[i] != "\\":
            i += 1
            continue
        if i + 1 >= len(s):
            break
        if s[i + 1] != "u":
            i += 2
            continue
        if i + 6 > len(s):
            break
        # Um caractere fora do plano básico vem em dois \uXXXX (par substituto).
        if s[i + 2 : i + 4].lower() in ("d8", "d9", "da", "db"):
            following = s[i + 6 : i + 8]
            if following == "\\u":
                if i + 12 > len(s):
                    break
                i += 12
                continue
            if "\\u".startswith(following):
                break
        i += 6
    return i, False


class AnswerDecoder:
    def __init__(self) -> None:
        self._pending = ""  # recebido e ainda não decodificado
        self._started = False
        self._finished = False

    def feed(self, fragment: str) -> str:
        """Acrescenta um fragmento do JSON e devolve o texto novo de `answer`."""
        if self._finished:
            return ""
        self._pending += fragment
        if not self._started:
            opening = _OPENING.match(self._pending)
            if opening is None:
                return ""
            self._pending = self._pending[opening.end() :]
            self._started = True
        end, self._finished = _complete_prefix(self._pending)
        ready, self._pending = self._pending[:end], self._pending[end:]
        try:
            text = json.loads(f'"{ready}"', strict=False)
        except json.JSONDecodeError:
            self._finished = True  # escape inválido: a validação final vai recusar
            return ""
        # Um substituto sem par não pode ser codificado em UTF-8.
        return text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
