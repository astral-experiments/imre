#include <locale.h>
#include <pthread.h>
#include <stddef.h>
#include <stdio.h>
#include <stdint.h>
#include <wchar.h>

/* libc exposes the process locale as an implementation-defined C macro. */
locale_t imre_use_process_locale(void) {
    return uselocale(LC_GLOBAL_LOCALE);
}

/* Python's percent formatting always uses an ASCII radix. This immutable C
 * locale is shared by threads, each of which restores its own previous locale. */
static locale_t numeric_c_locale;
static pthread_once_t numeric_c_once = PTHREAD_ONCE_INIT;

static void init_numeric_c_locale(void) {
    numeric_c_locale = newlocale(LC_NUMERIC_MASK, "C", (locale_t)0);
}

int imre_format_ascii_double(char *buffer, size_t size, const char *format, double value) {
    if (pthread_once(&numeric_c_once, init_numeric_c_locale) != 0 || !numeric_c_locale)
        return -1;
    locale_t previous = uselocale(numeric_c_locale);
    if (!previous)
        return -1;
    int written = snprintf(buffer, size, format, value);
    uselocale(previous);
    return written;
}

/* The caller holds the locale lock and provides one output slot per input byte.
 * Return the first undecodable byte offset, or length on success. */
size_t imre_decode_locale_name(const char *name, size_t length,
                               uint32_t *points, size_t *count, int surrogateescape) {
    mbstate_t state = {0};
    size_t offset = 0;
    *count = 0;
    while (offset < length) {
        wchar_t ch;
        size_t size = mbrtowc(&ch, name + offset, length - offset + 1, &state);
        if (size == 0) {
            return length;
        }
        if (size != (size_t)-1 && size != (size_t)-2) {
            uint32_t point = (uint32_t)ch;
            if (point <= 0x10ffff && !(point >= 0xd800 && point <= 0xdfff)) {
                points[(*count)++] = point;
                offset += size;
                continue;
            }
        }
        if (!surrogateescape) {
            break;
        }
        points[(*count)++] = 0xdc00 + (unsigned char)name[offset++];
        state = (mbstate_t){0};
    }
    return offset;
}
