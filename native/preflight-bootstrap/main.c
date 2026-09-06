/*
 * Tuntun Phase 1 preflight bootstrap launcher.
 *
 * This executable is the clean-install authority boundary. It opens the
 * candidate and owner-kit inputs before Python starts, retains nofollow
 * descriptors across exec, and hands only descriptor numbers to the hidden
 * native-bootstrap Python module.
 */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#ifndef O_CLOEXEC
#define O_CLOEXEC 0
#endif

#ifndef O_NOFOLLOW
#define O_NOFOLLOW 0
#endif

#define TUNTUN_MAX_BOOTSTRAP_FILE_BYTES 65536
#define TUNTUN_MAX_RUNTIME_EXECUTABLE_BYTES 268435456
#define TUNTUN_RUNTIME_PYTHON_PATH "preflight-runtime/bin/python3.12"

static int tuntun_clear_cloexec(int fd) {
    int flags = fcntl(fd, F_GETFD);
    if (flags == -1) {
        return -1;
    }
    return fcntl(fd, F_SETFD, flags & ~FD_CLOEXEC);
}

static int tuntun_regular_file_fd_valid(int fd, off_t max_bytes, int require_executable) {
    struct stat metadata;
    if (fstat(fd, &metadata) == -1) {
        return 0;
    }
    if (!S_ISREG(metadata.st_mode)) {
        return 0;
    }
    if (metadata.st_size < 0 || metadata.st_size > max_bytes) {
        return 0;
    }
    if (require_executable && (metadata.st_mode & 0111) == 0) {
        return 0;
    }
    return 1;
}

static int tuntun_open_regular_file(const char *path, off_t max_bytes, int require_executable) {
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd == -1) {
        return -1;
    }
    if (
        !tuntun_regular_file_fd_valid(fd, max_bytes, require_executable) ||
        tuntun_clear_cloexec(fd) == -1
    ) {
        close(fd);
        return -1;
    }
    return fd;
}

static int tuntun_open_regular_file_at(
    int parent_fd,
    const char *relative_path,
    off_t max_bytes,
    int require_executable
) {
    int fd = openat(parent_fd, relative_path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd == -1) {
        return -1;
    }
    if (
        !tuntun_regular_file_fd_valid(fd, max_bytes, require_executable) ||
        tuntun_clear_cloexec(fd) == -1
    ) {
        close(fd);
        return -1;
    }
    return fd;
}

static int tuntun_path_matches_fd(int fd, const char *path) {
    struct stat retained;
    struct stat named;
    if (fstat(fd, &retained) == -1) {
        return 0;
    }
    if (lstat(path, &named) == -1) {
        return 0;
    }
    return retained.st_dev == named.st_dev && retained.st_ino == named.st_ino;
}

