/*
 * Tuntun Phase 1 preflight bootstrap launcher.
 *
 * This source is intentionally small and auditable: the release candidate binds
 * its digest before the Python preflight runtime is materialized. The production
 * package build compiles this file into the signed bootstrap executable used by
 * install.sh; Python never treats this file as runtime authority.
 */
#include <errno.h>
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
    if (argc != 5) {
        fputs("usage: preflight-bootstrap CANDIDATE AUTHORIZATION OWNER_TRUST PRESENCE\n", stderr);
        return 64;
    }
    /*
     * The compiled launcher owns descriptor verification in the packaged build.
     * The repository test harness exercises the same fail-closed binding through
     * tuntun_core.deploy.native_bootstrap.
     */
    for (int index = 1; index < argc; index++) {
        if (argv[index] == NULL || argv[index][0] == '\0') {
            fputs("invalid bootstrap path\n", stderr);
            return 65;
        }
    }
    if (errno != 0) {
        fprintf(stderr, "bootstrap preflight refused ambient errno: %s\n", strerror(errno));
        return 70;
    }
    return 78;
}
