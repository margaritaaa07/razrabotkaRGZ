from typing import Any, Callable

from app.errors import (
    ForbiddenActionError,
    InvalidTransitionError,
    ConditionFailedError,
)


class Action:
    def __init__(
        self,
        code: str,
        roles: set[str],
        target_status: str | None = None,
        condition: Callable[[Any, Any], bool] | None = None,
        effect: Callable[[Any, Any], None] | None = None,
    ):
        self.code = code
        self.roles = roles
        self.target_status = target_status
        self.condition = condition
        self.effect = effect


class State:
    def __init__(self, code: str, actions: dict[str, Action]):
        self.code = code
        self.actions = actions

    def get_action(self, action_code: str, role: str, entity: Any, body: dict) -> Action:
        action = self.actions.get(action_code)
        if not action:
            raise InvalidTransitionError(
                f"Action '{action_code}' not allowed in state '{self.code}'"
            )
        if role not in action.roles:
            raise ForbiddenActionError(
                f"Role '{role}' cannot perform '{action_code}'"
            )
        if action.condition and not action.condition(entity, body):
            raise ConditionFailedError(
                f"Condition failed for action '{action_code}'"
            )
        return action

    def list_actions(self, role: str) -> list[str]:
        return [code for code, act in self.actions.items() if role in act.roles]


# Условия переходов 
def cond_approve(e, b) -> bool:
    return e.return_amount <= 50000 and e.reason in ("defect", "wrong_item")


def cond_reject(e, b) -> bool:
    return e.reason == "no_reason" or e.return_amount > 50000


def cond_receive_goods(e, b) -> bool:
    return not e.warehouse_received


def cond_refund(e, b) -> bool:
    return not e.accounting_refunded


# Эффекты действий 
def eff_receive_goods(e, b) -> None:
    e.warehouse_received = True
    e.status = "completed" if e.accounting_refunded else "warehouse_done"


def eff_refund(e, b) -> None:
    e.accounting_refunded = True
    e.status = "completed" if e.warehouse_received else "accounting_done"


# Классы состояний 
class CreatedState(State):
    def __init__(self):
        super().__init__("created", {
            "submit": Action("submit", {"customer"}, "on_review"),
            "cancel": Action("cancel", {"customer"}, "cancelled"),
        })


class OnReviewState(State):
    def __init__(self):
        super().__init__("on_review", {
            "return_for_revision": Action(
                "return_for_revision", {"operator"}, "needs_revision"
            ),
            "approve": Action("approve", {"operator"}, "approved", cond_approve),
            "reject": Action("reject", {"operator"}, "rejected", cond_reject),
            "expire": Action("expire", {"system"}, "expired"),
            "cancel": Action("cancel", {"customer"}, "cancelled"),
        })


class NeedsRevisionState(State):
    def __init__(self):
        super().__init__("needs_revision", {
            "submit": Action("submit", {"customer"}, "on_review"),
        })


class ApprovedState(State):
    def __init__(self):
        super().__init__("approved", {
            "receive_goods": Action(
                "receive_goods", {"warehouse"}, effect=eff_receive_goods
            ),
            "refund": Action(
                "refund", {"accounting"}, effect=eff_refund
            ),
            "cancel": Action("cancel", {"customer"}, "cancelled"),
        })


class WarehouseDoneState(State):
    def __init__(self):
        super().__init__("warehouse_done", {
            "refund": Action(
                "refund", {"accounting"}, effect=eff_refund
            ),
            "cancel": Action("cancel", {"customer"}, "cancelled"),
        })


class AccountingDoneState(State):
    def __init__(self):
        super().__init__("accounting_done", {
            "receive_goods": Action(
                "receive_goods", {"warehouse"}, effect=eff_receive_goods
            ),
            "cancel": Action("cancel", {"customer"}, "cancelled"),
        })


class FinalState(State):
    def __init__(self, code: str):
        super().__init__(code, {})


STATES: dict[str, State] = {
    "created": CreatedState(),
    "on_review": OnReviewState(),
    "needs_revision": NeedsRevisionState(),
    "approved": ApprovedState(),
    "warehouse_done": WarehouseDoneState(),
    "accounting_done": AccountingDoneState(),
    "completed": FinalState("completed"),
    "rejected": FinalState("rejected"),
    "expired": FinalState("expired"),
    "cancelled": FinalState("cancelled"),
}


def get_state(status: str) -> State:
    state = STATES.get(status)
    if not state:
        raise InvalidTransitionError(f"Unknown status '{status}'")
    return state