static int tuntun_open_candidate_dir(const char *path) {
    struct stat metadata;
    int fd = open(path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (fd == -1) {
        return -1;
    }
    if (fstat(fd, &metadata) == -1 || !S_ISDIR(metadata.st_mode)) {
        close(fd);
        return -1;
    }
    if (tuntun_clear_cloexec(fd) == -1) {
        close(fd);
        return -1;
    }
    return fd;
}

static int tuntun_open_manifest_at(int candidate_fd) {
    int fd = openat(candidate_fd, "release-manifest.json", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd == -1) {
        return -1;
    }
    if (
        !tuntun_regular_file_fd_valid(fd, TUNTUN_MAX_BOOTSTRAP_FILE_BYTES, 0) ||
        tuntun_clear_cloexec(fd) == -1
    ) {
        close(fd);
        return -1;
    }
    return fd;
}

static int tuntun_fd_string(int fd, char *buffer, size_t length) {
    int written = snprintf(buffer, length, "%d", fd);
    return written > 0 && (size_t)written < length;
}

int main(int argc, char **argv) {
    int candidate_fd = -1;
    int manifest_fd = -1;
    int authorization_fd = -1;
    int owner_trust_fd = -1;
    int owner_presence_fd = -1;
    int runtime_python_fd = -1;
    char candidate_fd_arg[32];
    char manifest_fd_arg[32];
    char authorization_fd_arg[32];
    char owner_trust_fd_arg[32];
    char owner_presence_fd_arg[32];
    char runtime_python_path[4096];
    char *python_argv[28];
    char *const closed_env[] = {
        "LANG=C",
        "LC_ALL=C",
        "PATH=/usr/bin:/bin:/usr/sbin:/sbin",
        NULL,
    };
    int index = 0;

    if (argc != 5) {
        fputs("usage: preflight-bootstrap CANDIDATE AUTHORIZATION OWNER_TRUST PRESENCE\n", stderr);
        return 64;
    }
    for (int item = 1; item < argc; item++) {
        if (argv[item] == NULL || argv[item][0] == '\0') {
            fputs("invalid bootstrap path\n", stderr);
            return 65;
        }
    }

    candidate_fd = tuntun_open_candidate_dir(argv[1]);
    manifest_fd = candidate_fd < 0 ? -1 : tuntun_open_manifest_at(candidate_fd);
    runtime_python_fd = candidate_fd < 0 ? -1 : tuntun_open_regular_file_at(
        candidate_fd,
        TUNTUN_RUNTIME_PYTHON_PATH,
        TUNTUN_MAX_RUNTIME_EXECUTABLE_BYTES,
        1
    );
    authorization_fd = tuntun_open_regular_file(argv[2], TUNTUN_MAX_BOOTSTRAP_FILE_BYTES, 0);
    owner_trust_fd = tuntun_open_regular_file(argv[3], TUNTUN_MAX_BOOTSTRAP_FILE_BYTES, 0);
    owner_presence_fd = tuntun_open_regular_file(argv[4], TUNTUN_MAX_BOOTSTRAP_FILE_BYTES, 0);
    if (
        candidate_fd < 0 ||
        manifest_fd < 0 ||
        runtime_python_fd < 0 ||
        authorization_fd < 0 ||
        owner_trust_fd < 0 ||
        owner_presence_fd < 0
    ) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    if (
        !tuntun_fd_string(candidate_fd, candidate_fd_arg, sizeof(candidate_fd_arg)) ||
        !tuntun_fd_string(manifest_fd, manifest_fd_arg, sizeof(manifest_fd_arg)) ||
        !tuntun_fd_string(authorization_fd, authorization_fd_arg, sizeof(authorization_fd_arg)) ||
        !tuntun_fd_string(owner_trust_fd, owner_trust_fd_arg, sizeof(owner_trust_fd_arg)) ||
        !tuntun_fd_string(owner_presence_fd, owner_presence_fd_arg, sizeof(owner_presence_fd_arg))
    ) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    int runtime_path_length = snprintf(
        runtime_python_path,
        sizeof(runtime_python_path),
        "%s/%s",
        argv[1],
        TUNTUN_RUNTIME_PYTHON_PATH
    );
    if (runtime_path_length <= 0 || (size_t)runtime_path_length >= sizeof(runtime_python_path)) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    if (!tuntun_path_matches_fd(runtime_python_fd, runtime_python_path)) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }

    python_argv[index++] = runtime_python_path;
    python_argv[index++] = "-I";
    python_argv[index++] = "-S";
    python_argv[index++] = "-m";
    python_argv[index++] = "tuntun_core.deploy.native_bootstrap_cli";
    python_argv[index++] = "--native-bootstrap-context-fd";
    python_argv[index++] = candidate_fd_arg;
    python_argv[index++] = "--candidate-dir";
    python_argv[index++] = argv[1];
    python_argv[index++] = "--manifest-fd";
    python_argv[index++] = manifest_fd_arg;
    python_argv[index++] = "--authorization";
    python_argv[index++] = argv[2];
    python_argv[index++] = "--authorization-fd";
    python_argv[index++] = authorization_fd_arg;
    python_argv[index++] = "--owner-trust";
    python_argv[index++] = argv[3];
    python_argv[index++] = "--owner-trust-fd";
    python_argv[index++] = owner_trust_fd_arg;
    python_argv[index++] = "--owner-presence";
    python_argv[index++] = argv[4];
    python_argv[index++] = "--owner-presence-fd";
    python_argv[index++] = owner_presence_fd_arg;
    python_argv[index] = NULL;

    execve(runtime_python_path, python_argv, closed_env);
    fprintf(stderr, "native bootstrap exec failed: %s\n", strerror(errno));
    return 70;
}
