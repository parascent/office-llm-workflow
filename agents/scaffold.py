# agents/scaffold.py
from . import base
from .base import Agent, proposals_from_text


class ScaffoldAgent(Agent):
    """Part B step 4 — yields scaffolding files from the finalized architecture
    doc, one file at a time."""
    __test__ = False
    prompt_file = "scaffold.md"

    def propose(self, context):
        history = [{"role": "user",
                    "content": f"{self.prompt}\n\nDOCUMENT:\n{context['doc']}\n\n"
                               "Generate the FIRST file."}]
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
                            "content": "Written. Next file, or DONE."})
