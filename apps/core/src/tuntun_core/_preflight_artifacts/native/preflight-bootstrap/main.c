#if defined(__linux__)
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#endif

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
#include <pwd.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#if defined(__linux__)
#include <sys/syscall.h>
#ifndef AT_EMPTY_PATH
#define AT_EMPTY_PATH 0x1000
#endif
#endif

#if defined(__APPLE__)
#include <libproc.h>
#include <spawn.h>
#ifndef POSIX_SPAWN_START_SUSPENDED
#define POSIX_SPAWN_START_SUSPENDED 0x0080
#endif
int csops(pid_t pid, unsigned int ops, void *useraddr, size_t usersize);
typedef const void *CFAllocatorRef;
typedef const void *CFDictionaryRef;
typedef void *CFMutableDictionaryRef;
typedef long CFIndex;
typedef int32_t CFNumberType;
typedef uint32_t CFStringEncoding;
typedef void *CFRunLoopRef;
typedef double CFTimeInterval;
typedef const void *CFNumberRef;
typedef const void *CFSetRef;
typedef const void *CFStringRef;
typedef const void *CFTypeRef;
typedef uint32_t IOHIDReportType;
typedef const void *IOHIDDeviceRef;
typedef const void *IOHIDManagerRef;
typedef uint32_t IOOptionBits;
typedef int32_t IOReturn;
typedef int32_t CFRunLoopRunResult;
typedef void (*IOHIDReportCallback)(
    void *context,
    IOReturn result,
    void *sender,
    IOHIDReportType type,
    uint32_t reportID,
    uint8_t *report,
    CFIndex reportLength
);
extern CFMutableDictionaryRef CFDictionaryCreateMutable(
    CFAllocatorRef allocator,
    CFIndex capacity,
    const void *keyCallBacks,
    const void *valueCallBacks
) __attribute__((weak_import));
extern void CFDictionarySetValue(
    CFMutableDictionaryRef theDict,
    const void *key,
    const void *value
) __attribute__((weak_import));
extern CFNumberRef CFNumberCreate(
    CFAllocatorRef allocator,
    CFNumberType theType,
    const void *valuePtr
) __attribute__((weak_import));
extern CFStringRef CFStringCreateWithCString(
    CFAllocatorRef alloc,
    const char *cStr,
    CFStringEncoding encoding
) __attribute__((weak_import));
extern CFTypeRef CFRetain(CFTypeRef cf) __attribute__((weak_import));
extern void CFRelease(CFTypeRef cf) __attribute__((weak_import));
extern CFRunLoopRef CFRunLoopGetCurrent(void) __attribute__((weak_import));
extern CFRunLoopRunResult CFRunLoopRunInMode(
    CFStringRef mode,
    CFTimeInterval seconds,
    int returnAfterSourceHandled
) __attribute__((weak_import));
extern CFIndex CFSetGetCount(CFSetRef theSet) __attribute__((weak_import));
extern void CFSetGetValues(CFSetRef theSet, const void **values) __attribute__((weak_import));
extern IOHIDManagerRef IOHIDManagerCreate(
    CFAllocatorRef allocator,
    IOOptionBits options
) __attribute__((weak_import));
extern void IOHIDManagerSetDeviceMatching(
    IOHIDManagerRef manager,
    CFDictionaryRef matching
) __attribute__((weak_import));
extern IOReturn IOHIDManagerOpen(
    IOHIDManagerRef manager,
    IOOptionBits options
) __attribute__((weak_import));
extern CFSetRef IOHIDManagerCopyDevices(IOHIDManagerRef manager)
    __attribute__((weak_import));
extern IOReturn IOHIDDeviceOpen(
    IOHIDDeviceRef device,
    IOOptionBits options
) __attribute__((weak_import));
extern void IOHIDDeviceClose(
    IOHIDDeviceRef device,
    IOOptionBits options
) __attribute__((weak_import));
extern IOReturn IOHIDDeviceSetReport(
    IOHIDDeviceRef device,
    IOHIDReportType reportType,
    CFIndex reportID,
    const uint8_t *report,
    CFIndex reportLength
) __attribute__((weak_import));
extern void IOHIDDeviceRegisterInputReportCallback(
    IOHIDDeviceRef device,
    uint8_t *report,
    CFIndex reportLength,
    IOHIDReportCallback callback,
    void *context
) __attribute__((weak_import));
extern void IOHIDDeviceScheduleWithRunLoop(
    IOHIDDeviceRef device,
    CFRunLoopRef runLoop,
    CFStringRef runLoopMode
) __attribute__((weak_import));
extern void IOHIDDeviceUnscheduleFromRunLoop(
    IOHIDDeviceRef device,
    CFRunLoopRef runLoop,
    CFStringRef runLoopMode
) __attribute__((weak_import));
#endif

#ifndef O_CLOEXEC
#define O_CLOEXEC 0
#endif

#ifndef O_NOFOLLOW
#define O_NOFOLLOW 0
#endif

#if !defined(TUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO) || \
    TUNTUN_NATIVE_BOOTSTRAP_CLOSED_STATIC_CRYPTO != 1
#error "Tuntun native bootstrap must be built with closed static crypto linkage"
#endif

#ifdef TUNTUN_NATIVE_BOOTSTRAP_TEST_ALLOW_UNPRIVILEGED_MATERIALIZATION
#define TUNTUN_TEST_ALLOW_UNPRIVILEGED_MATERIALIZATION 1
#else
#define TUNTUN_TEST_ALLOW_UNPRIVILEGED_MATERIALIZATION 0
#endif

#define TUNTUN_MAX_BOOTSTRAP_FILE_BYTES 65536
#define TUNTUN_MAX_RUNTIME_EXECUTABLE_BYTES 268435456
#define TUNTUN_MAX_RUNTIME_MANIFEST_BYTES 524288
#define TUNTUN_MAX_SOURCE_POLICY_BYTES 262144
#define TUNTUN_MAX_RUNTIME_TAR_BYTES 536870912
#define TUNTUN_CTAP2_HID_PACKET_BYTES 64
#define TUNTUN_CTAP2_HID_INIT_FRAME_PAYLOAD_BYTES 57
#define TUNTUN_CTAP2_HID_CONTINUATION_PAYLOAD_BYTES 59
#define TUNTUN_CTAP2_HID_MAX_PAYLOAD_BYTES 7609
#define TUNTUN_CTAP2_HID_COMMAND_KEEPALIVE 0xBB
#define TUNTUN_FIDO_USAGE_PAGE 0xF1D0
#define TUNTUN_FIDO_USAGE 0x01
#define TUNTUN_RUNTIME_PYTHON_PATH "preflight-runtime/bin/python3.12"
#define TUNTUN_OWNER_CREDENTIAL_RELATIVE_PATH ".tuntun/bootstrap-owner-credential-v1.json"
#define TUNTUN_SOURCE_POLICY_PATH "security/phase1-preflight-source-policy-v1.json"
#define TUNTUN_RUNTIME_MANIFEST_PATH "preflight-runtime-manifest.json"
#define TUNTUN_RUNTIME_TAR_PATH "preflight-runtime.tar"
#define TUNTUN_RUNTIME_PYTHON_MANIFEST_PATH "bin/python3.12"
#define TUNTUN_MAX_RUNTIME_ID_BYTES 96
#define TUNTUN_MAX_RUNTIME_PATH_BYTES 512
#define TUNTUN_MAX_RUNTIME_FILE_OBJECT_BYTES 2048
#define TUNTUN_MAX_RUNTIME_MANIFEST_ENTRIES 50000
#define TUNTUN_TAR_BLOCK_BYTES 512
#define TUNTUN_EVP_PKEY_ED25519 1087
#define TUNTUN_MAX_TARGET_PUBLIC_KEY_DER_BYTES 2048
#define TUNTUN_MAX_TARGET_PUBLIC_KEY_DER_B64_BYTES 2732
#define TUNTUN_MAX_P256_SIGNATURE_BYTES 256
#define TUNTUN_MAX_P256_SIGNATURE_B64_BYTES 344
#define TUNTUN_MAX_OWNER_CREDENTIAL_ID_BYTES 96
#define TUNTUN_MAX_TARGET_ID_BYTES 96
#define TUNTUN_MAX_TIMESTAMP_BYTES 40
#define TUNTUN_BOOTSTRAP_AUTHORIZATION_DOMAIN "tuntun:bootstrap-authorization:v1"
#define TUNTUN_BOOTSTRAP_TARGET_DOMAIN "tuntun:bootstrap-target-key:v1"
#define TUNTUN_BOOTSTRAP_OWNER_PRESENCE_DOMAIN "tuntun:bootstrap-owner-presence:v1"
#define TUNTUN_RELEASE_MANIFEST_SIGNATURE_DOMAIN "tuntun:release-candidate-manifest:v1"
#define TUNTUN_RELEASE_MANIFEST_SIGNER_KEY_ID "tuntun.release-manifest.signer.v1"
#ifndef TUNTUN_RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256
#define TUNTUN_RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256 \
    "9f4a83255b76dc5a2b0f4e6f3d6bd7c27f841934b8ff2615e8d149bdc5a6f193"
#endif

#if defined(__APPLE__)
#ifndef CS_CDHASH_LEN
#define CS_CDHASH_LEN 20
#endif
#ifndef CS_OPS_CDHASH
#define CS_OPS_CDHASH 5
#endif
#endif

typedef struct evp_pkey_st TUNTUN_EVP_PKEY;
typedef struct evp_md_ctx_st TUNTUN_EVP_MD_CTX;
typedef struct evp_pkey_ctx_st TUNTUN_EVP_PKEY_CTX;
extern TUNTUN_EVP_PKEY *EVP_PKEY_new_raw_public_key(
    int type,
    void *engine,
    const unsigned char *key,
    size_t keylen
);
extern void EVP_PKEY_free(TUNTUN_EVP_PKEY *pkey);
extern TUNTUN_EVP_MD_CTX *EVP_MD_CTX_new(void);
extern void EVP_MD_CTX_free(TUNTUN_EVP_MD_CTX *ctx);
extern int EVP_DigestVerifyInit(
    TUNTUN_EVP_MD_CTX *ctx,
    TUNTUN_EVP_PKEY_CTX **pctx,
    const void *type,
    void *engine,
    TUNTUN_EVP_PKEY *pkey
);
extern const void *EVP_sha256(void);
extern int EVP_DigestVerify(
    TUNTUN_EVP_MD_CTX *ctx,
    const unsigned char *sigret,
    size_t siglen,
    const unsigned char *tbs,
    size_t tbslen
);
extern TUNTUN_EVP_PKEY *d2i_PUBKEY(
    TUNTUN_EVP_PKEY **a,
    const unsigned char **pp,
    long length
);

typedef TUNTUN_EVP_PKEY *(*tuntun_EVP_PKEY_new_raw_public_key_fn)(
    int type,
    void *engine,
    const unsigned char *key,
    size_t keylen
);
typedef void (*tuntun_EVP_PKEY_free_fn)(TUNTUN_EVP_PKEY *pkey);
typedef TUNTUN_EVP_MD_CTX *(*tuntun_EVP_MD_CTX_new_fn)(void);
typedef void (*tuntun_EVP_MD_CTX_free_fn)(TUNTUN_EVP_MD_CTX *ctx);
typedef int (*tuntun_EVP_DigestVerifyInit_fn)(
    TUNTUN_EVP_MD_CTX *ctx,
    TUNTUN_EVP_PKEY_CTX **pctx,
    const void *type,
    void *engine,
    TUNTUN_EVP_PKEY *pkey
);
typedef const void *(*tuntun_EVP_sha256_fn)(void);
typedef int (*tuntun_EVP_DigestVerify_fn)(
    TUNTUN_EVP_MD_CTX *ctx,
    const unsigned char *sigret,
    size_t siglen,
    const unsigned char *tbs,
    size_t tbslen
);
typedef TUNTUN_EVP_PKEY *(*tuntun_d2i_PUBKEY_fn)(
    TUNTUN_EVP_PKEY **a,
    const unsigned char **pp,
    long length
);

typedef struct {
    tuntun_EVP_PKEY_new_raw_public_key_fn EVP_PKEY_new_raw_public_key;
    tuntun_EVP_PKEY_free_fn EVP_PKEY_free;
    tuntun_EVP_MD_CTX_new_fn EVP_MD_CTX_new;
    tuntun_EVP_MD_CTX_free_fn EVP_MD_CTX_free;
    tuntun_EVP_DigestVerifyInit_fn EVP_DigestVerifyInit;
    tuntun_EVP_sha256_fn EVP_sha256;
    tuntun_EVP_DigestVerify_fn EVP_DigestVerify;
    tuntun_d2i_PUBKEY_fn d2i_PUBKEY;
} tuntun_crypto_api;

typedef struct {
    char path[TUNTUN_MAX_RUNTIME_PATH_BYTES + 1];
    char sha256[65];
    char darwin_cdhash[41];
    uint64_t size;
    mode_t mode;
    int kind_directory;
    int seen;
} tuntun_runtime_manifest_entry;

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

