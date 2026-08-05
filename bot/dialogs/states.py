from aiogram.fsm.state import State, StatesGroup


class MenuSG(StatesGroup):
    main = State()
    profile = State()
    referral_link = State()
    referrals = State()
    stats = State()
    settings = State()
    group_management = State()
    broadcast = State()
    users_list = State()
    logs = State()
    top_full = State()
