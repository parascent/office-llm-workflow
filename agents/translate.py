# agents/translate.py
from . import base
from .base import Agent, proposals_from_text


class TranslateAgent(Agent):
    """Part A step 8 — yields models/controllers + migrations/rollback + API docs
    for the approved schema, one file at a time."""
    __test__ = False
    prompt_file = "translate.md"

    def propose(self, context):
        history = [self._first(context)]
        while True:
            raw = base.call_model(history, self.config)
            history.append({"role": "assistant", "content": raw})
            ps = list(proposals_from_text(raw))
            if not ps:
                break
            p = ps[0]
            if p.name == "DONE":
                break
            yield p
            history.append({"role": "user",
                            "content": "Written. Generate the NEXT artifact, or DONE."})

    def _first(self, context):
        return {"role": "user",
                "content": f"{self.prompt}\n\nSCHEMA:\n{context['schema']}\n\n"
                           f"LANGUAGE: {context['language']}\n"
                           f"FRAMEWORK: {context['framework']}\n"
                           "Generate the FIRST artifact."}
