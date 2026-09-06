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
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#ifndef O_CLOEXEC
#define O_CLOEXEC 0
#endif

#ifndef O_NOFOLLOW
#define O_NOFOLLOW 0
#endif

#define TUNTUN_MAX_BOOTSTRAP_FILE_BYTES 65536
#define TUNTUN_MAX_RUNTIME_EXECUTABLE_BYTES 268435456
#define TUNTUN_MAX_RUNTIME_MANIFEST_BYTES 524288
#define TUNTUN_MAX_SOURCE_POLICY_BYTES 262144
#define TUNTUN_MAX_RUNTIME_TAR_BYTES 536870912
#define TUNTUN_RUNTIME_PYTHON_PATH "preflight-runtime/bin/python3.12"
#define TUNTUN_SOURCE_POLICY_PATH "security/phase1-preflight-source-policy-v1.json"
#define TUNTUN_RUNTIME_MANIFEST_PATH "preflight-runtime-manifest.json"
#define TUNTUN_RUNTIME_TAR_PATH "preflight-runtime.tar"
#define TUNTUN_RUNTIME_PYTHON_MANIFEST_PATH "bin/python3.12"
#define TUNTUN_MAX_RUNTIME_ID_BYTES 96

typedef struct {
    uint8_t data[64];
    uint32_t datalen;
    uint64_t bitlen;
    uint32_t state[8];
} tuntun_sha256_ctx;

static const uint32_t tuntun_sha256_k[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5,
    0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
    0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
    0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3,
    0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5,
    0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
};

static uint32_t tuntun_rotr(uint32_t value, uint32_t bits) {
    return (value >> bits) | (value << (32 - bits));
}

static void tuntun_sha256_transform(tuntun_sha256_ctx *ctx, const uint8_t data[]) {
    uint32_t a;
    uint32_t b;
    uint32_t c;
    uint32_t d;
    uint32_t e;
    uint32_t f;
    uint32_t g;
    uint32_t h;
    uint32_t i;
    uint32_t j;
    uint32_t m[64];

    for (i = 0, j = 0; i < 16; ++i, j += 4) {
        m[i] = ((uint32_t)data[j] << 24) |
               ((uint32_t)data[j + 1] << 16) |
               ((uint32_t)data[j + 2] << 8) |
               (uint32_t)data[j + 3];
    }
    for (; i < 64; ++i) {
        uint32_t s0 = tuntun_rotr(m[i - 15], 7) ^ tuntun_rotr(m[i - 15], 18) ^ (m[i - 15] >> 3);
        uint32_t s1 = tuntun_rotr(m[i - 2], 17) ^ tuntun_rotr(m[i - 2], 19) ^ (m[i - 2] >> 10);
        m[i] = m[i - 16] + s0 + m[i - 7] + s1;
    }

    a = ctx->state[0];
    b = ctx->state[1];
    c = ctx->state[2];
    d = ctx->state[3];
    e = ctx->state[4];
    f = ctx->state[5];
    g = ctx->state[6];
    h = ctx->state[7];

    for (i = 0; i < 64; ++i) {
        uint32_t s1 = tuntun_rotr(e, 6) ^ tuntun_rotr(e, 11) ^ tuntun_rotr(e, 25);
        uint32_t ch = (e & f) ^ ((~e) & g);
        uint32_t temp1 = h + s1 + ch + tuntun_sha256_k[i] + m[i];
        uint32_t s0 = tuntun_rotr(a, 2) ^ tuntun_rotr(a, 13) ^ tuntun_rotr(a, 22);
        uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint32_t temp2 = s0 + maj;
        h = g;
        g = f;
        f = e;
        e = d + temp1;
        d = c;
        c = b;
        b = a;
        a = temp1 + temp2;
    }

    ctx->state[0] += a;
    ctx->state[1] += b;
    ctx->state[2] += c;
    ctx->state[3] += d;
    ctx->state[4] += e;
    ctx->state[5] += f;
    ctx->state[6] += g;
    ctx->state[7] += h;
}

static void tuntun_sha256_init(tuntun_sha256_ctx *ctx) {
    ctx->datalen = 0;
    ctx->bitlen = 0;
    ctx->state[0] = 0x6a09e667;
    ctx->state[1] = 0xbb67ae85;
    ctx->state[2] = 0x3c6ef372;
    ctx->state[3] = 0xa54ff53a;
    ctx->state[4] = 0x510e527f;
    ctx->state[5] = 0x9b05688c;
    ctx->state[6] = 0x1f83d9ab;
    ctx->state[7] = 0x5be0cd19;
}

