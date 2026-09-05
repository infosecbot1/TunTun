#if defined(__linux__)
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#endif

#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#if defined(__linux__)
#include <sys/syscall.h>
#ifndef AT_EMPTY_PATH
#define AT_EMPTY_PATH 0x1000
#endif
#endif

#if defined(__APPLE__)
#include <spawn.h>
#define CS_OPS_STATUS 0
#define CS_OPS_CDHASH 5
#define CS_CDHASH_LEN 20
#define CS_VALID 0x0001
#ifndef POSIX_SPAWN_START_SUSPENDED
#define POSIX_SPAWN_START_SUSPENDED 0x0080
#endif
int csops(pid_t pid, unsigned int ops, void *useraddr, size_t usersize);
extern char **environ;
#endif

static int tuntun_reap(pid_t pid) {
    int status = 0;
    while (waitpid(pid, &status, 0) == -1) {
        if (errno != EINTR) {
            return 70;
        }
    }
    if (WIFEXITED(status)) {
        return WEXITSTATUS(status);
    }
    if (WIFSIGNALED(status)) {
        return 128 + WTERMSIG(status);
    }
    return 70;
}

static void tuntun_kill_and_reap(pid_t pid) {
    if (pid <= 0 || pid == getpid() || pid == getppid()) {
        return;
    }
    kill(pid, SIGTERM);
    kill(pid, SIGKILL);
    (void)tuntun_reap(pid);
}

#if defined(__linux__)
int tuntun_spawn_execveat(int executable_fd, char *const argv[], char *const envp[]) {
    pid_t pid = fork();
    if (pid == -1) {
        return 70;
    }
    if (pid == 0) {
        if (setpgid(0, 0) == -1) {
            _exit(70);
        }
        syscall(SYS_execveat, executable_fd, "", argv, envp, AT_EMPTY_PATH);
        _exit(errno == EACCES ? 126 : 127);
    }
    if (setpgid(pid, pid) == -1 && errno != EACCES && errno != ESRCH) {
        tuntun_kill_and_reap(pid);
        return 70;
    }
    return tuntun_reap(pid);
}
#else
int tuntun_spawn_execveat(int executable_fd, char *const argv[], char *const envp[]) {
    (void)executable_fd;
    (void)argv;
    (void)envp;
    return 78;
}
#endif

#if defined(__APPLE__)
static int tuntun_same_vnode(int retained_fd, const char *path) {
    struct stat retained;
    struct stat named;
    if (fstat(retained_fd, &retained) == -1) {
        return 0;
    }
    if (lstat(path, &named) == -1) {
        return 0;
    }
    return retained.st_dev == named.st_dev && retained.st_ino == named.st_ino;
}

static int tuntun_child_codedirectory_verified(pid_t pid) {
    uint8_t cdhash[CS_CDHASH_LEN];
    uint32_t status = 0;
    memset(cdhash, 0, sizeof(cdhash));
    if (csops(pid, CS_OPS_CDHASH, cdhash, sizeof(cdhash)) == 0) {
        return 1;
    }
    if (csops(pid, CS_OPS_STATUS, &status, sizeof(status)) == 0) {
        return (status & CS_VALID) == CS_VALID;
    }
    return 0;
}

static int tuntun_add_dup2_action(
    posix_spawn_file_actions_t *actions,
    int source_fd,
    int target_fd
) {
    if (source_fd < 0) {
        return 1;
    }
    return posix_spawn_file_actions_adddup2(actions, source_fd, target_fd) == 0;
}

static int tuntun_add_close_action(
    posix_spawn_file_actions_t *actions,
    int source_fd,
    int other_source_fd
) {
    if (source_fd < 0 || source_fd == STDOUT_FILENO || source_fd == STDERR_FILENO) {
        return 1;
    }
    if (source_fd == other_source_fd) {
        return 1;
    }
    return posix_spawn_file_actions_addclose(actions, source_fd) == 0;
}

