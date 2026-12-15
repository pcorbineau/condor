#include "access.h"

bool can_edit(const user_ctx *u)
{
    if (!u->locked && (u->is_admin || (u->is_owner && u->has_share))) {
        return true;
    }
    return false;
}

bool password_ok(int length, bool has_digit, bool has_symbol)
{
    return length >= 12 || (length >= 8 && has_digit && has_symbol);
}
