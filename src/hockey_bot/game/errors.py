"""Domain errors carry a Russian message that can be shown to the player as is."""


class GameError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFound(GameError):
    pass


class Forbidden(GameError):
    pass


class StaleAction(GameError):
    """Button from an old screen or an old match stage."""


class AlreadyDone(GameError):
    """Repeated press: the action was already applied."""


class NotEnoughCoins(GameError):
    pass
