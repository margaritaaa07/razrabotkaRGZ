from fastapi import HTTPException


class AppError(HTTPException):
    def __init__(self, status_code: int, code: str, detail: str):
        super().__init__(
            status_code=status_code,
            detail={"error": code, "detail": detail},
        )


class EntityNotFoundError(AppError):
    def __init__(self, detail: str = "Entity not found"):
        super().__init__(404, "NOT_FOUND", detail)


class ForbiddenActionError(AppError):
    def __init__(self, detail: str = "Action forbidden for this role"):
        super().__init__(403, "FORBIDDEN", detail)


class InvalidTransitionError(AppError):
    def __init__(self, detail: str = "Invalid state transition"):
        super().__init__(409, "INVALID_STATE", detail)


class ConditionFailedError(AppError):
    def __init__(self, detail: str = "Transition condition failed"):
        super().__init__(422, "CONDITION_FAILED", detail)