"""Module wallet: ví mô phỏng (số dư, chuyển tiền, lịch sử, danh bạ, bạn bè) và rule "người lạ" 5 điều kiện.

API công khai: Transaction, Contact, Friend, create_transaction, CONDITION_KEYS.
Phát sự kiện: events.TRANSACTION_CREATED. Đẩy realtime: txn_incoming, wallet_changed.
"""
from app.modules.wallet.api import router
from app.modules.wallet.models import Contact, Friend, Transaction
from app.modules.wallet.service import block_return, compare_return, create_transaction, find_recipient, return_is_blocked
from app.modules.wallet.stranger_rules import CONDITION_KEYS

__all__ = ["router", "Contact", "Friend", "Transaction", "compare_return", "create_transaction",
           "find_recipient", "CONDITION_KEYS"]