static void tuntun_sha256_update(tuntun_sha256_ctx *ctx, const uint8_t data[], size_t len) {
    for (size_t i = 0; i < len; ++i) {
        ctx->data[ctx->datalen] = data[i];
        ctx->datalen++;
        if (ctx->datalen == 64) {
            tuntun_sha256_transform(ctx, ctx->data);
            ctx->bitlen += 512;
            ctx->datalen = 0;
        }
    }
}

static void tuntun_sha256_final(tuntun_sha256_ctx *ctx, uint8_t hash[]) {
    uint32_t i = ctx->datalen;

    if (ctx->datalen < 56) {
        ctx->data[i++] = 0x80;
        while (i < 56) {
            ctx->data[i++] = 0x00;
        }
    } else {
        ctx->data[i++] = 0x80;
        while (i < 64) {
            ctx->data[i++] = 0x00;
        }
        tuntun_sha256_transform(ctx, ctx->data);
        memset(ctx->data, 0, 56);
    }

    ctx->bitlen += (uint64_t)ctx->datalen * 8;
    ctx->data[63] = (uint8_t)ctx->bitlen;
    ctx->data[62] = (uint8_t)(ctx->bitlen >> 8);
    ctx->data[61] = (uint8_t)(ctx->bitlen >> 16);
    ctx->data[60] = (uint8_t)(ctx->bitlen >> 24);
    ctx->data[59] = (uint8_t)(ctx->bitlen >> 32);
    ctx->data[58] = (uint8_t)(ctx->bitlen >> 40);
    ctx->data[57] = (uint8_t)(ctx->bitlen >> 48);
    ctx->data[56] = (uint8_t)(ctx->bitlen >> 56);
    tuntun_sha256_transform(ctx, ctx->data);

    for (i = 0; i < 4; ++i) {
        hash[i] = (ctx->state[0] >> (24 - i * 8)) & 0xff;
        hash[i + 4] = (ctx->state[1] >> (24 - i * 8)) & 0xff;
        hash[i + 8] = (ctx->state[2] >> (24 - i * 8)) & 0xff;
        hash[i + 12] = (ctx->state[3] >> (24 - i * 8)) & 0xff;
        hash[i + 16] = (ctx->state[4] >> (24 - i * 8)) & 0xff;
        hash[i + 20] = (ctx->state[5] >> (24 - i * 8)) & 0xff;
        hash[i + 24] = (ctx->state[6] >> (24 - i * 8)) & 0xff;
        hash[i + 28] = (ctx->state[7] >> (24 - i * 8)) & 0xff;
    }
}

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

static int tuntun_read_fd_bounded(int fd, char *buffer, size_t length, off_t max_bytes) {
    struct stat metadata;
    size_t total = 0;
    off_t original_offset;
    if (length == 0 || fstat(fd, &metadata) == -1) {
        return 0;
    }
    if (!S_ISREG(metadata.st_mode) || metadata.st_size < 0 || metadata.st_size > max_bytes) {
        return 0;
    }
    if ((size_t)metadata.st_size >= length) {
        return 0;
    }
    original_offset = lseek(fd, 0, SEEK_CUR);
    if (original_offset == (off_t)-1 || lseek(fd, 0, SEEK_SET) == (off_t)-1) {
        return 0;
    }
    while (total < (size_t)metadata.st_size) {
        ssize_t count = read(fd, buffer + total, (size_t)metadata.st_size - total);
        if (count <= 0) {
            (void)lseek(fd, original_offset, SEEK_SET);
            return 0;
        }
        total += (size_t)count;
    }
    buffer[total] = '\0';
    return lseek(fd, original_offset, SEEK_SET) != (off_t)-1;
}

static int tuntun_is_hex_digest(const char *value) {
    for (size_t index = 0; index < 64; index++) {
        char character = value[index];
        if (!((character >= '0' && character <= '9') || (character >= 'a' && character <= 'f'))) {
            return 0;
        }
    }
    return value[64] == '\0';
}

static int tuntun_extract_digest(const char *json, const char *field, char digest[65]) {
    char pattern[96];
    const char *start;
    int written = snprintf(pattern, sizeof(pattern), "\"%s\":\"", field);
    if (written <= 0 || (size_t)written >= sizeof(pattern)) {
        return 0;
    }
    start = strstr(json, pattern);
    if (start == NULL) {
        return 0;
    }
    start += written;
    memcpy(digest, start, 64);
    digest[64] = '\0';
    return start[64] == '"' && tuntun_is_hex_digest(digest);
}