static void tuntun_sha256_bytes_hex(const uint8_t *data, size_t data_length, char digest_hex[65]) {
    tuntun_sha256_ctx ctx;
    uint8_t hash[32];
    tuntun_sha256_init(&ctx);
    tuntun_sha256_update(&ctx, data, data_length);
    tuntun_sha256_final(&ctx, hash);
    for (size_t index = 0; index < sizeof(hash); index++) {
        static const char hex[] = "0123456789abcdef";
        digest_hex[index * 2] = hex[hash[index] >> 4];
        digest_hex[index * 2 + 1] = hex[hash[index] & 0x0f];
    }
    digest_hex[64] = '\0';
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

static int tuntun_is_hex_cdhash(const char *value) {
    for (size_t index = 0; index < 40; index++) {
        char character = value[index];
        if (!((character >= '0' && character <= '9') || (character >= 'a' && character <= 'f'))) {
            return 0;
        }
    }
    return value[40] == '\0';
}

static int tuntun_hex_value(char character) {
    if (character >= '0' && character <= '9') {
        return character - '0';
    }
    if (character >= 'a' && character <= 'f') {
        return character - 'a' + 10;
    }
    return -1;
}

#if defined(__APPLE__)
static int tuntun_hex_cdhash_to_bytes(const char *hex, uint8_t out[CS_CDHASH_LEN]) {
    if (hex == NULL || out == NULL || !tuntun_is_hex_cdhash(hex)) {
        return 0;
    }
    for (size_t index = 0; index < CS_CDHASH_LEN; index++) {
        int high = tuntun_hex_value(hex[index * 2]);
        int low = tuntun_hex_value(hex[index * 2 + 1]);
        if (high < 0 || low < 0) {
            return 0;
        }
        out[index] = (uint8_t)((high << 4) | low);
    }
    return 1;
}
#endif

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

static int tuntun_extract_json_string(
    const char *json,
    const char *field,
    char *value,
    size_t value_length
) {
    char pattern[96];
    const char *start;
    size_t length = 0;
    int written = snprintf(pattern, sizeof(pattern), "\"%s\":\"", field);
    if (written <= 0 || (size_t)written >= sizeof(pattern) || value_length == 0) {
        return 0;
    }
    start = strstr(json, pattern);
    if (start == NULL) {
        return 0;
    }
    start += written;
    while (start[length] != '\0' && start[length] != '"') {
        if (start[length] == '\\' || length + 1 >= value_length) {
            return 0;
        }
        length++;
    }
    if (start[length] != '"') {
        return 0;
    }
    memcpy(value, start, length);
    value[length] = '\0';
    return 1;
}

static int tuntun_extract_optional_json_cdhash(
    const char *json,
    const char *field,
    char value[41]
) {
    char pattern[96];
    const char *start;
    int written = snprintf(pattern, sizeof(pattern), "\"%s\":", field);
    if (written <= 0 || (size_t)written >= sizeof(pattern) || value == NULL) {
        return 0;
    }
    value[0] = '\0';
    start = strstr(json, pattern);
    if (start == NULL) {
        return 1;
    }
    start += written;
    if (memcmp(start, "null", 4) == 0) {
        return 1;
    }
    if (*start != '"') {
        return 0;
    }
    start++;
    memcpy(value, start, 40);
    value[40] = '\0';
    return start[40] == '"' && tuntun_is_hex_cdhash(value);
}

static int tuntun_extract_json_object(
    const char *json,
    const char *field,
    const char **object_start,
    size_t *object_length
) {
    char pattern[96];
    const char *start;
    size_t index = 0;
    int depth = 0;
    int in_string = 0;
    int escaped = 0;
    int written = snprintf(pattern, sizeof(pattern), "\"%s\":", field);
    if (written <= 0 || (size_t)written >= sizeof(pattern)) {
        return 0;
    }
    start = strstr(json, pattern);
    if (start == NULL) {
        return 0;
    }
    start += written;
    if (*start != '{') {
        return 0;
    }
    while (start[index] != '\0') {
        char character = start[index];
        if (in_string) {
            if (escaped) {
                escaped = 0;
            } else if (character == '\\') {
                escaped = 1;
            } else if (character == '"') {
                in_string = 0;
            }
        } else if (character == '"') {
            in_string = 1;
        } else if (character == '{') {
            depth++;
        } else if (character == '}') {
            depth--;
            if (depth == 0) {
                *object_start = start;
                *object_length = index + 1;
                return 1;
            }
            if (depth < 0) {
                return 0;
            }
        }
        index++;
    }
    return 0;
}

static int tuntun_extract_json_array(
    const char *json,
    const char *field,
    const char **array_start,
    size_t *array_length
) {
    char pattern[96];
    const char *start;
    size_t index = 0;
    int depth = 0;
    int in_string = 0;
    int escaped = 0;
    int written = snprintf(pattern, sizeof(pattern), "\"%s\":", field);
    if (written <= 0 || (size_t)written >= sizeof(pattern)) {
        return 0;
    }
    start = strstr(json, pattern);
    if (start == NULL) {
        return 0;
    }
    start += written;
    if (*start != '[') {
        return 0;
    }
    while (start[index] != '\0') {
        char character = start[index];
        if (in_string) {
            if (escaped) {
                escaped = 0;
            } else if (character == '\\') {
                escaped = 1;
            } else if (character == '"') {
                in_string = 0;
            }
        } else if (character == '"') {
            in_string = 1;
        } else if (character == '[') {
            depth++;
        } else if (character == ']') {
            depth--;
            if (depth == 0) {
                *array_start = start;
                *array_length = index + 1;
                return 1;
            }
            if (depth < 0) {
                return 0;
            }
        }
        index++;
    }
    return 0;
}

static int tuntun_measure_json_object_at(const char *start, size_t *object_length) {
    size_t index = 0;
    int depth = 0;
    int in_string = 0;
    int escaped = 0;
    if (start == NULL || *start != '{') {
        return 0;
    }
    while (start[index] != '\0') {
        char character = start[index];
        if (in_string) {
            if (escaped) {
                escaped = 0;
            } else if (character == '\\') {
                escaped = 1;
            } else if (character == '"') {
                in_string = 0;
            }
        } else if (character == '"') {
            in_string = 1;
        } else if (character == '{') {
            depth++;
        } else if (character == '}') {
            depth--;
            if (depth == 0) {
                *object_length = index + 1;
                return 1;
            }
            if (depth < 0) {
                return 0;
            }
        }
        index++;
    }
    return 0;
}

static int tuntun_extract_json_uint64(const char *json, const char *field, uint64_t *value) {
    char pattern[96];
    const char *start;
    uint64_t parsed = 0;
    size_t index = 0;
    int written = snprintf(pattern, sizeof(pattern), "\"%s\":", field);
    if (written <= 0 || (size_t)written >= sizeof(pattern)) {
        return 0;
    }
    start = strstr(json, pattern);
    if (start == NULL || start[written] < '0' || start[written] > '9') {
        return 0;
    }
    start += written;
    while (start[index] >= '0' && start[index] <= '9') {
        uint64_t digit = (uint64_t)(start[index] - '0');
        if (parsed > (UINT64_MAX - digit) / 10) {
            return 0;
        }
        parsed = parsed * 10 + digit;
        index++;
    }
    if (index == 0) {
        return 0;
    }
    *value = parsed;
    return 1;
}

static int tuntun_runtime_path_valid(const char *path) {
    size_t length;
    size_t segment_start = 0;
    if (path == NULL || path[0] == '\0' || path[0] == '/') {
        return 0;
    }
    length = strlen(path);
    if (length > TUNTUN_MAX_RUNTIME_PATH_BYTES) {
        return 0;
    }
    for (size_t index = 0; index <= length; index++) {
        char character = path[index];
        if (character == '\\' || (character != '\0' && (unsigned char)character < 32)) {
            return 0;
        }
        if (character == '/' || character == '\0') {
            size_t segment_length = index - segment_start;
            if (segment_length == 0 ||
                (segment_length == 1 && path[segment_start] == '.') ||
                (segment_length == 2 && path[segment_start] == '.' && path[segment_start + 1] == '.')) {
                return 0;
            }
            segment_start = index + 1;
        }
    }
    return 1;
}

static char tuntun_ascii_lower(char character) {
    if (character >= 'A' && character <= 'Z') {
        return (char)(character - 'A' + 'a');
    }
    return character;
}

static int tuntun_ascii_casefold_equal(const char *left, const char *right) {
    size_t index = 0;
    while (left[index] != '\0' && right[index] != '\0') {
        if (tuntun_ascii_lower(left[index]) != tuntun_ascii_lower(right[index])) {
            return 0;
        }
        index++;
    }
    return left[index] == '\0' && right[index] == '\0';
}

static int tuntun_parse_runtime_file_entry(
    const char *entry_json,
    tuntun_runtime_manifest_entry *entry
) {
    char kind[16];
    uint64_t mode;
    if (
        !tuntun_extract_json_string(entry_json, "kind", kind, sizeof(kind)) ||
        !tuntun_extract_json_string(entry_json, "path", entry->path, sizeof(entry->path)) ||
        !tuntun_extract_json_string(entry_json, "sha256", entry->sha256, sizeof(entry->sha256)) ||
        !tuntun_extract_optional_json_cdhash(entry_json, "darwin_cdhash", entry->darwin_cdhash) ||
        !tuntun_extract_json_uint64(entry_json, "mode", &mode) ||
        !tuntun_extract_json_uint64(entry_json, "size", &entry->size) ||
        !tuntun_runtime_path_valid(entry->path) ||
        !tuntun_is_hex_digest(entry->sha256) ||
        !(mode == 0444 || mode == 0555)
    ) {
        return 0;
    }
    entry->mode = (mode_t)mode;
    if (strcmp(kind, "directory") == 0) {
        entry->kind_directory = 1;
        if (entry->mode != 0555 || entry->size != 0 ||
            memcmp(entry->sha256, "0000000000000000000000000000000000000000000000000000000000000000", 65) != 0) {
            return 0;
        }
    } else if (strcmp(kind, "regular") == 0) {
        entry->kind_directory = 0;
        if (entry->size > TUNTUN_MAX_RUNTIME_EXECUTABLE_BYTES) {
            return 0;
        }
    } else {
        return 0;
    }
    entry->seen = 0;
    return 1;
}

static int tuntun_parse_runtime_manifest_inventory(
    const char *runtime_manifest_json,
    tuntun_runtime_manifest_entry **entries_out,
    size_t *entry_count_out
) {
    const char *files_start = NULL;
    size_t files_length = 0;
    size_t cursor = 1;
    size_t count = 0;
    tuntun_runtime_manifest_entry *entries = NULL;
    if (!tuntun_extract_json_array(runtime_manifest_json, "files", &files_start, &files_length)) {
        return 0;
    }
    while (cursor + 1 < files_length) {
        size_t object_length;
        char entry_json[TUNTUN_MAX_RUNTIME_FILE_OBJECT_BYTES + 1];
        if (files_start[cursor] == ',') {
            cursor++;
        }
        if (files_start[cursor] != '{') {
            free(entries);
            return 0;
        }
        if (!tuntun_measure_json_object_at(files_start + cursor, &object_length) ||
            object_length > TUNTUN_MAX_RUNTIME_FILE_OBJECT_BYTES ||
            count >= TUNTUN_MAX_RUNTIME_MANIFEST_ENTRIES) {
            free(entries);
            return 0;
        }
        if (entries == NULL) {
            entries = calloc(TUNTUN_MAX_RUNTIME_MANIFEST_ENTRIES, sizeof(*entries));
            if (entries == NULL) {
                return 0;
            }
        }
        memcpy(entry_json, files_start + cursor, object_length);
        entry_json[object_length] = '\0';
        if (!tuntun_parse_runtime_file_entry(entry_json, &entries[count])) {
            free(entries);
            return 0;
        }
        if (count > 0 && (
            strcmp(entries[count - 1].path, entries[count].path) >= 0 ||
            tuntun_ascii_casefold_equal(entries[count - 1].path, entries[count].path)
        )) {
            free(entries);
            return 0;
        }
        count++;
        cursor += object_length;
        if (cursor >= files_length) {
            free(entries);
            return 0;
        }
        if (files_start[cursor] == ']') {
            break;
        }
        if (files_start[cursor] != ',') {
            free(entries);
            return 0;
        }
    }
    if (count == 0 || files_start[cursor] != ']') {
        free(entries);
        return 0;
    }
    *entries_out = entries;
    *entry_count_out = count;
    return 1;
}

static int tuntun_base64_value(char character) {
    if (character >= 'A' && character <= 'Z') {
        return character - 'A';
    }
    if (character >= 'a' && character <= 'z') {
        return character - 'a' + 26;
    }
    if (character >= '0' && character <= '9') {
        return character - '0' + 52;
    }
    if (character == '+') {
        return 62;
    }
    if (character == '/') {
        return 63;
    }
    if (character == '=') {
        return -2;
    }
    return -1;
}

static int tuntun_base64_decode_exact(
    const char *encoded,
    size_t encoded_length,
    uint8_t *decoded,
    size_t decoded_length
) {
    size_t output_index = 0;
    if (encoded_length == 0 || encoded_length % 4 != 0) {
        return 0;
    }
    for (size_t index = 0; index < encoded_length; index += 4) {
        int v0 = tuntun_base64_value(encoded[index]);
        int v1 = tuntun_base64_value(encoded[index + 1]);
        int v2 = tuntun_base64_value(encoded[index + 2]);
        int v3 = tuntun_base64_value(encoded[index + 3]);
        int final_group = index + 4 == encoded_length;
        if (v0 < 0 || v1 < 0 || v2 == -1 || v3 == -1) {
            return 0;
        }
        if (!final_group && (v2 < 0 || v3 < 0)) {
            return 0;
        }
        if (v2 == -2 && v3 != -2) {
            return 0;
        }
        if (v2 == -2 || v3 == -2) {
            if (!final_group) {
                return 0;
            }
        }
        if (output_index >= decoded_length) {
            return 0;
        }
        decoded[output_index++] = (uint8_t)((v0 << 2) | (v1 >> 4));
        if (v2 != -2) {
            if (output_index >= decoded_length) {
                return 0;
            }
            decoded[output_index++] = (uint8_t)(((v1 & 0x0f) << 4) | (v2 >> 2));
        }
        if (v3 != -2) {
            if (output_index >= decoded_length) {
                return 0;
            }
            decoded[output_index++] = (uint8_t)(((v2 & 0x03) << 6) | v3);
        }
    }
    return output_index == decoded_length;
}

static int tuntun_base64_decode_bounded(
    const char *encoded,
    size_t encoded_length,
    uint8_t *decoded,
    size_t decoded_capacity,
    size_t *decoded_length
) {
    size_t output_index = 0;
    if (
        encoded_length == 0 ||
        encoded_length % 4 != 0 ||
        decoded == NULL ||
        decoded_length == NULL
    ) {
        return 0;
    }
    for (size_t index = 0; index < encoded_length; index += 4) {
        int v0 = tuntun_base64_value(encoded[index]);
        int v1 = tuntun_base64_value(encoded[index + 1]);
        int v2 = tuntun_base64_value(encoded[index + 2]);
        int v3 = tuntun_base64_value(encoded[index + 3]);
        int final_group = index + 4 == encoded_length;
        if (v0 < 0 || v1 < 0 || v2 == -1 || v3 == -1) {
            return 0;
        }
        if (!final_group && (v2 < 0 || v3 < 0)) {
            return 0;
        }
        if (v2 == -2 && v3 != -2) {
            return 0;
        }
        if (v2 == -2 || v3 == -2) {
            if (!final_group) {
                return 0;
            }
        }
        if (output_index >= decoded_capacity) {
            return 0;
        }
        decoded[output_index++] = (uint8_t)((v0 << 2) | (v1 >> 4));
        if (v2 != -2) {
            if (output_index >= decoded_capacity) {
                return 0;
            }
            decoded[output_index++] = (uint8_t)(((v1 & 0x0f) << 4) | (v2 >> 2));
        }
        if (v3 != -2) {
            if (output_index >= decoded_capacity) {
                return 0;
            }
            decoded[output_index++] = (uint8_t)(((v2 & 0x03) << 6) | v3);
        }
    }
    *decoded_length = output_index;
    return 1;
}

static int tuntun_load_crypto_api(tuntun_crypto_api *api) {
    memset(api, 0, sizeof(*api));
    api->EVP_PKEY_new_raw_public_key = EVP_PKEY_new_raw_public_key;
    api->EVP_PKEY_free = EVP_PKEY_free;
    api->EVP_MD_CTX_new = EVP_MD_CTX_new;
    api->EVP_MD_CTX_free = EVP_MD_CTX_free;
    api->EVP_DigestVerifyInit = EVP_DigestVerifyInit;
    api->EVP_sha256 = EVP_sha256;
    api->EVP_DigestVerify = EVP_DigestVerify;
    api->d2i_PUBKEY = d2i_PUBKEY;
    return api->EVP_PKEY_new_raw_public_key != NULL &&
           api->EVP_PKEY_free != NULL &&
           api->EVP_MD_CTX_new != NULL &&
           api->EVP_MD_CTX_free != NULL &&
           api->EVP_DigestVerifyInit != NULL &&
           api->EVP_sha256 != NULL &&
           api->EVP_DigestVerify != NULL &&
           api->d2i_PUBKEY != NULL;
}

static int tuntun_verify_ed25519_signature(
    const uint8_t public_key[32],
    const uint8_t signature[64],
    const uint8_t *message,
    size_t message_length
) {
    tuntun_crypto_api api;
    TUNTUN_EVP_PKEY *pkey = NULL;
    TUNTUN_EVP_MD_CTX *ctx = NULL;
    int ok = 0;
    if (!tuntun_load_crypto_api(&api)) {
        return 0;
    }
    pkey = api.EVP_PKEY_new_raw_public_key(
        TUNTUN_EVP_PKEY_ED25519,
        NULL,
        public_key,
        32
    );
    ctx = api.EVP_MD_CTX_new();
    if (pkey != NULL && ctx != NULL &&
        api.EVP_DigestVerifyInit(ctx, NULL, NULL, NULL, pkey) == 1 &&
        api.EVP_DigestVerify(ctx, signature, 64, message, message_length) == 1) {
        ok = 1;
    }
    if (ctx != NULL) {
        api.EVP_MD_CTX_free(ctx);
    }
    if (pkey != NULL) {
        api.EVP_PKEY_free(pkey);
    }
    return ok;
}

static int tuntun_release_manifest_signature_verified(
    const char *manifest_json,
    char payload_json[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + 1]
) {
    const char *payload_start = NULL;
    size_t payload_length = 0;
    char release_key_id[96];
    char release_public_key_b64[45];
    char signature_b64[89];
    char public_key_digest[65];
    char canonical[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + 256];
    static const uint8_t signature_domain[] = TUNTUN_RELEASE_MANIFEST_SIGNATURE_DOMAIN;
    uint8_t release_public_key[32];
    uint8_t signature[64];
    uint8_t signed_message[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + sizeof(signature_domain)];
    size_t signed_message_length;
    int written;
    if (
        manifest_json == NULL ||
        payload_json == NULL ||
        !tuntun_extract_json_object(manifest_json, "payload", &payload_start, &payload_length) ||
        payload_length > TUNTUN_MAX_BOOTSTRAP_FILE_BYTES ||
        !tuntun_extract_json_string(
            manifest_json,
            "release_key_id",
            release_key_id,
            sizeof(release_key_id)
        ) ||
        strcmp(release_key_id, TUNTUN_RELEASE_MANIFEST_SIGNER_KEY_ID) != 0 ||
        !tuntun_extract_json_string(
            manifest_json,
            "release_public_key_b64",
            release_public_key_b64,
            sizeof(release_public_key_b64)
        ) ||
        !tuntun_extract_json_string(
            manifest_json,
            "signature_b64",
            signature_b64,
            sizeof(signature_b64)
        ) ||
        !tuntun_base64_decode_exact(
            release_public_key_b64,
            44,
            release_public_key,
            sizeof(release_public_key)
        ) ||
        !tuntun_base64_decode_exact(signature_b64, 88, signature, sizeof(signature))
    ) {
        return 0;
    }
    written = snprintf(
        canonical,
        sizeof(canonical),
        "{\"payload\":%.*s,\"release_key_id\":\"%s\","
        "\"release_public_key_b64\":\"%s\",\"signature_b64\":\"%s\"}",
        (int)payload_length,
        payload_start,
        release_key_id,
        release_public_key_b64,
        signature_b64
    );
    if (written <= 0 || (size_t)written >= sizeof(canonical)) {
        return 0;
    }
    if (strcmp(manifest_json, canonical) != 0) {
        return 0;
    }
    tuntun_sha256_bytes_hex(release_public_key, sizeof(release_public_key), public_key_digest);
    if (strcmp(public_key_digest, TUNTUN_RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256) != 0) {
        return 0;
    }
    signed_message_length = sizeof(signature_domain) + payload_length;
    if (signed_message_length > sizeof(signed_message)) {
        return 0;
    }
    memcpy(signed_message, signature_domain, sizeof(signature_domain));
    memcpy(signed_message + sizeof(signature_domain), payload_start, payload_length);
    if (
        !tuntun_verify_ed25519_signature(
            release_public_key,
            signature,
            signed_message,
            signed_message_length
        )
    ) {
        return 0;
    }
    memcpy(payload_json, payload_start, payload_length);
    payload_json[payload_length] = '\0';
    return 1;
}

static int tuntun_der_contains_p256_spki_oid(const uint8_t *der, size_t der_length) {
    static const uint8_t ec_public_key_oid[] = {
        0x06, 0x07, 0x2a, 0x86, 0x48, 0xce, 0x3d, 0x02, 0x01
    };
    static const uint8_t prime256v1_oid[] = {
        0x06, 0x08, 0x2a, 0x86, 0x48, 0xce, 0x3d, 0x03, 0x01, 0x07
    };
    int saw_ec_public_key = 0;
    int saw_prime256v1 = 0;
    if (der == NULL || der_length < sizeof(ec_public_key_oid) + sizeof(prime256v1_oid)) {
        return 0;
    }
    for (size_t index = 0; index + sizeof(ec_public_key_oid) <= der_length; index++) {
        if (memcmp(der + index, ec_public_key_oid, sizeof(ec_public_key_oid)) == 0) {
            saw_ec_public_key = 1;
            break;
        }
    }
    for (size_t index = 0; index + sizeof(prime256v1_oid) <= der_length; index++) {
        if (memcmp(der + index, prime256v1_oid, sizeof(prime256v1_oid)) == 0) {
            saw_prime256v1 = 1;
            break;
        }
    }
    return saw_ec_public_key && saw_prime256v1;
}

static int tuntun_verify_p256_der_signature(
    const uint8_t *public_key_der,
    size_t public_key_der_length,
    const uint8_t *signature,
    size_t signature_length,
    const uint8_t *message,
    size_t message_length
) {
    tuntun_crypto_api api;
    TUNTUN_EVP_PKEY *pkey = NULL;
    TUNTUN_EVP_MD_CTX *ctx = NULL;
    const unsigned char *cursor = public_key_der;
    int ok = 0;
    if (
        public_key_der == NULL ||
        public_key_der_length < 16 ||
        public_key_der_length > TUNTUN_MAX_TARGET_PUBLIC_KEY_DER_BYTES ||
        signature == NULL ||
        signature_length < 64 ||
        signature_length > TUNTUN_MAX_P256_SIGNATURE_BYTES ||
        message == NULL ||
        message_length == 0 ||
        !tuntun_der_contains_p256_spki_oid(public_key_der, public_key_der_length) ||
        !tuntun_load_crypto_api(&api)
    ) {
        return 0;
    }
    pkey = api.d2i_PUBKEY(NULL, &cursor, (long)public_key_der_length);
    ctx = api.EVP_MD_CTX_new();
    if (
        pkey != NULL &&
        cursor == public_key_der + public_key_der_length &&
        ctx != NULL &&
        api.EVP_DigestVerifyInit(ctx, NULL, api.EVP_sha256(), NULL, pkey) == 1 &&
        api.EVP_DigestVerify(ctx, signature, signature_length, message, message_length) == 1
    ) {
        ok = 1;
    }
    if (ctx != NULL) {
        api.EVP_MD_CTX_free(ctx);
    }
    if (pkey != NULL) {
        api.EVP_PKEY_free(pkey);
    }
    return ok;
}

static int tuntun_parse_decimal_slice(const char *value, size_t start, size_t length, int *out) {
    int parsed = 0;
    if (value == NULL || out == NULL || length == 0) {
        return 0;
    }
    for (size_t index = 0; index < length; index++) {
        char character = value[start + index];
        if (character < '0' || character > '9') {
            return 0;
        }
        parsed = parsed * 10 + (character - '0');
    }
    *out = parsed;
    return 1;
}

static int64_t tuntun_days_from_civil(int year, unsigned month, unsigned day) {
    int adjusted_year = year - (month <= 2);
    int era = (adjusted_year >= 0 ? adjusted_year : adjusted_year - 399) / 400;
    unsigned year_of_era = (unsigned)(adjusted_year - era * 400);
    unsigned shifted_month = (unsigned)((int)month + (month > 2 ? -3 : 9));
    unsigned day_of_year = (153 * shifted_month + 2) / 5 + day - 1;
    unsigned day_of_era =
        year_of_era * 365 + year_of_era / 4 - year_of_era / 100 + day_of_year;
    return (int64_t)era * 146097 + (int64_t)day_of_era - 719468;
}

static int tuntun_is_leap_year(int year) {
    return (year % 4 == 0 && year % 100 != 0) || year % 400 == 0;
}

static int tuntun_days_in_month(int year, int month) {
    switch (month) {
        case 1:
        case 3:
        case 5:
        case 7:
        case 8:
        case 10:
        case 12:
            return 31;
        case 4:
        case 6:
        case 9:
        case 11:
            return 30;
        case 2:
            return tuntun_is_leap_year(year) ? 29 : 28;
        default:
            return 0;
    }
}

static int tuntun_parse_utc_microsecond_timestamp(
    const char *value,
    int *year,
    int *month,
    int *day,
    int *hour,
    int *minute,
    int *second
) {
    int parsed_year;
    int parsed_month;
    int parsed_day;
    int parsed_hour;
    int parsed_minute;
    int parsed_second;
    int fraction;
    size_t length;
    if (
        value == NULL ||
        year == NULL ||
        month == NULL ||
        day == NULL ||
        hour == NULL ||
        minute == NULL ||
        second == NULL
    ) {
        return 0;
    }
    length = strlen(value);
    if (length != 27) {
        return 0;
    }
    if (
        value[4] != '-' ||
        value[7] != '-' ||
        value[10] != 'T' ||
        value[13] != ':' ||
        value[16] != ':' ||
        value[19] != '.' ||
        value[26] != 'Z' ||
        !tuntun_parse_decimal_slice(value, 0, 4, &parsed_year) ||
        !tuntun_parse_decimal_slice(value, 5, 2, &parsed_month) ||
        !tuntun_parse_decimal_slice(value, 8, 2, &parsed_day) ||
        !tuntun_parse_decimal_slice(value, 11, 2, &parsed_hour) ||
        !tuntun_parse_decimal_slice(value, 14, 2, &parsed_minute) ||
        !tuntun_parse_decimal_slice(value, 17, 2, &parsed_second) ||
        !tuntun_parse_decimal_slice(value, 20, 6, &fraction) ||
        parsed_year < 2020 ||
        parsed_month < 1 ||
        parsed_month > 12 ||
        parsed_day < 1 ||
        parsed_day > tuntun_days_in_month(parsed_year, parsed_month) ||
        parsed_hour < 0 ||
        parsed_hour > 23 ||
        parsed_minute < 0 ||
        parsed_minute > 59 ||
        parsed_second < 0 ||
        parsed_second > 59
    ) {
        return 0;
    }
    (void)fraction;
    *year = parsed_year;
    *month = parsed_month;
    *day = parsed_day;
    *hour = parsed_hour;
    *minute = parsed_minute;
    *second = parsed_second;
    return 1;
}

static int tuntun_timestamp_is_fresh(const char *value) {
    int year;
    int month;
    int day;
    int hour;
    int minute;
    int second;
    int64_t epoch;
    time_t now;
    if (
        !tuntun_parse_utc_microsecond_timestamp(
            value,
            &year,
            &month,
            &day,
            &hour,
            &minute,
            &second
        )
    ) {
        return 0;
    }
    epoch = tuntun_days_from_civil(year, (unsigned)month, (unsigned)day) * 86400 +
            (int64_t)hour * 3600 + (int64_t)minute * 60 + second;
    now = time(NULL);
    if (now == (time_t)-1 || epoch < 0) {
        return 0;
    }
    return epoch <= (int64_t)now && (int64_t)now < epoch + 15 * 60;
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

static int tuntun_open_enrolled_owner_credential(void) {
    if (TUNTUN_TEST_ALLOW_UNPRIVILEGED_MATERIALIZATION) {
        int test_fd = open("/dev/null", O_RDONLY | O_CLOEXEC);
        if (test_fd >= 0 && tuntun_clear_cloexec(test_fd) == -1) {
            close(test_fd);
            return -1;
        }
        return test_fd;
    }
    char path[4096];
    char buffer[16384];
    struct passwd passwd_entry;
    struct passwd *result = NULL;
    int written;
    int status = getpwuid_r(geteuid(), &passwd_entry, buffer, sizeof(buffer), &result);
    if (status != 0 || result == NULL || passwd_entry.pw_dir == NULL) {
        return -1;
    }
    written = snprintf(
        path,
        sizeof(path),
        "%s/%s",
        passwd_entry.pw_dir,
        TUNTUN_OWNER_CREDENTIAL_RELATIVE_PATH
    );
    if (written <= 0 || written >= (int)sizeof(path)) {
        return -1;
    }
    return tuntun_open_owner_kit_file(path);
}

static int tuntun_read_exact(int fd, uint8_t *buffer, size_t length);
static int tuntun_write_exact(int fd, const uint8_t *buffer, size_t length);

static void tuntun_close_all_except(int keep_fd) {
    long max_fd = sysconf(_SC_OPEN_MAX);
    if (max_fd < 0 || max_fd > 65536) {
        max_fd = 65536;
    }
    for (int fd = 3; fd < max_fd; fd++) {
        if (fd != keep_fd) {
            close(fd);
        }
    }
}

static void tuntun_terminate_ctap2_proxy_bounded(pid_t pid) {
    struct timespec pause = {.tv_sec = 0, .tv_nsec = 20000000};
    int status = 0;
    if (pid <= 0 || pid == getpid() || pid == getppid()) {
        return;
    }
    if (kill(pid, SIGTERM) == -1 && errno == ESRCH) {
        return;
    }
    for (int attempt = 0; attempt < 50; attempt++) {
        pid_t waited = waitpid(pid, &status, WNOHANG);
        if (waited == pid) {
            return;
        }
        if (waited == -1 && errno != EINTR) {
            return;
        }
        (void)nanosleep(&pause, NULL);
    }
    if (kill(pid, SIGKILL) == -1 && errno == ESRCH) {
        return;
    }
    for (int attempt = 0; attempt < 50; attempt++) {
        pid_t waited = waitpid(pid, &status, WNOHANG);
        if (waited == pid || (waited == -1 && errno != EINTR)) {
            return;
        }
        (void)nanosleep(&pause, NULL);
    }
}

static void tuntun_close_external_credential_transport(int fd, pid_t proxy_pid) {
    if (fd >= 0) {
        close(fd);
    }
    tuntun_terminate_ctap2_proxy_bounded(proxy_pid);
}

static size_t tuntun_ctap2_hid_continuation_count(size_t payload_length) {
    if (payload_length <= TUNTUN_CTAP2_HID_INIT_FRAME_PAYLOAD_BYTES) {
        return 0;
    }
    return (
        payload_length -
        TUNTUN_CTAP2_HID_INIT_FRAME_PAYLOAD_BYTES +
        TUNTUN_CTAP2_HID_CONTINUATION_PAYLOAD_BYTES -
        1
    ) / TUNTUN_CTAP2_HID_CONTINUATION_PAYLOAD_BYTES;
}

#if defined(__APPLE__)
typedef struct tuntun_darwin_ctap2_report_state {
    uint8_t input_report[TUNTUN_CTAP2_HID_PACKET_BYTES + 1];
    uint8_t packet[TUNTUN_CTAP2_HID_PACKET_BYTES];
    int ready;
    IOReturn result;
} tuntun_darwin_ctap2_report_state;

static void tuntun_darwin_ctap2_input_report_callback(
    void *context,
    IOReturn result,
    void *sender,
    IOHIDReportType type,
    uint32_t report_id,
    uint8_t *report,
    CFIndex report_length
) {
    tuntun_darwin_ctap2_report_state *state =
        (tuntun_darwin_ctap2_report_state *)context;
    (void)sender;
    (void)type;
    if (state == NULL) {
        return;
    }
    memset(state->packet, 0, sizeof(state->packet));
    state->result = result;
    if (
        result == 0 &&
        report_id == 0 &&
        report != NULL &&
        report_length == TUNTUN_CTAP2_HID_PACKET_BYTES
    ) {
        memcpy(state->packet, report, TUNTUN_CTAP2_HID_PACKET_BYTES);
    } else if (
        result == 0 &&
        report_id == 0 &&
        report != NULL &&
        report_length == TUNTUN_CTAP2_HID_PACKET_BYTES + 1 &&
        report[0] == 0
    ) {
        memcpy(state->packet, report + 1, TUNTUN_CTAP2_HID_PACKET_BYTES);
    } else {
        state->result = -1;
    }
    state->ready = 1;
}

static IOHIDDeviceRef tuntun_darwin_open_ctap2_hid_device(void) {
    enum { tuntun_kCFNumberIntType = 9 };
    enum { tuntun_kCFStringEncodingUTF8 = 0x08000100 };
    int usage_page = TUNTUN_FIDO_USAGE_PAGE;
    int usage = TUNTUN_FIDO_USAGE;
    CFMutableDictionaryRef matching = NULL;
    CFNumberRef usage_page_number = NULL;
    CFNumberRef usage_number = NULL;
    CFStringRef usage_page_key = NULL;
    CFStringRef usage_key = NULL;
    IOHIDManagerRef manager = NULL;
    CFSetRef device_set = NULL;
    const void *devices[64];
    CFIndex device_count;

    if (
        CFDictionaryCreateMutable == NULL ||
        CFDictionarySetValue == NULL ||
        CFNumberCreate == NULL ||
        CFStringCreateWithCString == NULL ||
        CFRetain == NULL ||
        CFRelease == NULL ||
        CFRunLoopGetCurrent == NULL ||
        CFRunLoopRunInMode == NULL ||
        CFSetGetCount == NULL ||
        CFSetGetValues == NULL ||
        IOHIDManagerCreate == NULL ||
        IOHIDManagerSetDeviceMatching == NULL ||
        IOHIDManagerOpen == NULL ||
        IOHIDManagerCopyDevices == NULL ||
        IOHIDDeviceOpen == NULL ||
        IOHIDDeviceSetReport == NULL ||
        IOHIDDeviceRegisterInputReportCallback == NULL ||
        IOHIDDeviceScheduleWithRunLoop == NULL ||
        IOHIDDeviceUnscheduleFromRunLoop == NULL
    ) {
        return NULL;
    }
    matching = CFDictionaryCreateMutable(NULL, 0, NULL, NULL);
    usage_page_number = CFNumberCreate(
        NULL,
        tuntun_kCFNumberIntType,
        &usage_page
    );
    usage_number = CFNumberCreate(NULL, tuntun_kCFNumberIntType, &usage);
    usage_page_key = CFStringCreateWithCString(
        NULL,
        "DeviceUsagePage",
        tuntun_kCFStringEncodingUTF8
    );
    usage_key = CFStringCreateWithCString(
        NULL,
        "DeviceUsage",
        tuntun_kCFStringEncodingUTF8
    );
    manager = IOHIDManagerCreate(NULL, 0);
    if (
        matching == NULL ||
        usage_page_number == NULL ||
        usage_number == NULL ||
        usage_page_key == NULL ||
        usage_key == NULL ||
        manager == NULL
    ) {
        if (matching != NULL) {
            CFRelease((CFTypeRef)matching);
        }
        if (usage_page_number != NULL) {
            CFRelease((CFTypeRef)usage_page_number);
        }
        if (usage_number != NULL) {
            CFRelease((CFTypeRef)usage_number);
        }
        if (usage_page_key != NULL) {
            CFRelease((CFTypeRef)usage_page_key);
        }
        if (usage_key != NULL) {
            CFRelease((CFTypeRef)usage_key);
        }
        if (manager != NULL) {
            CFRelease((CFTypeRef)manager);
        }
        return NULL;
    }
    CFDictionarySetValue(matching, usage_page_key, usage_page_number);
    CFDictionarySetValue(matching, usage_key, usage_number);
    IOHIDManagerSetDeviceMatching(manager, (CFDictionaryRef)matching);
    if (IOHIDManagerOpen(manager, 0) != 0) {
        CFRelease((CFTypeRef)matching);
        CFRelease((CFTypeRef)usage_page_number);
        CFRelease((CFTypeRef)usage_number);
        CFRelease((CFTypeRef)usage_page_key);
        CFRelease((CFTypeRef)usage_key);
        CFRelease((CFTypeRef)manager);
        return NULL;
    }
    device_set = IOHIDManagerCopyDevices(manager);
    if (device_set == NULL) {
        CFRelease((CFTypeRef)matching);
        CFRelease((CFTypeRef)usage_page_number);
        CFRelease((CFTypeRef)usage_number);
        CFRelease((CFTypeRef)usage_page_key);
        CFRelease((CFTypeRef)usage_key);
        CFRelease((CFTypeRef)manager);
        return NULL;
    }
    device_count = CFSetGetCount(device_set);
    if (device_count <= 0 || device_count > (CFIndex)(sizeof(devices) / sizeof(devices[0]))) {
        CFRelease((CFTypeRef)device_set);
        CFRelease((CFTypeRef)matching);
        CFRelease((CFTypeRef)usage_page_number);
        CFRelease((CFTypeRef)usage_number);
        CFRelease((CFTypeRef)usage_page_key);
        CFRelease((CFTypeRef)usage_key);
        CFRelease((CFTypeRef)manager);
        return NULL;
    }
    CFSetGetValues(device_set, devices);
    for (CFIndex index = 0; index < device_count; index++) {
        IOHIDDeviceRef device = (IOHIDDeviceRef)devices[index];
        if (device != NULL && IOHIDDeviceOpen(device, 0) == 0) {
            IOHIDDeviceRef retained_device = (IOHIDDeviceRef)CFRetain((CFTypeRef)device);
            if (retained_device == NULL) {
                if (IOHIDDeviceClose != NULL) {
                    IOHIDDeviceClose(device, 0);
                }
                continue;
            }
            CFRelease((CFTypeRef)device_set);
            CFRelease((CFTypeRef)matching);
            CFRelease((CFTypeRef)usage_page_number);
            CFRelease((CFTypeRef)usage_number);
            CFRelease((CFTypeRef)usage_page_key);
            CFRelease((CFTypeRef)usage_key);
            CFRelease((CFTypeRef)manager);
            return retained_device;
        }
    }
    CFRelease((CFTypeRef)device_set);
    CFRelease((CFTypeRef)matching);
    CFRelease((CFTypeRef)usage_page_number);
    CFRelease((CFTypeRef)usage_number);
    CFRelease((CFTypeRef)usage_page_key);
    CFRelease((CFTypeRef)usage_key);
    CFRelease((CFTypeRef)manager);
    return NULL;
}

static int tuntun_darwin_ctap2_write_report(IOHIDDeviceRef device, const uint8_t packet[64]) {
    return IOHIDDeviceSetReport(device, 1, 0, packet, TUNTUN_CTAP2_HID_PACKET_BYTES) == 0;
}

static int tuntun_darwin_ctap2_read_report(
    CFStringRef run_loop_mode,
    tuntun_darwin_ctap2_report_state *state,
    uint8_t packet[64]
) {
    time_t deadline = time(NULL) + 5;
    if (run_loop_mode == NULL || state == NULL) {
        return 0;
    }
    state->ready = 0;
    state->result = -1;
    memset(state->packet, 0, sizeof(state->packet));
    while (!state->ready) {
        (void)CFRunLoopRunInMode(run_loop_mode, 0.05, 1);
        if (time(NULL) > deadline) {
            return 0;
        }
    }
    if (state->result != 0) {
        return 0;
    }
    memcpy(packet, state->packet, TUNTUN_CTAP2_HID_PACKET_BYTES);
    return 1;
}

static int tuntun_darwin_ctap2_proxy_request(
    int socket_fd,
    IOHIDDeviceRef device,
    CFStringRef run_loop_mode,
    tuntun_darwin_ctap2_report_state *state
) {
    uint8_t packet[TUNTUN_CTAP2_HID_PACKET_BYTES];
    size_t payload_length;
    size_t continuation_count;
    if (!tuntun_read_exact(socket_fd, packet, sizeof(packet)) || (packet[4] & 0x80) == 0) {
        return 0;
    }
    payload_length = ((size_t)packet[5] << 8) | (size_t)packet[6];
    if (payload_length > TUNTUN_CTAP2_HID_MAX_PAYLOAD_BYTES) {
        return 0;
    }
    continuation_count = tuntun_ctap2_hid_continuation_count(payload_length);
    if (continuation_count > 0x80) {
        return 0;
    }
    if (!tuntun_darwin_ctap2_write_report(device, packet)) {
        return 0;
    }
    for (size_t index = 0; index < continuation_count; index++) {
        if (!tuntun_read_exact(socket_fd, packet, sizeof(packet)) ||
            packet[4] != (uint8_t)index ||
            !tuntun_darwin_ctap2_write_report(device, packet)) {
            return 0;
        }
    }
    while (1) {
        if (!tuntun_darwin_ctap2_read_report(run_loop_mode, state, packet) ||
            !tuntun_write_exact(socket_fd, packet, sizeof(packet))) {
            return 0;
        }
        if (packet[4] == TUNTUN_CTAP2_HID_COMMAND_KEEPALIVE) {
            continue;
        }
        if ((packet[4] & 0x80) == 0) {
            return 0;
        }
        payload_length = ((size_t)packet[5] << 8) | (size_t)packet[6];
        if (payload_length > TUNTUN_CTAP2_HID_MAX_PAYLOAD_BYTES) {
            return 0;
        }
        continuation_count = tuntun_ctap2_hid_continuation_count(payload_length);
        if (continuation_count > 0x80) {
            return 0;
        }
        for (size_t index = 0; index < continuation_count; index++) {
            if (!tuntun_darwin_ctap2_read_report(run_loop_mode, state, packet) ||
                packet[4] != (uint8_t)index ||
                !tuntun_write_exact(socket_fd, packet, sizeof(packet))) {
                return 0;
            }
        }
        return 1;
    }
}

static void tuntun_darwin_ctap2_hid_proxy(int socket_fd) {
    enum { tuntun_kCFStringEncodingUTF8 = 0x08000100 };
    IOHIDDeviceRef device = tuntun_darwin_open_ctap2_hid_device();
    CFRunLoopRef run_loop = NULL;
    CFStringRef run_loop_mode = NULL;
    tuntun_darwin_ctap2_report_state report_state;
    if (device == NULL) {
        _exit(70);
    }
    memset(&report_state, 0, sizeof(report_state));
    run_loop = CFRunLoopGetCurrent();
    run_loop_mode = CFStringCreateWithCString(
        NULL,
        "kCFRunLoopDefaultMode",
        tuntun_kCFStringEncodingUTF8
    );
    if (run_loop == NULL || run_loop_mode == NULL) {
        if (run_loop_mode != NULL) {
            CFRelease((CFTypeRef)run_loop_mode);
        }
        if (IOHIDDeviceClose != NULL) {
            IOHIDDeviceClose(device, 0);
        }
        CFRelease((CFTypeRef)device);
        _exit(70);
    }
    IOHIDDeviceRegisterInputReportCallback(
        device,
        report_state.input_report,
        sizeof(report_state.input_report),
        tuntun_darwin_ctap2_input_report_callback,
        &report_state
    );
    IOHIDDeviceScheduleWithRunLoop(device, run_loop, run_loop_mode);
    while (
        tuntun_darwin_ctap2_proxy_request(
            socket_fd,
            device,
            run_loop_mode,
            &report_state
        )
    ) {
    }
    IOHIDDeviceUnscheduleFromRunLoop(device, run_loop, run_loop_mode);
    if (IOHIDDeviceClose != NULL) {
        IOHIDDeviceClose(device, 0);
    }
    CFRelease((CFTypeRef)run_loop_mode);
    CFRelease((CFTypeRef)device);
    _exit(0);
}
#endif

static int tuntun_open_ctap2_hid_transport(pid_t *proxy_pid) {
#if defined(__APPLE__)
    int endpoints[2];
    pid_t child;
    if (proxy_pid != NULL) {
        *proxy_pid = 0;
    }
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, endpoints) == -1) {
        return -1;
    }
    child = fork();
    if (child == -1) {
        close(endpoints[0]);
        close(endpoints[1]);
        return -1;
    }
    if (child == 0) {
        tuntun_close_all_except(endpoints[1]);
        tuntun_darwin_ctap2_hid_proxy(endpoints[1]);
    }
    close(endpoints[1]);
    if (tuntun_clear_cloexec(endpoints[0]) == -1) {
        close(endpoints[0]);
        tuntun_terminate_ctap2_proxy_bounded(child);
        return -1;
    }
    if (proxy_pid != NULL) {
        *proxy_pid = child;
    }
    return endpoints[0];
#endif
#if defined(__linux__)
    if (proxy_pid != NULL) {
        *proxy_pid = 0;
    }
    char path[32];
    for (unsigned int index = 0; index < 64; index++) {
        int written = snprintf(path, sizeof(path), "/dev/hidraw%u", index);
        int fd;
        struct stat metadata;
        if (written <= 0 || written >= (int)sizeof(path)) {
            return -1;
        }
        fd = open(path, O_RDWR | O_NOFOLLOW | O_CLOEXEC);
        if (fd == -1) {
            continue;
        }
        if (
            fstat(fd, &metadata) == 0 &&
            S_ISCHR(metadata.st_mode) &&
            tuntun_clear_cloexec(fd) != -1
        ) {
            return fd;
        }
        close(fd);
    }
#endif
    return -1;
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

typedef struct {
    char authorization_record_sha256[65];
    char owner_presence_receipt_sha256[65];
    char target_public_key_sha256[65];
    char owner_credential_id[TUNTUN_MAX_OWNER_CREDENTIAL_ID_BYTES];
    char target_id[TUNTUN_MAX_TARGET_ID_BYTES];
} tuntun_native_bootstrap_claim;

static int tuntun_verify_owner_authorization_bindings(
    int authorization_fd,
    int owner_trust_fd,
    const char *candidate_manifest_digest,
    const char *source_policy_digest,
    const char *runtime_manifest_digest,
    const char *runtime_tar_digest,
    tuntun_native_bootstrap_claim *claim
) {
    char authorization_json[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + 1];
    char owner_trust_json[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + 1];
    char authorized_candidate_manifest_digest[65];
    char authorized_source_policy_digest[65];
    char authorized_runtime_manifest_digest[65];
    char authorized_runtime_tar_digest[65];
    char authorized_target_public_key_digest[65];
    char owner_presence_receipt_digest[65];
    char authorization_record_digest[65];
    char authorization_owner_id[TUNTUN_MAX_OWNER_CREDENTIAL_ID_BYTES];
    char owner_trust_owner_id[TUNTUN_MAX_OWNER_CREDENTIAL_ID_BYTES];
    char record_target_id[TUNTUN_MAX_TARGET_ID_BYTES];
    char owner_trust_target_id[TUNTUN_MAX_TARGET_ID_BYTES];
    char owner_public_key_b64[45];
    char signature_b64[89];
    char record_json[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + 1];
    const char *record_start = NULL;
    size_t record_length = 0;
    static const uint8_t signature_domain[] = "tuntun:bootstrap-authorization:v1";
    uint8_t owner_public_key[32];
    uint8_t signature[64];
    uint8_t signed_message[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + sizeof(signature_domain)];
    size_t signed_message_length;

    if (
        claim == NULL ||
        !tuntun_read_fd_bounded(
            authorization_fd,
            authorization_json,
            sizeof(authorization_json),
            TUNTUN_MAX_BOOTSTRAP_FILE_BYTES
        ) ||
        !tuntun_read_fd_bounded(
            owner_trust_fd,
            owner_trust_json,
            sizeof(owner_trust_json),
            TUNTUN_MAX_BOOTSTRAP_FILE_BYTES
        ) ||
        !strstr(authorization_json, "\"purpose\":\"phase1.household-core.bootstrap.v1\"") ||
        !tuntun_extract_json_string(
            authorization_json,
            "owner_credential_id",
            authorization_owner_id,
            sizeof(authorization_owner_id)
        ) ||
        !tuntun_extract_json_string(
            owner_trust_json,
            "owner_credential_id",
            owner_trust_owner_id,
            sizeof(owner_trust_owner_id)
        ) ||
        !tuntun_extract_json_string(
            owner_trust_json,
            "target_id",
            owner_trust_target_id,
            sizeof(owner_trust_target_id)
        ) ||
        strncmp(
            authorization_owner_id,
            "owner:external:v",
            strlen("owner:external:v")
        ) != 0 ||
        strcmp(authorization_owner_id, owner_trust_owner_id) != 0 ||
        !tuntun_extract_digest(
            authorization_json,
            "owner_presence_receipt_sha256",
            owner_presence_receipt_digest
        ) ||
        !tuntun_has_canonical_signature_field(authorization_json) ||
        !tuntun_extract_json_string(
            authorization_json,
            "signature_b64",
            signature_b64,
            sizeof(signature_b64)
        ) ||
        !tuntun_extract_json_string(
            owner_trust_json,
            "owner_public_key_b64",
            owner_public_key_b64,
            sizeof(owner_public_key_b64)
        ) ||
        !tuntun_base64_decode_exact(owner_public_key_b64, 44, owner_public_key, sizeof(owner_public_key)) ||
        !tuntun_base64_decode_exact(signature_b64, 88, signature, sizeof(signature)) ||
        !tuntun_extract_json_object(authorization_json, "record", &record_start, &record_length)
    ) {
        return 0;
    }
    if (record_length >= sizeof(record_json)) {
        return 0;
    }
    memcpy(record_json, record_start, record_length);
    record_json[record_length] = '\0';
    if (
        !tuntun_extract_digest(
            record_json,
            "candidate_manifest_sha256",
            authorized_candidate_manifest_digest
        ) ||
        !tuntun_extract_digest(
            record_json,
            "source_policy_sha256",
            authorized_source_policy_digest
        ) ||
        !tuntun_extract_digest(
            record_json,
            "preflight_runtime_manifest_sha256",
            authorized_runtime_manifest_digest
        ) ||
        !tuntun_extract_digest(
            record_json,
            "preflight_runtime_tar_sha256",
            authorized_runtime_tar_digest
        ) ||
        !tuntun_extract_digest(
            record_json,
            "target_public_key_sha256",
            authorized_target_public_key_digest
        ) ||
        !tuntun_extract_json_string(
            record_json,
            "target_id",
            record_target_id,
            sizeof(record_target_id)
        )
    ) {
        return 0;
    }
    tuntun_sha256_bytes_hex((const uint8_t *)record_start, record_length, authorization_record_digest);
    signed_message_length = sizeof(signature_domain) + record_length;
    if (signed_message_length > sizeof(signed_message)) {
        return 0;
    }
    memcpy(signed_message, signature_domain, sizeof(signature_domain));
    memcpy(signed_message + sizeof(signature_domain), record_start, record_length);
    if (
        memcmp(authorized_candidate_manifest_digest, candidate_manifest_digest, 65) != 0 ||
        memcmp(authorized_source_policy_digest, source_policy_digest, 65) != 0 ||
        memcmp(authorized_runtime_manifest_digest, runtime_manifest_digest, 65) != 0 ||
        memcmp(authorized_runtime_tar_digest, runtime_tar_digest, 65) != 0 ||
        strcmp(record_target_id, owner_trust_target_id) != 0 ||
        !tuntun_verify_ed25519_signature(
            owner_public_key,
            signature,
            signed_message,
            signed_message_length
        )
    ) {
        return 0;
    }
    memcpy(claim->authorization_record_sha256, authorization_record_digest, 65);
    memcpy(claim->owner_presence_receipt_sha256, owner_presence_receipt_digest, 65);
    memcpy(claim->target_public_key_sha256, authorized_target_public_key_digest, 65);
    snprintf(
        claim->owner_credential_id,
        sizeof(claim->owner_credential_id),
        "%s",
        authorization_owner_id
    );
    snprintf(claim->target_id, sizeof(claim->target_id), "%s", record_target_id);
    return 1;
}

static int tuntun_verify_owner_presence_receipt(
    int owner_presence_fd,
    int owner_trust_fd,
    const tuntun_native_bootstrap_claim *claim
) {
    char owner_presence_json[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + 1];
    char owner_trust_json[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + 1];
    char schema_version[8];
    char trust_owner_id[TUNTUN_MAX_OWNER_CREDENTIAL_ID_BYTES];
    char presence_owner_id[TUNTUN_MAX_OWNER_CREDENTIAL_ID_BYTES];
    char trust_target_id[TUNTUN_MAX_TARGET_ID_BYTES];
    char presence_target_id[TUNTUN_MAX_TARGET_ID_BYTES];
    char presence_authorization_digest[65];
    char presence_owner_public_key_digest[65];
    char actual_owner_public_key_digest[65];
    char target_public_key_digest[65];
    char owner_public_key_b64[45];
    char target_public_key_b64[TUNTUN_MAX_TARGET_PUBLIC_KEY_DER_B64_BYTES + 1];
    char challenge_b64[45];
    char target_signature_b64[TUNTUN_MAX_P256_SIGNATURE_B64_BYTES + 1];
    char receipt_signature_b64[89];
    char verified_at[TUNTUN_MAX_TIMESTAMP_BYTES];
    char target_message_json[1024];
    char owner_presence_body[1400];
    char owner_presence_canonical[1600];
    char owner_presence_digest[65];
    uint8_t owner_public_key[32];
    uint8_t target_public_key_der[TUNTUN_MAX_TARGET_PUBLIC_KEY_DER_BYTES];
    uint8_t challenge[32];
    uint8_t target_signature[TUNTUN_MAX_P256_SIGNATURE_BYTES];
    uint8_t receipt_signature[64];
    uint8_t target_message[sizeof(TUNTUN_BOOTSTRAP_TARGET_DOMAIN) + sizeof(target_message_json)];
    uint8_t owner_presence_message[
        sizeof(TUNTUN_BOOTSTRAP_OWNER_PRESENCE_DOMAIN) + sizeof(owner_presence_body)
    ];
    size_t target_public_key_der_length = 0;
    size_t target_signature_length = 0;
    size_t target_message_json_length = 0;
    size_t target_message_length = 0;
    size_t owner_presence_body_length = 0;
    size_t owner_presence_message_length = 0;
    int written;

    if (
        claim == NULL ||
        !tuntun_read_fd_bounded(
            owner_presence_fd,
            owner_presence_json,
            sizeof(owner_presence_json),
            TUNTUN_MAX_BOOTSTRAP_FILE_BYTES
        ) ||
        !tuntun_read_fd_bounded(
            owner_trust_fd,
            owner_trust_json,
            sizeof(owner_trust_json),
            TUNTUN_MAX_BOOTSTRAP_FILE_BYTES
        ) ||
        !tuntun_extract_json_string(
            owner_presence_json,
            "schema_version",
            schema_version,
            sizeof(schema_version)
        ) ||
        strcmp(schema_version, "1.0") != 0 ||
        !tuntun_extract_json_string(
            owner_trust_json,
            "owner_credential_id",
            trust_owner_id,
            sizeof(trust_owner_id)
        ) ||
        !tuntun_extract_json_string(
            owner_presence_json,
            "owner_credential_id",
            presence_owner_id,
            sizeof(presence_owner_id)
        ) ||
        !tuntun_extract_json_string(
            owner_trust_json,
            "target_id",
            trust_target_id,
            sizeof(trust_target_id)
        ) ||
        !tuntun_extract_json_string(
            owner_presence_json,
            "target_id",
            presence_target_id,
            sizeof(presence_target_id)
        ) ||
        strcmp(trust_owner_id, claim->owner_credential_id) != 0 ||
        strcmp(presence_owner_id, claim->owner_credential_id) != 0 ||
        strcmp(trust_target_id, claim->target_id) != 0 ||
        strcmp(presence_target_id, claim->target_id) != 0 ||
        !tuntun_extract_json_string(
            owner_presence_json,
            "authorization_record_sha256",
            presence_authorization_digest,
            sizeof(presence_authorization_digest)
        ) ||
        !tuntun_is_hex_digest(presence_authorization_digest) ||
        strcmp(presence_authorization_digest, claim->authorization_record_sha256) != 0 ||
        !tuntun_extract_json_string(
            owner_presence_json,
            "owner_public_key_sha256",
            presence_owner_public_key_digest,
            sizeof(presence_owner_public_key_digest)
        ) ||
        !tuntun_is_hex_digest(presence_owner_public_key_digest) ||
        !tuntun_extract_json_string(
            owner_presence_json,
            "target_proof_challenge_b64",
            challenge_b64,
            sizeof(challenge_b64)
        ) ||
        !tuntun_extract_json_string(
            owner_presence_json,
            "target_proof_signature_b64",
            target_signature_b64,
            sizeof(target_signature_b64)
        ) ||
        !tuntun_extract_json_string(
            owner_presence_json,
            "receipt_signature_b64",
            receipt_signature_b64,
            sizeof(receipt_signature_b64)
        ) ||
        !tuntun_extract_json_string(
            owner_presence_json,
            "verified_at",
            verified_at,
            sizeof(verified_at)
        ) ||
        !tuntun_timestamp_is_fresh(verified_at) ||
        !tuntun_extract_json_string(
            owner_trust_json,
            "owner_public_key_b64",
            owner_public_key_b64,
            sizeof(owner_public_key_b64)
        ) ||
        !tuntun_extract_json_string(
            owner_trust_json,
            "target_public_key_der_b64",
            target_public_key_b64,
            sizeof(target_public_key_b64)
        ) ||
        !tuntun_base64_decode_exact(
            owner_public_key_b64,
            44,
            owner_public_key,
            sizeof(owner_public_key)
        ) ||
        !tuntun_base64_decode_bounded(
            target_public_key_b64,
            strlen(target_public_key_b64),
            target_public_key_der,
            sizeof(target_public_key_der),
            &target_public_key_der_length
        ) ||
        target_public_key_der_length < 16 ||
        !tuntun_der_contains_p256_spki_oid(target_public_key_der, target_public_key_der_length) ||
        !tuntun_base64_decode_exact(challenge_b64, 44, challenge, sizeof(challenge)) ||
        !tuntun_base64_decode_bounded(
            target_signature_b64,
            strlen(target_signature_b64),
            target_signature,
            sizeof(target_signature),
            &target_signature_length
        ) ||
        target_signature_length < 64 ||
        !tuntun_base64_decode_exact(
            receipt_signature_b64,
            88,
            receipt_signature,
            sizeof(receipt_signature)
        )
    ) {
        return 0;
    }

    tuntun_sha256_bytes_hex(owner_public_key, sizeof(owner_public_key), actual_owner_public_key_digest);
    if (strcmp(actual_owner_public_key_digest, presence_owner_public_key_digest) != 0) {
        return 0;
    }
    tuntun_sha256_bytes_hex(
        target_public_key_der,
        target_public_key_der_length,
        target_public_key_digest
    );
    if (strcmp(target_public_key_digest, claim->target_public_key_sha256) != 0) {
        return 0;
    }

    written = snprintf(
        target_message_json,
        sizeof(target_message_json),
        "{\"authorization_record_sha256\":\"%s\",\"challenge_b64\":\"%s\","
        "\"owner_credential_id\":\"%s\","
        "\"schema_version\":\"tuntun.bootstrap-target-proof.v1\","
        "\"target_id\":\"%s\",\"target_public_key_sha256\":\"%s\"}",
        claim->authorization_record_sha256,
        challenge_b64,
        claim->owner_credential_id,
        claim->target_id,
        target_public_key_digest
    );
    if (written <= 0 || (size_t)written >= sizeof(target_message_json)) {
        return 0;
    }
    target_message_json_length = (size_t)written;
    memcpy(target_message, TUNTUN_BOOTSTRAP_TARGET_DOMAIN, sizeof(TUNTUN_BOOTSTRAP_TARGET_DOMAIN));
    memcpy(
        target_message + sizeof(TUNTUN_BOOTSTRAP_TARGET_DOMAIN),
        target_message_json,
        target_message_json_length
    );
    target_message_length = sizeof(TUNTUN_BOOTSTRAP_TARGET_DOMAIN) + target_message_json_length;
    if (
        !tuntun_verify_p256_der_signature(
            target_public_key_der,
            target_public_key_der_length,
            target_signature,
            target_signature_length,
            target_message,
            target_message_length
        )
    ) {
        return 0;
    }

    written = snprintf(
        owner_presence_body,
        sizeof(owner_presence_body),
        "{\"authorization_record_sha256\":\"%s\",\"authorized\":true,"
        "\"owner_credential_id\":\"%s\",\"owner_public_key_sha256\":\"%s\","
        "\"schema_version\":\"1.0\",\"target_id\":\"%s\","
        "\"target_proof_challenge_b64\":\"%s\","
        "\"target_proof_signature_b64\":\"%s\",\"verified_at\":\"%s\"}",
        claim->authorization_record_sha256,
        claim->owner_credential_id,
        actual_owner_public_key_digest,
        claim->target_id,
        challenge_b64,
        target_signature_b64,
        verified_at
    );
    if (written <= 0 || (size_t)written >= sizeof(owner_presence_body)) {
        return 0;
    }
    owner_presence_body_length = (size_t)written;
    tuntun_sha256_bytes_hex(
        (const uint8_t *)owner_presence_body,
        owner_presence_body_length,
        owner_presence_digest
    );
    if (strcmp(owner_presence_digest, claim->owner_presence_receipt_sha256) != 0) {
        return 0;
    }
    written = snprintf(
        owner_presence_canonical,
        sizeof(owner_presence_canonical),
        "{\"authorization_record_sha256\":\"%s\",\"authorized\":true,"
        "\"owner_credential_id\":\"%s\",\"owner_public_key_sha256\":\"%s\","
        "\"receipt_signature_b64\":\"%s\",\"schema_version\":\"1.0\","
        "\"target_id\":\"%s\",\"target_proof_challenge_b64\":\"%s\","
        "\"target_proof_signature_b64\":\"%s\",\"verified_at\":\"%s\"}",
        claim->authorization_record_sha256,
        claim->owner_credential_id,
        actual_owner_public_key_digest,
        receipt_signature_b64,
        claim->target_id,
        challenge_b64,
        target_signature_b64,
        verified_at
    );
    if (
        written <= 0 ||
        (size_t)written >= sizeof(owner_presence_canonical) ||
        strcmp(owner_presence_json, owner_presence_canonical) != 0
    ) {
        return 0;
    }
    memcpy(
        owner_presence_message,
        TUNTUN_BOOTSTRAP_OWNER_PRESENCE_DOMAIN,
        sizeof(TUNTUN_BOOTSTRAP_OWNER_PRESENCE_DOMAIN)
    );
    memcpy(
        owner_presence_message + sizeof(TUNTUN_BOOTSTRAP_OWNER_PRESENCE_DOMAIN),
        owner_presence_body,
        owner_presence_body_length
    );
    owner_presence_message_length =
        sizeof(TUNTUN_BOOTSTRAP_OWNER_PRESENCE_DOMAIN) + owner_presence_body_length;
    return tuntun_verify_ed25519_signature(
        owner_public_key,
        receipt_signature,
        owner_presence_message,
        owner_presence_message_length
    );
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

static int tuntun_current_process_matches_fd(int fd) {
    struct stat retained;
    struct stat current;
    if (fstat(fd, &retained) == -1 || !S_ISREG(retained.st_mode)) {
        return 0;
    }
#if defined(__linux__)
    if (stat("/proc/self/exe", &current) == -1) {
        return 0;
    }
#elif defined(__APPLE__)
    {
        char current_path[PROC_PIDPATHINFO_MAXSIZE];
        int path_length = proc_pidpath(getpid(), current_path, sizeof(current_path));
        if (path_length <= 0 || (size_t)path_length >= sizeof(current_path)) {
            return 0;
        }
        current_path[path_length] = '\0';
        if (stat(current_path, &current) == -1) {
            return 0;
        }
    }
#else
    return 0;
#endif
    return S_ISREG(current.st_mode) &&
           retained.st_dev == current.st_dev &&
           retained.st_ino == current.st_ino;
}

static int tuntun_reap_child(pid_t pid) {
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

static void tuntun_kill_and_reap_child(pid_t pid) {
    if (pid <= 0 || pid == getpid() || pid == getppid()) {
        return;
    }
    kill(pid, SIGTERM);
    kill(pid, SIGKILL);
    (void)tuntun_reap_child(pid);
}

static int tuntun_fd_is_script(int fd) {
    char prefix[2];
    ssize_t count = pread(fd, prefix, sizeof(prefix), 0);
    return count == (ssize_t)sizeof(prefix) && prefix[0] == '#' && prefix[1] == '!';
}

#if defined(__linux__)
static int tuntun_spawn_descriptor_verified_python(
    int runtime_python_fd,
    const char *runtime_python_path,
    const char *runtime_python_cdhash,
    char *const argv[],
    char *const envp[]
) {
    pid_t pid;
    (void)runtime_python_path;
    (void)runtime_python_cdhash;
    if (runtime_python_fd < 0 || argv == NULL || envp == NULL) {
        return 70;
    }
    pid = fork();
    if (pid == -1) {
        return 70;
    }
    if (pid == 0) {
        if (setpgid(0, 0) == -1) {
            _exit(70);
        }
        syscall(SYS_execveat, runtime_python_fd, "", argv, envp, AT_EMPTY_PATH);
        _exit(errno == EACCES ? 126 : 127);
    }
    if (setpgid(pid, pid) == -1 && errno != EACCES && errno != ESRCH) {
        tuntun_kill_and_reap_child(pid);
        return 70;
    }
    return tuntun_reap_child(pid);
}
#elif defined(__APPLE__)
static int tuntun_child_path_matches_retained(
    pid_t pid,
    int retained_fd,
    const char *path
) {
    struct stat retained;
    struct stat child;
    char child_path[PROC_PIDPATHINFO_MAXSIZE];
    int path_length;
    if (tuntun_fd_is_script(retained_fd)) {
        return tuntun_path_matches_fd(retained_fd, path);
    }
    if (fstat(retained_fd, &retained) == -1) {
        return 0;
    }
    path_length = proc_pidpath(pid, child_path, sizeof(child_path));
    if (path_length <= 0 || (size_t)path_length >= sizeof(child_path)) {
        return 0;
    }
    child_path[path_length] = '\0';
    if (stat(child_path, &child) == -1) {
        return 0;
    }
    return retained.st_dev == child.st_dev && retained.st_ino == child.st_ino;
}

static int tuntun_child_codedirectory_matches(pid_t pid, const char *expected_cdhash_hex) {
    uint8_t expected_cdhash[CS_CDHASH_LEN];
    uint8_t actual_cdhash[CS_CDHASH_LEN];
    memset(actual_cdhash, 0, sizeof(actual_cdhash));
    if (!tuntun_hex_cdhash_to_bytes(expected_cdhash_hex, expected_cdhash)) {
        return 0;
    }
    if (csops(pid, CS_OPS_CDHASH, actual_cdhash, sizeof(actual_cdhash)) != 0) {
        return 0;
    }
    return memcmp(actual_cdhash, expected_cdhash, sizeof(actual_cdhash)) == 0;
}

static int tuntun_spawn_descriptor_verified_python(
    int runtime_python_fd,
    const char *runtime_python_path,
    const char *runtime_python_cdhash,
    char *const argv[],
    char *const envp[]
) {
    posix_spawnattr_t attr;
    pid_t pid = 0;
    short flags = POSIX_SPAWN_START_SUSPENDED | POSIX_SPAWN_SETPGROUP;
    int rc;
    if (
        runtime_python_fd < 0 ||
        runtime_python_path == NULL ||
        runtime_python_cdhash == NULL ||
        argv == NULL ||
        envp == NULL ||
        !tuntun_is_hex_cdhash(runtime_python_cdhash) ||
        !tuntun_path_matches_fd(runtime_python_fd, runtime_python_path)
    ) {
        return 70;
    }
    if (posix_spawnattr_init(&attr) != 0) {
        return 70;
    }
    if (
        posix_spawnattr_setflags(&attr, flags) != 0 ||
        posix_spawnattr_setpgroup(&attr, 0) != 0
    ) {
        posix_spawnattr_destroy(&attr);
        return 70;
    }
    rc = posix_spawn(&pid, runtime_python_path, NULL, &attr, argv, envp);
    posix_spawnattr_destroy(&attr);
    if (rc != 0 || pid <= 0 || pid == getpid() || pid == getppid()) {
        return 70;
    }
    if (
        !tuntun_path_matches_fd(runtime_python_fd, runtime_python_path) ||
        !tuntun_child_path_matches_retained(pid, runtime_python_fd, runtime_python_path) ||
        !tuntun_child_codedirectory_matches(pid, runtime_python_cdhash)
    ) {
        tuntun_kill_and_reap_child(pid);
        return 70;
    }
    if (kill(pid, SIGCONT) == -1) {
        tuntun_kill_and_reap_child(pid);
        return 70;
    }
    return tuntun_reap_child(pid);
}
#else
static int tuntun_spawn_descriptor_verified_python(
    int runtime_python_fd,
    const char *runtime_python_path,
    const char *runtime_python_cdhash,
    char *const argv[],
    char *const envp[]
) {
    (void)runtime_python_fd;
    (void)runtime_python_path;
    (void)runtime_python_cdhash;
    (void)argv;
    (void)envp;
    return 70;
}
#endif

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
    char native_launcher_relative_path[TUNTUN_MAX_RUNTIME_PATH_BYTES + 1],
    char native_launcher_digest[65],
    char source_policy_digest[65],
    char runtime_manifest_digest[65],
    char runtime_tar_digest[65],
    char runtime_python_digest[65],
    char runtime_id[TUNTUN_MAX_RUNTIME_ID_BYTES],
    tuntun_runtime_manifest_entry **runtime_entries_out,
    size_t *runtime_entry_count_out,
    int *native_launcher_fd_out,
    int *runtime_tar_fd_out,
    char runtime_python_cdhash[41]
) {
    char manifest_json[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + 1];
    char manifest_payload_json[TUNTUN_MAX_BOOTSTRAP_FILE_BYTES + 1];
    char runtime_manifest_json[TUNTUN_MAX_RUNTIME_MANIFEST_BYTES + 1];
    int native_launcher_fd = -1;
    int source_policy_fd = -1;
    int runtime_manifest_fd = -1;
    int runtime_tar_fd = -1;
    int ok = 0;

    if (runtime_python_cdhash == NULL) {
        return 0;
    }
    runtime_python_cdhash[0] = '\0';
    if (
        !tuntun_sha256_fd_hex(manifest_fd, candidate_manifest_digest) ||
        !tuntun_read_fd_bounded(
            manifest_fd,
            manifest_json,
            sizeof(manifest_json),
            TUNTUN_MAX_BOOTSTRAP_FILE_BYTES
        ) ||
        !tuntun_release_manifest_signature_verified(manifest_json, manifest_payload_json) ||
        !strstr(manifest_payload_json, "\"schema_version\":\"tuntun.release-candidate.manifest.v1\"") ||
        !strstr(manifest_payload_json, "\"candidate_version\":\"0.1.0-beta.1\"") ||
        !strstr(manifest_payload_json, "\"release_tag\":\"v0.1.0-beta.1\"") ||
        !strstr(manifest_payload_json, "\"runtime_entrypoints\":[") ||
        !strstr(manifest_payload_json, "\"path\":\"bin/tuntun-core-service\"") ||
        !strstr(manifest_payload_json, "\"path\":\"bin/tuntunctl\"") ||
        !tuntun_extract_json_string(
            manifest_payload_json,
            "native_bootstrap_launcher_path",
            native_launcher_relative_path,
            TUNTUN_MAX_RUNTIME_PATH_BYTES + 1
        ) ||
        !tuntun_runtime_path_valid(native_launcher_relative_path) ||
        !tuntun_extract_digest(
            manifest_payload_json,
            "native_bootstrap_launcher_sha256",
            native_launcher_digest
        ) ||
        !tuntun_extract_digest(manifest_payload_json, "source_policy_sha256", source_policy_digest) ||
        !tuntun_extract_digest(
            manifest_payload_json,
            "preflight_runtime_manifest_sha256",
            runtime_manifest_digest
        ) ||
        !tuntun_extract_digest(
            manifest_payload_json,
            "preflight_runtime_tar_sha256",
            runtime_tar_digest
        )
    ) {
        return 0;
    }

    native_launcher_fd = tuntun_open_regular_file_at(
        candidate_fd,
        native_launcher_relative_path,
        TUNTUN_MAX_RUNTIME_EXECUTABLE_BYTES,
        1
    );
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
    ok = native_launcher_fd >= 0 &&
         source_policy_fd >= 0 &&
         runtime_manifest_fd >= 0 &&
         runtime_tar_fd >= 0 &&
         tuntun_fd_digest_matches(native_launcher_fd, native_launcher_digest) &&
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
         tuntun_extract_runtime_id(runtime_manifest_json, runtime_id) &&
         tuntun_parse_runtime_manifest_inventory(
             runtime_manifest_json,
             runtime_entries_out,
             runtime_entry_count_out
         );
    if (ok) {
#if defined(__APPLE__)
        int found_python_cdhash = 0;
        for (size_t index = 0; index < *runtime_entry_count_out; index++) {
            tuntun_runtime_manifest_entry *entry = &(*runtime_entries_out)[index];
            if (strcmp(entry->path, TUNTUN_RUNTIME_PYTHON_MANIFEST_PATH) == 0) {
                if (!entry->kind_directory && tuntun_is_hex_cdhash(entry->darwin_cdhash)) {
                    memcpy(runtime_python_cdhash, entry->darwin_cdhash, 41);
                    found_python_cdhash = 1;
                }
                break;
            }
        }
        ok = found_python_cdhash;
#else
        runtime_python_cdhash[0] = '\0';
#endif
    }
    if (ok) {
        *native_launcher_fd_out = native_launcher_fd;
        native_launcher_fd = -1;
        *runtime_tar_fd_out = runtime_tar_fd;
        runtime_tar_fd = -1;
    }
    tuntun_close_if_open(&native_launcher_fd);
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
    uid_t expected_uid = TUNTUN_TEST_ALLOW_UNPRIVILEGED_MATERIALIZATION ? geteuid() : 0;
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
        metadata.st_uid == expected_uid &&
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

static int tuntun_read_exact(int fd, uint8_t *buffer, size_t length) {
    size_t total = 0;
    while (total < length) {
        ssize_t count = read(fd, buffer + total, length - total);
        if (count <= 0) {
            return 0;
        }
        total += (size_t)count;
    }
    return 1;
}

static int tuntun_write_exact(int fd, const uint8_t *buffer, size_t length) {
    size_t total = 0;
    while (total < length) {
        ssize_t count = write(fd, buffer + total, length - total);
        if (count <= 0) {
            return 0;
        }
        total += (size_t)count;
    }
    return 1;
}

static int tuntun_block_all_zero(const uint8_t block[TUNTUN_TAR_BLOCK_BYTES]) {
    for (size_t index = 0; index < TUNTUN_TAR_BLOCK_BYTES; index++) {
        if (block[index] != 0) {
            return 0;
        }
    }
    return 1;
}

static size_t tuntun_tar_field_length(const uint8_t *field, size_t max_length) {
    size_t length = 0;
    while (length < max_length && field[length] != '\0') {
        length++;
    }
    return length;
}

static int tuntun_tar_parse_octal(const uint8_t *field, size_t field_length, uint64_t *value) {
    size_t index = 0;
    uint64_t parsed = 0;
    int saw_digit = 0;
    while (index < field_length && (field[index] == ' ' || field[index] == '\0')) {
        index++;
    }
    while (index < field_length && field[index] >= '0' && field[index] <= '7') {
        uint64_t digit = (uint64_t)(field[index] - '0');
        if (parsed > (UINT64_MAX - digit) / 8) {
            return 0;
        }
        parsed = parsed * 8 + digit;
        saw_digit = 1;
        index++;
    }
    while (index < field_length && (field[index] == ' ' || field[index] == '\0')) {
        index++;
    }
    if (!saw_digit || index != field_length) {
        return 0;
    }
    *value = parsed;
    return 1;
}

static int tuntun_tar_checksum_valid(const uint8_t header[TUNTUN_TAR_BLOCK_BYTES]) {
    uint64_t expected;
    uint64_t actual = 0;
    if (!tuntun_tar_parse_octal(header + 148, 8, &expected)) {
        return 0;
    }
    for (size_t index = 0; index < TUNTUN_TAR_BLOCK_BYTES; index++) {
        if (index >= 148 && index < 156) {
            actual += ' ';
        } else {
            actual += header[index];
        }
    }
    return actual == expected;
}

static int tuntun_tar_header_path(
    const uint8_t header[TUNTUN_TAR_BLOCK_BYTES],
    char path[TUNTUN_MAX_RUNTIME_PATH_BYTES + 1]
) {
    char name[101];
    char prefix[156];
    size_t name_length;
    size_t prefix_length;
    if (memcmp(header + 257, "ustar", 5) != 0) {
        return 0;
    }
    name_length = tuntun_tar_field_length(header, 100);
    prefix_length = tuntun_tar_field_length(header + 345, 155);
    if (name_length == 0 || name_length > 100 || prefix_length > 155) {
        return 0;
    }
    memcpy(name, header, name_length);
    name[name_length] = '\0';
    memcpy(prefix, header + 345, prefix_length);
    prefix[prefix_length] = '\0';
    if (prefix_length > 0) {
        if (snprintf(path, TUNTUN_MAX_RUNTIME_PATH_BYTES + 1, "%s/%s", prefix, name) <= 0 ||
            strlen(prefix) + strlen(name) + 1 > TUNTUN_MAX_RUNTIME_PATH_BYTES) {
            return 0;
        }
    } else {
        if (name_length > TUNTUN_MAX_RUNTIME_PATH_BYTES) {
            return 0;
        }
        memcpy(path, name, name_length + 1);
    }
    size_t path_length = strlen(path);
    if (path_length > 1 && path[path_length - 1] == '/') {
        path[path_length - 1] = '\0';
    }
    return tuntun_runtime_path_valid(path);
}

static tuntun_runtime_manifest_entry *tuntun_find_runtime_entry(
    tuntun_runtime_manifest_entry *entries,
    size_t entry_count,
    const char *path
) {
    for (size_t index = 0; index < entry_count; index++) {
        if (strcmp(entries[index].path, path) == 0) {
            return &entries[index];
        }
    }
    return NULL;
}

static int tuntun_runtime_path_join(
    const char *root_path,
    const char *relative_path,
    char output[4096]
) {
    int written;
    if (!tuntun_runtime_path_valid(relative_path)) {
        return 0;
    }
    written = snprintf(output, 4096, "%s/%s", root_path, relative_path);
    return written > 0 && written < 4096;
}

static int tuntun_extract_runtime_directory(
    const char *root_path,
    tuntun_runtime_manifest_entry *entry,
    int privileged
) {
    char output_path[4096];
    int fd;
    if (!tuntun_runtime_path_join(root_path, entry->path, output_path)) {
        return 0;
    }
    if (mkdir(output_path, 0700) == -1) {
        return 0;
    }
    if (privileged && chown(output_path, 0, 0) == -1) {
        return 0;
    }
    fd = open(output_path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (fd == -1) {
        return 0;
    }
    if (fsync(fd) == -1) {
        close(fd);
        return 0;
    }
    close(fd);
    entry->seen = 1;
    return 1;
}

static int tuntun_extract_runtime_regular_file(
    int runtime_tar_fd,
    const char *root_path,
    tuntun_runtime_manifest_entry *entry,
    int privileged
) {
    char output_path[4096];
    int fd;
    uint64_t remaining = entry->size;
    uint8_t buffer[65536];
    uint8_t hash[32];
    char digest_hex[65];
    tuntun_sha256_ctx ctx;
    if (!tuntun_runtime_path_join(root_path, entry->path, output_path)) {
        return 0;
    }
    fd = open(output_path, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (fd == -1) {
        return 0;
    }
    tuntun_sha256_init(&ctx);
    while (remaining > 0) {
        size_t chunk = remaining > sizeof(buffer) ? sizeof(buffer) : (size_t)remaining;
        if (!tuntun_read_exact(runtime_tar_fd, buffer, chunk) ||
            !tuntun_write_exact(fd, buffer, chunk)) {
            close(fd);
            return 0;
        }
        tuntun_sha256_update(&ctx, buffer, chunk);
        remaining -= chunk;
    }
    tuntun_sha256_final(&ctx, hash);
    for (size_t index = 0; index < sizeof(hash); index++) {
        static const char hex[] = "0123456789abcdef";
        digest_hex[index * 2] = hex[hash[index] >> 4];
        digest_hex[index * 2 + 1] = hex[hash[index] & 0x0f];
    }
    digest_hex[64] = '\0';
    if (memcmp(digest_hex, entry->sha256, 65) != 0) {
        close(fd);
        return 0;
    }
    if (privileged && fchown(fd, 0, 0) == -1) {
        close(fd);
        return 0;
    }
    if (fchmod(fd, entry->mode) == -1 || fsync(fd) == -1) {
        close(fd);
        return 0;
    }
    close(fd);
    entry->seen = 1;
    return 1;
}

static int tuntun_discard_tar_padding(int runtime_tar_fd, uint64_t size) {
    uint64_t padding = (TUNTUN_TAR_BLOCK_BYTES - (size % TUNTUN_TAR_BLOCK_BYTES)) %
                       TUNTUN_TAR_BLOCK_BYTES;
    uint8_t buffer[TUNTUN_TAR_BLOCK_BYTES];
    if (padding == 0) {
        return 1;
    }
    return tuntun_read_exact(runtime_tar_fd, buffer, (size_t)padding);
}

static int tuntun_verify_runtime_manifest_entries(
    const char *root_path,
    tuntun_runtime_manifest_entry *entries,
    size_t entry_count
) {
    char output_path[4096];
    for (size_t index = 0; index < entry_count; index++) {
        if (!entries[index].seen ||
            !tuntun_runtime_path_join(root_path, entries[index].path, output_path)) {
            return 0;
        }
        if (!tuntun_verify_root_owned_nonwritable_path(
            output_path,
            entries[index].kind_directory,
            !entries[index].kind_directory && (entries[index].mode & 0111) != 0,
            entries[index].sha256
        )) {
            return 0;
        }
    }
    return 1;
}

static int tuntun_finalize_runtime_directory_modes(
    const char *root_path,
    tuntun_runtime_manifest_entry *entries,
    size_t entry_count
) {
    char output_path[4096];
    for (size_t index = 0; index < entry_count; index++) {
        if (!entries[index].kind_directory) {
            continue;
        }
        if (!entries[index].seen ||
            !tuntun_runtime_path_join(root_path, entries[index].path, output_path) ||
            chmod(output_path, entries[index].mode) == -1) {
            return 0;
        }
    }
    return 1;
}

static int tuntun_safe_materialize_runtime_tar(
    int runtime_tar_fd,
    const char *root_path,
    tuntun_runtime_manifest_entry *entries,
    size_t entry_count,
    int privileged
) {
    struct stat metadata;
    uint8_t header[TUNTUN_TAR_BLOCK_BYTES];
    uint64_t consumed = 0;
    if (fstat(runtime_tar_fd, &metadata) == -1 ||
        !S_ISREG(metadata.st_mode) ||
        metadata.st_size < 0 ||
        metadata.st_size % TUNTUN_TAR_BLOCK_BYTES != 0 ||
        lseek(runtime_tar_fd, 0, SEEK_SET) == (off_t)-1) {
        return 0;
    }
    while (consumed < (uint64_t)metadata.st_size) {
        char member_path[TUNTUN_MAX_RUNTIME_PATH_BYTES + 1];
        uint64_t mode;
        uint64_t uid;
        uint64_t gid;
        uint64_t size;
        char typeflag;
        tuntun_runtime_manifest_entry *entry;
        if (!tuntun_read_exact(runtime_tar_fd, header, sizeof(header))) {
            return 0;
        }
        consumed += TUNTUN_TAR_BLOCK_BYTES;
        if (tuntun_block_all_zero(header)) {
            while (consumed < (uint64_t)metadata.st_size) {
                if (!tuntun_read_exact(runtime_tar_fd, header, sizeof(header)) ||
                    !tuntun_block_all_zero(header)) {
                    return 0;
                }
                consumed += TUNTUN_TAR_BLOCK_BYTES;
            }
            return tuntun_finalize_runtime_directory_modes(root_path, entries, entry_count) &&
                   tuntun_verify_runtime_manifest_entries(root_path, entries, entry_count);
        }
        if (!tuntun_tar_checksum_valid(header) ||
            !tuntun_tar_header_path(header, member_path) ||
            !tuntun_tar_parse_octal(header + 100, 8, &mode) ||
            !tuntun_tar_parse_octal(header + 108, 8, &uid) ||
            !tuntun_tar_parse_octal(header + 116, 8, &gid) ||
            !tuntun_tar_parse_octal(header + 124, 12, &size) ||
            uid != 0 ||
            gid != 0 ||
            !(mode == 0444 || mode == 0555)) {
            return 0;
        }
        typeflag = (char)header[156];
        entry = tuntun_find_runtime_entry(entries, entry_count, member_path);
        if (entry == NULL || entry->seen || entry->mode != (mode_t)mode || entry->size != size) {
            return 0;
        }
        if (typeflag == '5') {
            if (!entry->kind_directory || size != 0) {
                return 0;
            }
            if (!tuntun_extract_runtime_directory(root_path, entry, privileged)) {
                return 0;
            }
        } else if (typeflag == '\0' || typeflag == '0') {
            if (entry->kind_directory ||
                size > TUNTUN_MAX_RUNTIME_EXECUTABLE_BYTES ||
                !tuntun_extract_runtime_regular_file(runtime_tar_fd, root_path, entry, privileged)) {
                return 0;
            }
            consumed += size;
            if (!tuntun_discard_tar_padding(runtime_tar_fd, size)) {
                return 0;
            }
            consumed += (TUNTUN_TAR_BLOCK_BYTES - (size % TUNTUN_TAR_BLOCK_BYTES)) %
                        TUNTUN_TAR_BLOCK_BYTES;
        } else {
            return 0;
        }
    }
    return 0;
}

static int tuntun_materialize_runtime_tar(
    int runtime_tar_fd,
    const char *runtime_id,
    const char *runtime_python_digest,
    tuntun_runtime_manifest_entry *runtime_entries,
    size_t runtime_entry_count,
    char runtime_python_path[4096],
    char runtime_root_path[4096]
) {
    char parent_template[] = "/tmp/tuntun-preflight-runtime.XXXXXX";
    char root_path[4096];
    char bin_path[4096];
    char *parent_path;
    int privileged = geteuid() == 0;

    if (!privileged && !TUNTUN_TEST_ALLOW_UNPRIVILEGED_MATERIALIZATION) {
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
        mkdir(root_path, 0700) == -1
    ) {
        return 0;
    }
    if (privileged && (chown(parent_path, 0, 0) == -1 || chown(root_path, 0, 0) == -1)) {
        return 0;
    }

    if (!tuntun_safe_materialize_runtime_tar(
            runtime_tar_fd,
            root_path,
            runtime_entries,
            runtime_entry_count,
            privileged
        )) {
        return 0;
    }
    if (privileged && chown(root_path, 0, 0) == -1) {
        return 0;
    }
    if (chmod(root_path, 0555) == -1 ||
        chmod(parent_path, 0555) == -1) {
        return 0;
    }
    if (snprintf(runtime_root_path, 4096, "%s", root_path) <= 0 ||
        snprintf(runtime_root_path, 4096, "%s", root_path) >= 4096) {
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
    int enrolled_owner_credential_fd = -1;
    int native_launcher_fd = -1;
    int runtime_tar_fd = -1;
    int runtime_root_fd = -1;
    int runtime_manifest_descriptor_fd = -1;
    int source_policy_descriptor_fd = -1;
    int runtime_python_fd = -1;
    int external_credential_fd = -1;
    pid_t external_credential_proxy_pid = 0;
    char candidate_fd_arg[32];
    char manifest_fd_arg[32];
    char authorization_fd_arg[32];
    char owner_trust_fd_arg[32];
    char owner_presence_fd_arg[32];
    char enrolled_owner_credential_fd_arg[32];
    char native_launcher_fd_arg[32];
    char runtime_root_fd_arg[32];
    char runtime_manifest_descriptor_fd_arg[32];
    char source_policy_descriptor_fd_arg[32];
    char runtime_python_fd_arg[32];
    char external_credential_fd_arg[32];
    char external_credential_proxy_pid_arg[32];
    char candidate_manifest_digest[65];
    char native_launcher_digest[65];
    char source_policy_digest[65];
    char runtime_manifest_digest[65];
    char runtime_tar_digest[65];
    char runtime_python_digest[65];
    char runtime_python_cdhash[41];
    char runtime_id[TUNTUN_MAX_RUNTIME_ID_BYTES];
    char native_launcher_relative_path[TUNTUN_MAX_RUNTIME_PATH_BYTES + 1];
    char native_launcher_path[4096];
    char runtime_python_path[4096];
    char runtime_root_path[4096];
    char runtime_manifest_path[4096];
    tuntun_runtime_manifest_entry *runtime_entries = NULL;
    size_t runtime_entry_count = 0;
    tuntun_native_bootstrap_claim bootstrap_claim;
    char *python_argv[52];
    char *const closed_env[] = {
        "LANG=C",
        "LC_ALL=C",
        "PATH=/usr/bin:/bin:/usr/sbin:/sbin",
        NULL,
    };
    int index = 0;
    int written = 0;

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
    enrolled_owner_credential_fd = tuntun_open_enrolled_owner_credential();
    if (
        candidate_fd < 0 ||
        manifest_fd < 0 ||
        authorization_fd < 0 ||
        owner_trust_fd < 0 ||
        owner_presence_fd < 0 ||
        enrolled_owner_credential_fd < 0
    ) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    if (
        !tuntun_verify_candidate_artifacts(
            candidate_fd,
            manifest_fd,
            candidate_manifest_digest,
            native_launcher_relative_path,
            native_launcher_digest,
            source_policy_digest,
            runtime_manifest_digest,
            runtime_tar_digest,
            runtime_python_digest,
            runtime_id,
            &runtime_entries,
            &runtime_entry_count,
            &native_launcher_fd,
            &runtime_tar_fd,
            runtime_python_cdhash
        ) ||
        !tuntun_runtime_path_join(argv[1], native_launcher_relative_path, native_launcher_path) ||
        !tuntun_path_matches_fd(native_launcher_fd, native_launcher_path) ||
        !tuntun_current_process_matches_fd(native_launcher_fd) ||
        !tuntun_verify_owner_authorization_bindings(
            authorization_fd,
            owner_trust_fd,
            candidate_manifest_digest,
            source_policy_digest,
            runtime_manifest_digest,
            runtime_tar_digest,
            &bootstrap_claim
        ) ||
        !tuntun_verify_owner_presence_receipt(
            owner_presence_fd,
            owner_trust_fd,
            &bootstrap_claim
        ) ||
        !tuntun_materialize_runtime_tar(
            runtime_tar_fd,
            runtime_id,
            runtime_python_digest,
            runtime_entries,
            runtime_entry_count,
            runtime_python_path,
            runtime_root_path
        )
    ) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    if (snprintf(
            runtime_manifest_path,
            sizeof(runtime_manifest_path),
            "%s/%s",
            argv[1],
            TUNTUN_RUNTIME_MANIFEST_PATH
        ) <= 0 ||
        snprintf(
            runtime_manifest_path,
            sizeof(runtime_manifest_path),
            "%s/%s",
            argv[1],
            TUNTUN_RUNTIME_MANIFEST_PATH
        ) >= (int)sizeof(runtime_manifest_path)) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    runtime_python_fd = tuntun_open_regular_file(
        runtime_python_path,
        TUNTUN_MAX_RUNTIME_EXECUTABLE_BYTES,
        1
    );
    runtime_root_fd = tuntun_open_candidate_dir(runtime_root_path);
    runtime_manifest_descriptor_fd = tuntun_open_regular_file_at(
        candidate_fd,
        TUNTUN_RUNTIME_MANIFEST_PATH,
        TUNTUN_MAX_RUNTIME_MANIFEST_BYTES,
        0
    );
    source_policy_descriptor_fd = tuntun_open_regular_file_at(
        candidate_fd,
        TUNTUN_SOURCE_POLICY_PATH,
        TUNTUN_MAX_SOURCE_POLICY_BYTES,
        0
    );
    if (
        runtime_python_fd < 0 ||
        runtime_root_fd < 0 ||
        runtime_manifest_descriptor_fd < 0 ||
        source_policy_descriptor_fd < 0
    ) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    if (
        !tuntun_fd_digest_matches(runtime_python_fd, runtime_python_digest) ||
        !tuntun_fd_digest_matches(runtime_manifest_descriptor_fd, runtime_manifest_digest) ||
        !tuntun_fd_digest_matches(source_policy_descriptor_fd, source_policy_digest)
    ) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    if (
        !tuntun_fd_string(candidate_fd, candidate_fd_arg, sizeof(candidate_fd_arg)) ||
        !tuntun_fd_string(manifest_fd, manifest_fd_arg, sizeof(manifest_fd_arg)) ||
        !tuntun_fd_string(authorization_fd, authorization_fd_arg, sizeof(authorization_fd_arg)) ||
        !tuntun_fd_string(owner_trust_fd, owner_trust_fd_arg, sizeof(owner_trust_fd_arg)) ||
        !tuntun_fd_string(owner_presence_fd, owner_presence_fd_arg, sizeof(owner_presence_fd_arg)) ||
        !tuntun_fd_string(
            enrolled_owner_credential_fd,
            enrolled_owner_credential_fd_arg,
            sizeof(enrolled_owner_credential_fd_arg)
        ) ||
        !tuntun_fd_string(native_launcher_fd, native_launcher_fd_arg, sizeof(native_launcher_fd_arg)) ||
        !tuntun_fd_string(runtime_root_fd, runtime_root_fd_arg, sizeof(runtime_root_fd_arg)) ||
        !tuntun_fd_string(
            runtime_manifest_descriptor_fd,
            runtime_manifest_descriptor_fd_arg,
            sizeof(runtime_manifest_descriptor_fd_arg)
        ) ||
        !tuntun_fd_string(
            source_policy_descriptor_fd,
            source_policy_descriptor_fd_arg,
            sizeof(source_policy_descriptor_fd_arg)
        ) ||
        !tuntun_fd_string(runtime_python_fd, runtime_python_fd_arg, sizeof(runtime_python_fd_arg))
    ) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    if (
        !tuntun_path_matches_fd(runtime_python_fd, runtime_python_path) ||
        !tuntun_path_matches_fd(runtime_manifest_descriptor_fd, runtime_manifest_path)
    ) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    if (TUNTUN_TEST_ALLOW_UNPRIVILEGED_MATERIALIZATION) {
        external_credential_fd = open("/dev/null", O_RDWR | O_CLOEXEC);
        if (external_credential_fd >= 0 && tuntun_clear_cloexec(external_credential_fd) == -1) {
            close(external_credential_fd);
            external_credential_fd = -1;
        }
    } else {
        external_credential_fd = tuntun_open_ctap2_hid_transport(&external_credential_proxy_pid);
    }
    if (external_credential_fd < 0) {
        fputs("trusted bootstrap unavailable\n", stderr);
        return 70;
    }
    if (!tuntun_fd_string(
            external_credential_fd,
            external_credential_fd_arg,
            sizeof(external_credential_fd_arg)
        )) {
        fputs("trusted bootstrap unavailable\n", stderr);
        tuntun_close_external_credential_transport(
            external_credential_fd,
            external_credential_proxy_pid
        );
        return 70;
    }
    written = snprintf(
        external_credential_proxy_pid_arg,
        sizeof(external_credential_proxy_pid_arg),
        "%ld",
        (long)external_credential_proxy_pid
    );
    if (written <= 0 || written >= (int)sizeof(external_credential_proxy_pid_arg)) {
        fputs("trusted bootstrap unavailable\n", stderr);
        tuntun_close_external_credential_transport(
            external_credential_fd,
            external_credential_proxy_pid
        );
        return 70;
    }

    python_argv[index++] = runtime_python_path;
    python_argv[index++] = "-I";
    python_argv[index++] = "-S";
    python_argv[index++] = "-m";
    python_argv[index++] = "tuntun_core.deploy.native_bootstrap_cli";
    python_argv[index++] = "--native-bootstrap-context-fd";
    python_argv[index++] = external_credential_fd_arg;
    python_argv[index++] = "--native-bootstrap-ctap2-proxy-pid";
    python_argv[index++] = external_credential_proxy_pid_arg;
    python_argv[index++] = "--native-launcher";
    python_argv[index++] = native_launcher_path;
    python_argv[index++] = "--native-launcher-fd";
    python_argv[index++] = native_launcher_fd_arg;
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
    python_argv[index++] = "--enrolled-owner-credential-fd";
    python_argv[index++] = enrolled_owner_credential_fd_arg;
    python_argv[index++] = "--runtime-root";
    python_argv[index++] = runtime_root_path;
    python_argv[index++] = "--runtime-root-fd";
    python_argv[index++] = runtime_root_fd_arg;
    python_argv[index++] = "--runtime-manifest";
    python_argv[index++] = runtime_manifest_path;
    python_argv[index++] = "--runtime-manifest-fd";
    python_argv[index++] = runtime_manifest_descriptor_fd_arg;
    python_argv[index++] = "--source-policy-fd";
    python_argv[index++] = source_policy_descriptor_fd_arg;
    python_argv[index++] = "--runtime-python-fd";
    python_argv[index++] = runtime_python_fd_arg;
    python_argv[index] = NULL;

    return tuntun_spawn_descriptor_verified_python(
        runtime_python_fd,
        runtime_python_path,
        runtime_python_cdhash,
        python_argv,
        closed_env
    );
}
