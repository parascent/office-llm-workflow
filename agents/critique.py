# agents/critique.py
from . import base
from .base import Agent, proposals_from_text


class CritiqueAgent(Agent):
    """Part A step 4 — yields schema recommendations one at a time, against
    the architect-authored checklist in prompts/critique.md."""
    __test__ = False
    prompt_file = "critique.md"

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
                            "content": "Noted. Give the NEXT recommendation, or DONE."})

    def _first(self, context):
        return {"role": "user",
                "content": f"{self.prompt}\n\nSCHEMA:\n{context['schema']}\n\n"
                           f"PASSING TESTS:\n{context['passing_tests']}\n\n"
                           "Give the FIRST recommendation."}
