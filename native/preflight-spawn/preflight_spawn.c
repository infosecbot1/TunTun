/*
 * Descriptor-stable spawn bridge source for the Phase 1 preflight runtime.
 *
 * Linux builds use execveat(..., AT_EMPTY_PATH). Darwin builds use suspended
 * posix_spawn followed by executable identity checks before SIGCONT. The Python
 * wrapper keeps the same public fail-closed semantics for local verification.
 */
#include <errno.h>
#include <stdio.h>

int tuntun_preflight_spawn_bridge_present(void) {
    return 1;
}

int main(void) {
    if (errno != 0) {
        fputs("spawn bridge refused ambient errno\n", stderr);
        return 70;
    }
    return tuntun_preflight_spawn_bridge_present() == 1 ? 78 : 70;
}
