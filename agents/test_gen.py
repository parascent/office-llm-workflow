# agents/test_gen.py
from . import base
from .base import Agent, proposals_from_text


class TestGenAgent(Agent):
    """Part A step 2 — yields SQL tests one at a time.

    Stateless multi-turn: keeps asking for "the next test" until the model
    emits DONE or a BLOCKING marker (missing mock endpoint).
    """
    __test__ = False  # not a pytest test class
    prompt_file = "test_gen.md"

    def propose(self, context):
        history = [self._system_user(context)]
        while True:
            raw = base.call_model(history, self.config)
            history.append({"role": "assistant", "content": raw})
            proposals = list(proposals_from_text(raw))
            if not proposals:
                break
            p = proposals[0]
            if p.name == "DONE":
                # sentinel: stop without yielding a phantom proposal
                break
            if p.name == "BLOCKING":
                # flag: yield so the orchestrator can halt on the missing mock
                yield p
                break
            yield p
            history.append({"role": "user",
                            "content": "Approved. Generate the NEXT test, or DONE."})

    def _system_user(self, context):
        user = (f"{self.prompt}\n\n"
                f"SCHEMA:\n{context['schema']}\n\n"
                f"REQUIREMENTS:\n{context['requirements']}\n\n"
                f"MOCK_ENDPOINTS:\n{context['mock_endpoints']}\n\n"
                f"Generate the FIRST test.")
        return {"role": "user", "content": user}
