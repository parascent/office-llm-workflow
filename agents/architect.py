# agents/architect.py
from . import base
from .base import Agent, proposals_from_text


class ArchitectAgent(Agent):
    """Part B step 2 — proposes targeted section changes to the architecture doc,
    one at a time, applying the same checklist discipline the critique agent
    uses for a schema."""
    __test__ = False
    prompt_file = "architect.md"

    def propose(self, context):
        history = [{"role": "user",
                    "content": f"{self.prompt}\n\nDOCUMENT:\n{context['doc']}\n\n"
                               "Propose the FIRST change."}]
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
                            "content": "Noted. Next change, or DONE."})
