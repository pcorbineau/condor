#ifndef ACCESS_H
#define ACCESS_H

#include <stdbool.h>

typedef struct {
    bool is_admin;
    bool is_owner;
    bool has_share;
    bool locked;
} user_ctx;

/* Can the user edit the document? */
bool can_edit(const user_ctx *u);

/* Is a password acceptable? */
bool password_ok(int length, bool has_digit, bool has_symbol);

#endif
