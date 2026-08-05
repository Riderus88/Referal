from aiogram_dialog import Dialog

from bot.dialogs.main_menu import main_window
from bot.dialogs.our_groups import our_groups_window
from bot.dialogs.profile import profile_window, referral_link_window
from bot.dialogs.referrals import referrals_window
from bot.dialogs.settings import (
    broadcast_window,
    group_management_window,
    logs_window,
    reset_stats_confirm_window,
    settings_window,
    users_list_window,
)
from bot.dialogs.stats import stats_window, top_full_window

menu_dialog = Dialog(
    main_window,
    profile_window,
    referral_link_window,
    referrals_window,
    stats_window,
    top_full_window,
    our_groups_window,
    settings_window,
    group_management_window,
    logs_window,
    users_list_window,
    broadcast_window,
    reset_stats_confirm_window,
)

dialogs = [menu_dialog]