int tuntun_spawn_suspended_verified_start(
    int executable_fd,
    const char *path,
    char *const argv[],
    char *const envp[],
    int stdout_fd,
    int stderr_fd,
    pid_t *pid_out
) {
    posix_spawnattr_t attr;
    posix_spawn_file_actions_t actions;
    pid_t pid = 0;
    short flags = POSIX_SPAWN_START_SUSPENDED | POSIX_SPAWN_SETPGROUP;
    if (pid_out == NULL || executable_fd < 0 || path == NULL || argv == NULL) {
        return 70;
    }
    *pid_out = -1;
    if (!tuntun_same_vnode(executable_fd, path)) {
        return 78;
    }
    if (posix_spawnattr_init(&attr) != 0) {
        return 70;
    }
    if (posix_spawn_file_actions_init(&actions) != 0) {
        posix_spawnattr_destroy(&attr);
        return 70;
    }
    if (posix_spawnattr_setflags(&attr, flags) != 0) {
        posix_spawn_file_actions_destroy(&actions);
        posix_spawnattr_destroy(&attr);
        return 70;
    }
    if (posix_spawnattr_setpgroup(&attr, 0) != 0) {
        posix_spawn_file_actions_destroy(&actions);
        posix_spawnattr_destroy(&attr);
        return 70;
    }
    if (
        !tuntun_add_dup2_action(&actions, stdout_fd, STDOUT_FILENO) ||
        !tuntun_add_dup2_action(&actions, stderr_fd, STDERR_FILENO) ||
        !tuntun_add_close_action(&actions, stdout_fd, stderr_fd) ||
        !tuntun_add_close_action(&actions, stderr_fd, stdout_fd)
    ) {
        posix_spawn_file_actions_destroy(&actions);
        posix_spawnattr_destroy(&attr);
        return 70;
    }
    int rc = posix_spawn(&pid, path, &actions, &attr, argv, envp == NULL ? environ : envp);
    posix_spawn_file_actions_destroy(&actions);
    posix_spawnattr_destroy(&attr);
    if (rc != 0) {
        return 70;
    }
    if (pid <= 0 || pid == getpid() || pid == getppid()) {
        return 70;
    }
    if (!tuntun_same_vnode(executable_fd, path) || !tuntun_child_codedirectory_verified(pid)) {
        tuntun_kill_and_reap(pid);
        return 78;
    }
    if (kill(pid, SIGCONT) == -1) {
        tuntun_kill_and_reap(pid);
        return 70;
    }
    *pid_out = pid;
    return 0;
}

int tuntun_spawn_suspended_verified(
    int executable_fd,
    const char *path,
    char *const argv[],
    char *const envp[]
) {
    pid_t pid = 0;
    int rc = tuntun_spawn_suspended_verified_start(
        executable_fd,
        path,
        argv,
        envp,
        -1,
        -1,
        &pid
    );
    if (rc != 0) {
        return rc;
    }
    return tuntun_reap(pid);
}
#else
int tuntun_spawn_suspended_verified_start(
    int executable_fd,
    const char *path,
    char *const argv[],
    char *const envp[],
    int stdout_fd,
    int stderr_fd,
    pid_t *pid_out
) {
    (void)executable_fd;
    (void)path;
    (void)argv;
    (void)envp;
    (void)stdout_fd;
    (void)stderr_fd;
    (void)pid_out;
    return 78;
}

int tuntun_spawn_suspended_verified(
    int executable_fd,
    const char *path,
    char *const argv[],
    char *const envp[]
) {
    (void)executable_fd;
    (void)path;
    (void)argv;
    (void)envp;
    return 78;
}
#endif

int tuntun_preflight_spawn_bridge_present(void) {
    return 1;
}

#ifndef TUNTUN_PREFLIGHT_BRIDGE_LIBRARY
int main(int argc, char **argv) {
    if (argc > 1 && strcmp(argv[1], "--self-test") == 0) {
        return tuntun_preflight_spawn_bridge_present() == 1 ? 0 : 70;
    }
    return 78;
}
#endif
