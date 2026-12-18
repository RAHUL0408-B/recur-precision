"""Work budget: bounds the WORK done, not only the output size, so a rule
that can never match (e.g. 30 February) ends with a clear error instead of
freezing the program."""
from .errors import BudgetExceededError


class Budget:
    def __init__(self, max_idle_work=400_000):
        self.max_idle_work = max_idle_work
        self.idle = 0

    def spend(self, units):
        self.idle += units
        if self.idle > self.max_idle_work:
            raise BudgetExceededError(
                f"no further occurrence found after examining "
                f"{self.max_idle_work} candidate days. The rule may be "
                "unsatisfiable (for example 30 February). Raise the budget "
                "with Budget(max_idle_work=...) if this is intended.")

    def found(self):
        self.idle = 0
