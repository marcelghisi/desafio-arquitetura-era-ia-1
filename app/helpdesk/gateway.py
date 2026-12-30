from openai import OpenAI

from .ports import LanguageModel


class Gateway(LanguageModel):
    def __init__(self, base_url: str, api_key: str):
        # why: quem repete a chamada é o gateway; repetir aqui também multiplicaria as tentativas
        self._client = OpenAI(base_url=base_url, api_key=api_key, max_retries=0)

    def complete(self, capability: str, task: str, content: str) -> str:
        response = self._client.chat.completions.create(
            model=capability,
            messages=[{"role": "user", "content": f"TASK: {task}\n{content}"}],
        )
        return response.choices[0].message.content