static int tuntun_extract_runtime_id(const char *json, char runtime_id[TUNTUN_MAX_RUNTIME_ID_BYTES]) {
    const char *pattern = "\"runtime_id\":\"";
    const char *start = strstr(json, pattern);
    size_t length = 0;
    if (start == NULL) {
        return 0;
    }
    start += strlen(pattern);
    while (start[length] != '\0' && start[length] != '"') {
        char character = start[length];
        if (
            !((character >= 'a' && character <= 'z') ||
              (character >= '0' && character <= '9') ||
              character == '_' ||
              character == '-')
        ) {
            return 0;
        }
        length++;
        if (length >= TUNTUN_MAX_RUNTIME_ID_BYTES) {
            return 0;
        }
    }
    if (start[length] != '"' || length < strlen("preflight-runtime-")) {
        return 0;
    }
    if (memcmp(start, "preflight-runtime-", strlen("preflight-runtime-")) != 0) {
        return 0;
    }
    memcpy(runtime_id, start, length);
    runtime_id[length] = '\0';
    return 1;
}

static int tuntun_has_canonical_signature_field(const char *json) {
    const char *pattern = "\"signature_b64\":\"";
    const char *start = strstr(json, pattern);
    size_t index;
    if (start == NULL) {
        return 0;
    }
    start += strlen(pattern);
    for (index = 0; index < 88; index++) {
        char character = start[index];
        int base64_character =
            (character >= 'A' && character <= 'Z') ||
            (character >= 'a' && character <= 'z') ||
            (character >= '0' && character <= '9') ||
            character == '+' ||
            character == '/' ||
            character == '=';
        if (!base64_character) {
            return 0;
        }
    }
    return start[86] == '=' && start[87] == '=' && start[88] == '"';
}

static int tuntun_sha256_fd_hex(int fd, char digest_hex[65]) {
    tuntun_sha256_ctx ctx;
    uint8_t hash[32];
    uint8_t buffer[65536];
    off_t original_offset = lseek(fd, 0, SEEK_CUR);
    if (original_offset == (off_t)-1 || lseek(fd, 0, SEEK_SET) == (off_t)-1) {
        return 0;
    }
    tuntun_sha256_init(&ctx);
    while (1) {
        ssize_t count = read(fd, buffer, sizeof(buffer));
        if (count < 0) {
            (void)lseek(fd, original_offset, SEEK_SET);
            return 0;
        }
        if (count == 0) {
            break;
        }
        tuntun_sha256_update(&ctx, buffer, (size_t)count);
    }
    if (lseek(fd, original_offset, SEEK_SET) == (off_t)-1) {
        return 0;
    }
    tuntun_sha256_final(&ctx, hash);
    for (size_t index = 0; index < sizeof(hash); index++) {
        static const char hex[] = "0123456789abcdef";
        digest_hex[index * 2] = hex[hash[index] >> 4];
        digest_hex[index * 2 + 1] = hex[hash[index] & 0x0f];
    }
    digest_hex[64] = '\0';
    return 1;
}

static int tuntun_fd_digest_matches(int fd, const char *expected_digest) {
    char actual[65];
    if (!tuntun_is_hex_digest(expected_digest)) {
        return 0;
    }
    if (!tuntun_sha256_fd_hex(fd, actual)) {
        return 0;
    }
    return memcmp(actual, expected_digest, 65) == 0;
}

