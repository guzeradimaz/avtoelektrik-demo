from aiogram.fsm.state import State, StatesGroup


class BookFlow(StatesGroup):
    car = State()
    media = State()
    phone = State()


class FeedbackFlow(StatesGroup):
    text = State()


class AdminFlow(StatesGroup):
    review = State()
    fault = State()
