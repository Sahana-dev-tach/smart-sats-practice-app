"""
A stand-in for the OpenAI model, so agent tests never call a real AI.

It follows a script: each step either calls a tool or gives the final
answer. It also records what it was sent, so tests can check that no
secrets or other students' data reached the model.

    model = ScriptedModel(steps=[
        call_tool("find_questions", topic="Fractions"),
        answer({"question_ids": [...], "message": "Have a go!"}),
    ])
"""

import json
from dataclasses import dataclass, field
from typing import Any

from agno.models.base import Model
from agno.models.response import ModelResponse


def call_tool(name: str, **arguments) -> dict:
    return {"tool": name, "arguments": arguments}


def answer(content: Any) -> dict:
    """content may be a dict, a string, or a function that returns one (called when it is needed)."""
    return {"content": content}


def fail(error: Exception) -> dict:
    return {"error": error}


@dataclass
class ScriptedModel(Model):
    id: str = "scripted-test-model"
    name: str = "ScriptedModel"
    provider: str = "Test"
    steps: list[dict] = field(default_factory=list)
    sent_messages: list[str] = field(default_factory=list)
    offered_tools: list[str] = field(default_factory=list)
    tools_per_call: list[list[str]] = field(default_factory=list)  # one shared model can serve many agents
    all_messages: list[str] = field(default_factory=list)
    model_calls: int = 0

    async def ainvoke(self, messages, assistant_message, tools=None, **kwargs) -> ModelResponse:
        self.model_calls += 1
        self.sent_messages = [f"{m.role}: {m.content}" for m in messages]
        self.offered_tools = [tool["function"]["name"] for tool in tools or []]
        self.tools_per_call.append(self.offered_tools)
        self.all_messages.extend(self.sent_messages)

        if not self.steps:
            raise RuntimeError("The script has no more steps")
        step = self.steps.pop(0)

        if "error" in step:
            raise step["error"]
        if "tool" in step:
            tool_call = {
                "id": f"call_{self.model_calls}",
                "type": "function",
                "function": {"name": step["tool"], "arguments": json.dumps(step["arguments"])},
            }
            return ModelResponse(role="assistant", tool_calls=[tool_call])

        content = step["content"]
        if callable(content):
            content = content()
        if not isinstance(content, str):
            content = json.dumps(content)
        return ModelResponse(role="assistant", content=content)

    def everything_sent(self) -> str:
        """All text the model was sent on its last call, plus the tools it was offered."""
        return "\n".join(self.sent_messages + self.offered_tools)

    # Only the async path is used by the agents.
    def invoke(self, *args, **kwargs):
        raise NotImplementedError

    def invoke_stream(self, *args, **kwargs):
        raise NotImplementedError

    def ainvoke_stream(self, *args, **kwargs):
        raise NotImplementedError

    def _parse_provider_response(self, response, **kwargs):
        return response

    def _parse_provider_response_delta(self, response):
        return response