static int tuntun_owner_kit_file_fd_valid(int fd, off_t max_bytes) {
    struct stat metadata;
    if (fstat(fd, &metadata) == -1) {
        return 0;
    }
    if (!S_ISREG(metadata.st_mode)) {
        return 0;
    }
    if (metadata.st_nlink != 1) {
        return 0;
    }
    if (metadata.st_uid != geteuid()) {
        return 0;
    }
    if ((metadata.st_mode & 0777) != 0600) {
        return 0;
    }
    if (metadata.st_size < 0 || metadata.st_size > max_bytes) {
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

static int tuntun_open_owner_kit_file(const char *path) {
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd == -1) {
        return -1;
    }
    if (!tuntun_owner_kit_file_fd_valid(fd, TUNTUN_MAX_BOOTSTRAP_FILE_BYTES) ||
        tuntun_clear_cloexec(fd) == -1) {
        close(fd);
        return -1;
    }
    return fd;
}

static void tuntun_close_if_open(int *fd) {
    if (*fd >= 0) {
        close(*fd);
        *fd = -1;
    }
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

static int tuntun_verify_owner_authorization_bindings(
    int authorization_fd,
    const char *candidate_manifest_digest,
    const char *source_policy_digest,
    const char *runtime_manifest_digest,
    const char *runtime_tar_digest
) {
    char authorization_json[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + 1];
    char authorized_candidate_manifest_digest[65];
    char authorized_source_policy_digest[65];
    char authorized_runtime_manifest_digest[65];
    char authorized_runtime_tar_digest[65];

    if (
        !tuntun_read_fd_bounded(
            authorization_fd,
            authorization_json,
            sizeof(authorization_json),
            TUNTUN_MAX_BOOTSTRAP_FILE_BYTES
        ) ||
        !strstr(authorization_json, "\"purpose\":\"phase1.household-core.bootstrap.v1\"") ||
        !strstr(authorization_json, "\"owner_credential_id\":\"owner:external:v") ||
        !tuntun_has_canonical_signature_field(authorization_json) ||
        !tuntun_extract_digest(
            authorization_json,
            "candidate_manifest_sha256",
            authorized_candidate_manifest_digest
        ) ||
        !tuntun_extract_digest(
            authorization_json,
            "source_policy_sha256",
            authorized_source_policy_digest
        ) ||
        !tuntun_extract_digest(
            authorization_json,
            "preflight_runtime_manifest_sha256",
            authorized_runtime_manifest_digest
        ) ||
        !tuntun_extract_digest(
            authorization_json,
            "preflight_runtime_tar_sha256",
            authorized_runtime_tar_digest
        )
    ) {
        return 0;
    }
    return memcmp(authorized_candidate_manifest_digest, candidate_manifest_digest, 65) == 0 &&
           memcmp(authorized_source_policy_digest, source_policy_digest, 65) == 0 &&
           memcmp(authorized_runtime_manifest_digest, runtime_manifest_digest, 65) == 0 &&
           memcmp(authorized_runtime_tar_digest, runtime_tar_digest, 65) == 0;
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

static int tuntun_verify_candidate_artifacts(
    int candidate_fd,
    int manifest_fd,
    char candidate_manifest_digest[65],
    char source_policy_digest[65],
    char runtime_manifest_digest[65],
    char runtime_tar_digest[65],
    char runtime_python_digest[65],
    char runtime_id[TUNTUN_MAX_RUNTIME_ID_BYTES],
    int *runtime_tar_fd_out
) {
    char manifest_json[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + 1];
    char runtime_manifest_json[TUNTUN_MAX_RUNTIME_MANIFEST_BYTES + 1];
    int source_policy_fd = -1;
    int runtime_manifest_fd = -1;
    int runtime_tar_fd = -1;
    int ok = 0;

    if (
        !tuntun_sha256_fd_hex(manifest_fd, candidate_manifest_digest) ||
        !tuntun_read_fd_bounded(
            manifest_fd,
            manifest_json,
            sizeof(manifest_json),
            TUNTUN_MAX_BOOTSTRAP_FILE_BYTES
        ) ||
        !strstr(manifest_json, "\"schema_version\":\"tuntun.release-candidate.manifest.v1\"") ||
        !strstr(manifest_json, "\"candidate_version\":\"0.1.0-beta.1\"") ||
        !strstr(manifest_json, "\"release_tag\":\"v0.1.0-beta.1\"") ||
        !tuntun_extract_digest(manifest_json, "source_policy_sha256", source_policy_digest) ||
        !tuntun_extract_digest(
            manifest_json,
            "preflight_runtime_manifest_sha256",
            runtime_manifest_digest
        ) ||
        !tuntun_extract_digest(manifest_json, "preflight_runtime_tar_sha256", runtime_tar_digest)
    ) {
        return 0;
    }

    source_policy_fd = tuntun_open_regular_file_at(
        candidate_fd,
        TUNTUN_SOURCE_POLICY_PATH,
        TUNTUN_MAX_SOURCE_POLICY_BYTES,
        0
    );
    runtime_manifest_fd = tuntun_open_regular_file_at(
        candidate_fd,
        TUNTUN_RUNTIME_MANIFEST_PATH,
        TUNTUN_MAX_RUNTIME_MANIFEST_BYTES,
        0
    );
    runtime_tar_fd = tuntun_open_regular_file_at(
        candidate_fd,
        TUNTUN_RUNTIME_TAR_PATH,
        TUNTUN_MAX_RUNTIME_TAR_BYTES,
        0
    );
    ok = source_policy_fd >= 0 &&
         runtime_manifest_fd >= 0 &&
         runtime_tar_fd >= 0 &&
         tuntun_fd_digest_matches(source_policy_fd, source_policy_digest) &&
         tuntun_fd_digest_matches(runtime_manifest_fd, runtime_manifest_digest) &&
         tuntun_fd_digest_matches(runtime_tar_fd, runtime_tar_digest) &&
         tuntun_read_fd_bounded(
             runtime_manifest_fd,
             runtime_manifest_json,
             sizeof(runtime_manifest_json),
             TUNTUN_MAX_RUNTIME_MANIFEST_BYTES
         ) &&
         tuntun_extract_digest(runtime_manifest_json, "python_sha256", runtime_python_digest) &&
         strstr(
             runtime_manifest_json,
             "\"python_executable_path\":\"" TUNTUN_RUNTIME_PYTHON_MANIFEST_PATH "\""
         ) &&
         tuntun_extract_runtime_id(runtime_manifest_json, runtime_id);
    if (ok) {
        *runtime_tar_fd_out = runtime_tar_fd;
        runtime_tar_fd = -1;
    }
    tuntun_close_if_open(&source_policy_fd);
    tuntun_close_if_open(&runtime_manifest_fd);
    tuntun_close_if_open(&runtime_tar_fd);
    return ok;
}

static int tuntun_fd_string(int fd, char *buffer, size_t length) {
    int written = snprintf(buffer, length, "%d", fd);
    return written > 0 && (size_t)written < length;
}

static int tuntun_fsync_directory_path(const char *path) {
    int fd = open(path, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (fd == -1) {
        return 0;
    }
    int ok = fsync(fd) == 0;
    close(fd);
    return ok;
}

static int tuntun_wait_success(pid_t pid) {
    int status = 0;
    if (pid <= 0) {
        return 0;
    }
    while (waitpid(pid, &status, 0) == -1) {
        if (errno != EINTR) {
            return 0;
        }
    }
    return WIFEXITED(status) && WEXITSTATUS(status) == 0;
}

static int tuntun_verify_root_owned_nonwritable_path(
    const char *path,
    int require_directory,
    int require_executable,
    const char *digest
) {
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    struct stat metadata;
    struct stat named;
    int ok = 0;
    if (fd == -1) {
        return 0;
    }
    if (fstat(fd, &metadata) == -1 || lstat(path, &named) == -1) {
        close(fd);
        return 0;
    }
    ok =
        metadata.st_dev == named.st_dev &&
        metadata.st_ino == named.st_ino &&
        metadata.st_uid == 0 &&
        (metadata.st_mode & 0222) == 0;
    if (require_directory) {
        ok = ok && S_ISDIR(metadata.st_mode);
    } else {
        ok = ok &&
             S_ISREG(metadata.st_mode) &&
             (!require_executable || (metadata.st_mode & 0111) != 0) &&
             tuntun_fd_digest_matches(fd, digest);
    }
    if (require_directory) {
        ok = ok && fsync(fd) == 0;
    }
    close(fd);
    return ok;
}

static int tuntun_materialize_runtime_tar(
    int runtime_tar_fd,
    const char *runtime_id,
    const char *runtime_python_digest,
    char runtime_python_path[4096]
) {
    char parent_template[] = "/tmp/tuntun-preflight-runtime.XXXXXX";
    char root_path[4096];
    char bin_path[4096];
    char fd_path[64];
    char *parent_path;
    pid_t child;
    char *const closed_env[] = {
        "LANG=C",
        "LC_ALL=C",
        "PATH=/usr/bin:/bin:/usr/sbin:/sbin",
        NULL,
    };

    if (geteuid() != 0) {
        return 0;
    }
    parent_path = mkdtemp(parent_template);
    if (parent_path == NULL) {
        return 0;
    }
    if (
        snprintf(root_path, sizeof(root_path), "%s/%s", parent_path, runtime_id) <= 0 ||
        snprintf(root_path, sizeof(root_path), "%s/%s", parent_path, runtime_id) >=
            (int)sizeof(root_path) ||
        snprintf(bin_path, sizeof(bin_path), "%s/bin", root_path) <= 0 ||
        snprintf(bin_path, sizeof(bin_path), "%s/bin", root_path) >= (int)sizeof(bin_path) ||
        snprintf(
            runtime_python_path,
            4096,
            "%s/%s",
            root_path,
            TUNTUN_RUNTIME_PYTHON_MANIFEST_PATH
        ) <= 0 ||
        snprintf(
            runtime_python_path,
            4096,
            "%s/%s",
            root_path,
            TUNTUN_RUNTIME_PYTHON_MANIFEST_PATH
        ) >= 4096 ||
        mkdir(root_path, 0700) == -1 ||
        chown(parent_path, 0, 0) == -1 ||
        chown(root_path, 0, 0) == -1 ||
        snprintf(fd_path, sizeof(fd_path), "/dev/fd/%d", runtime_tar_fd) <= 0 ||
        snprintf(fd_path, sizeof(fd_path), "/dev/fd/%d", runtime_tar_fd) >= (int)sizeof(fd_path) ||
        tuntun_clear_cloexec(runtime_tar_fd) == -1
    ) {
        return 0;
    }

    child = fork();
    if (child == 0) {
        char *const tar_argv[] = {
            "tar",
            "-xf",
            fd_path,
            "-C",
            root_path,
            NULL,
        };
        execve("/usr/bin/tar", tar_argv, closed_env);
        _exit(127);
    }
    if (!tuntun_wait_success(child)) {
        return 0;
    }
    if (
        chown(bin_path, 0, 0) == -1 ||
        chmod(bin_path, 0555) == -1 ||
        chown(runtime_python_path, 0, 0) == -1 ||
        chmod(runtime_python_path, 0555) == -1 ||
        chown(root_path, 0, 0) == -1 ||
        chmod(root_path, 0555) == -1 ||
        chmod(parent_path, 0555) == -1
    ) {
        return 0;
    }
    return tuntun_verify_root_owned_nonwritable_path(bin_path, 1, 0, "0") &&
           tuntun_verify_root_owned_nonwritable_path(
               runtime_python_path,
               0,
               1,
               runtime_python_digest
           ) &&
           tuntun_verify_root_owned_nonwritable_path(root_path, 1, 0, "0") &&
           tuntun_fsync_directory_path(parent_path);
}

int main(int argc, char **argv) {
    int candidate_fd = -1;
    int manifest_fd = -1;
    int authorization_fd = -1;
    int owner_trust_fd = -1;
    int owner_presence_fd = -1;
    int runtime_tar_fd = -1;
    int runtime_python_fd = -1;
    char candidate_fd_arg[32];
    char manifest_fd_arg[32];
    char authorization_fd_arg[32];
    char owner_trust_fd_arg[32];
    char owner_presence_fd_arg[32];
    char candidate_manifest_digest[65];
    char source_policy_digest[65];
    char runtime_manifest_digest[65];
    char runtime_tar_digest[65];
    char runtime_python_digest[65];
    char runtime_id[TUNTUN_MAX_RUNTIME_ID_BYTES];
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
    authorization_fd = tuntun_open_owner_kit_file(argv[2]);
    owner_trust_fd = tuntun_open_owner_kit_file(argv[3]);
    owner_presence_fd = tuntun_open_owner_kit_file(argv[4]);
    if (
        candidate_fd < 0 ||
        manifest_fd < 0 ||
        authorization_fd < 0 ||
        owner_trust_fd < 0 ||
        owner_presence_fd < 0
    ) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    if (
        !tuntun_verify_candidate_artifacts(
            candidate_fd,
            manifest_fd,
            candidate_manifest_digest,
            source_policy_digest,
            runtime_manifest_digest,
            runtime_tar_digest,
            runtime_python_digest,
            runtime_id,
            &runtime_tar_fd
        ) ||
        !tuntun_verify_owner_authorization_bindings(
            authorization_fd,
            candidate_manifest_digest,
            source_policy_digest,
            runtime_manifest_digest,
            runtime_tar_digest
        ) ||
        !tuntun_materialize_runtime_tar(
            runtime_tar_fd,
            runtime_id,
            runtime_python_digest,
            runtime_python_path
        )
    ) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    runtime_python_fd = tuntun_open_regular_file(
        runtime_python_path,
        TUNTUN_MAX_RUNTIME_EXECUTABLE_BYTES,
        1
    );
    if (runtime_python_fd < 0) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    if (!tuntun_fd_digest_matches(runtime_python_fd, runtime_python_digest)) {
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
