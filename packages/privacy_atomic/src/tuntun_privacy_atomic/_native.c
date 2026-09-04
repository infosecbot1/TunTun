#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdatomic.h>
#include <stdint.h>
#include <time.h>

#define CLOSED UINT64_C(1)
#define EXHAUSTED UINT64_C(2)
#define GENERATION_MAX ((UINT64_C(1) << 62) - 1)

typedef struct {
    PyObject_HEAD
    _Atomic uint64_t word;
    int initialized;
    int fail_next_monotonic_capture;
    int fail_next_return;
} NativeAuthorityWord;

static PyObject *PrivacyNativeClosePostCasError = NULL;
static PyObject *PostCasTickException = NULL;
static PyObject *PostCasReturnException = NULL;
static PyObject *PostCasTickArgs = NULL;
static PyObject *PostCasReturnArgs = NULL;

static int Word_require_initialized(NativeAuthorityWord *self) {
    if (!self->initialized) {
        PyErr_SetString(PyExc_RuntimeError, "privacy word uninitialized");
        return -1;
    }
    return 0;
}

static int Word_parse_generation(PyObject *value, uint64_t *generation) {
    if (!PyLong_Check(value) || PyBool_Check(value)) {
        PyErr_SetString(PyExc_TypeError, "privacy generation must be an int");
        return -1;
    }
    unsigned long long parsed = PyLong_AsUnsignedLongLong(value);
    if (parsed == (unsigned long long)-1 && PyErr_Occurred()) {
        PyErr_Clear();
        PyErr_SetString(PyExc_ValueError, "privacy generation out of range");
        return -1;
    }
    if (parsed == 0 || parsed >= GENERATION_MAX) {
        PyErr_SetString(PyExc_ValueError, "privacy generation out of range");
        return -1;
    }
    *generation = (uint64_t)parsed;
    return 0;
}

static void Word_scrub_post_cas_exception(PyObject *exception, PyObject *args) {
    if (PyException_SetTraceback(exception, Py_None) < 0) {
        PyErr_Clear();
    }
    PyException_SetContext(exception, NULL);
    PyException_SetCause(exception, NULL);
    PyException_SetArgs(exception, args);
}

static PyObject *Word_post_cas_failure(PyObject *exception, PyObject *args) {
    Word_scrub_post_cas_exception(exception, args);
    PyErr_SetRaisedException(Py_NewRef(exception));
    return NULL;
}

static int Word_init(NativeAuthorityWord *self, PyObject *args, PyObject *kwargs) {
    PyObject *generation_arg = NULL;
    uint64_t generation = 0;
    static char *names[] = {"initial_generation", NULL};
    if (self->initialized) {
        PyErr_SetString(PyExc_RuntimeError, "privacy word already initialized");
        return -1;
    }
    if (!PyArg_ParseTupleAndKeywords(args, kwargs, "O", names, &generation_arg)) return -1;
    if (Word_parse_generation(generation_arg, &generation) < 0) return -1;
    atomic_init(&self->word, (generation << 2) | CLOSED);
    self->initialized = 1;
    self->fail_next_monotonic_capture = 0;
    self->fail_next_return = 0;
    return 0;
}

static PyObject *Word_is_lock_free(NativeAuthorityWord *self, PyObject *unused) {
    if (Word_require_initialized(self) < 0) return NULL;
    if (atomic_is_lock_free(&self->word)) Py_RETURN_TRUE;
    Py_RETURN_FALSE;
}

static PyObject *Word_load(NativeAuthorityWord *self, PyObject *unused) {
    if (Word_require_initialized(self) < 0) return NULL;
    uint64_t value = atomic_load_explicit(&self->word, memory_order_acquire);
    return PyLong_FromUnsignedLongLong(value);
}

static uint64_t Word_close_raw(NativeAuthorityWord *self) {
    uint64_t observed = atomic_load_explicit(&self->word, memory_order_acquire);
    uint64_t desired;
    for (;;) {
        uint64_t generation = observed >> 2;
        if (observed & EXHAUSTED) {
            desired = observed | CLOSED;
        } else {
            generation += 1;
            desired = (generation << 2) | CLOSED;
            if (generation == GENERATION_MAX) desired |= EXHAUSTED;
        }
        if (atomic_compare_exchange_weak_explicit(
                &self->word, &observed, desired,
                memory_order_acq_rel, memory_order_acquire)) {
            break;
        }
    }
    return desired;
}

static PyObject *Word_close_with_monotonic_ns(NativeAuthorityWord *self, PyObject *unused) {
    if (Word_require_initialized(self) < 0) return NULL;
    uint64_t closed_word = Word_close_raw(self);
    struct timespec completed;
    if (clock_gettime(CLOCK_MONOTONIC, &completed) != 0) {
        return Word_post_cas_failure(PostCasTickException, PostCasTickArgs);
    }
    if (self->fail_next_monotonic_capture) {
        self->fail_next_monotonic_capture = 0;
        return Word_post_cas_failure(PostCasTickException, PostCasTickArgs);
    }
    uint64_t monotonic_ns =
        ((uint64_t)completed.tv_sec * UINT64_C(1000000000)) + (uint64_t)completed.tv_nsec;
    if (self->fail_next_return) {
        self->fail_next_return = 0;
        return Word_post_cas_failure(PostCasReturnException, PostCasReturnArgs);
    }
    PyObject *result = Py_BuildValue(
        "(KK)",
        (unsigned long long)closed_word,
        (unsigned long long)monotonic_ns
    );
    if (result == NULL) {
        PyErr_Clear();
        return Word_post_cas_failure(PostCasReturnException, PostCasReturnArgs);
    }
    return result;
}

static PyObject *Word_fail_next_tick_for_test(NativeAuthorityWord *self, PyObject *unused) {
    if (Word_require_initialized(self) < 0) return NULL;
    self->fail_next_monotonic_capture = 1;
    Py_RETURN_NONE;
}

static PyObject *Word_fail_next_return_for_test(NativeAuthorityWord *self, PyObject *unused) {
    if (Word_require_initialized(self) < 0) return NULL;
    self->fail_next_return = 1;
    Py_RETURN_NONE;
}

static PyObject *Word_reopen(NativeAuthorityWord *self, PyObject *argument) {
    if (Word_require_initialized(self) < 0) return NULL;
    unsigned long long supplied = PyLong_AsUnsignedLongLong(argument);
    if (PyErr_Occurred()) return NULL;
    uint64_t expected = (uint64_t)supplied;
    if (!(expected & CLOSED) || (expected & EXHAUSTED)) Py_RETURN_FALSE;
    uint64_t desired = expected & ~CLOSED;
    if (atomic_compare_exchange_strong_explicit(
            &self->word, &expected, desired,
            memory_order_acq_rel, memory_order_acquire)) {
        Py_RETURN_TRUE;
    }
    Py_RETURN_FALSE;
}

static PyMethodDef Word_methods[] = {
    {"atomic_is_lock_free", (PyCFunction)Word_is_lock_free, METH_NOARGS, NULL},
    {"load", (PyCFunction)Word_load, METH_NOARGS, NULL},
    {"close_with_monotonic_ns", (PyCFunction)Word_close_with_monotonic_ns, METH_NOARGS, NULL},
    {
        "fail_next_monotonic_capture_for_test",
        (PyCFunction)Word_fail_next_tick_for_test,
        METH_NOARGS,
        NULL,
    },
    {"fail_next_return_for_test", (PyCFunction)Word_fail_next_return_for_test, METH_NOARGS, NULL},
    {"reopen", (PyCFunction)Word_reopen, METH_O, NULL},
    {NULL, NULL, 0, NULL},
};

static PyTypeObject WordType = {
    PyVarObject_HEAD_INIT(NULL, 0)
    .tp_name = "tuntun_privacy_atomic._native.NativeAuthorityWord",
    .tp_basicsize = sizeof(NativeAuthorityWord),
    .tp_flags = Py_TPFLAGS_DEFAULT,
    .tp_new = PyType_GenericNew,
    .tp_init = (initproc)Word_init,
    .tp_methods = Word_methods,
};

static PyModuleDef module = {
    PyModuleDef_HEAD_INIT,
    "_native",
    NULL,
    -1,
    NULL,
};

PyMODINIT_FUNC PyInit__native(void) {
    if (PyType_Ready(&WordType) < 0) return NULL;
    PyObject *value = PyModule_Create(&module);
    if (value == NULL) return NULL;
    PrivacyNativeClosePostCasError = PyErr_NewException(
        "tuntun_privacy_atomic._native.PrivacyNativeClosePostCasError",
        PyExc_OSError,
        NULL
    );
    if (PrivacyNativeClosePostCasError == NULL) {
        Py_DECREF(value);
        return NULL;
    }
    PostCasTickException = PyObject_CallFunction(
        PrivacyNativeClosePostCasError,
        "s",
        "privacy_close_tick_unavailable"
    );
    if (PostCasTickException == NULL) {
        Py_DECREF(PrivacyNativeClosePostCasError);
        Py_DECREF(value);
        return NULL;
    }
    PostCasTickArgs = PyException_GetArgs(PostCasTickException);
    if (PostCasTickArgs == NULL) {
        Py_DECREF(PostCasTickException);
        Py_DECREF(PrivacyNativeClosePostCasError);
        Py_DECREF(value);
        return NULL;
    }
    PostCasReturnException = PyObject_CallFunction(
        PrivacyNativeClosePostCasError,
        "s",
        "privacy_close_return_unavailable"
    );
    if (PostCasReturnException == NULL) {
        Py_DECREF(PostCasTickArgs);
        Py_DECREF(PostCasTickException);
        Py_DECREF(PrivacyNativeClosePostCasError);
        Py_DECREF(value);
        return NULL;
    }
    PostCasReturnArgs = PyException_GetArgs(PostCasReturnException);
    if (PostCasReturnArgs == NULL) {
        Py_DECREF(PostCasReturnException);
        Py_DECREF(PostCasTickArgs);
        Py_DECREF(PostCasTickException);
        Py_DECREF(PrivacyNativeClosePostCasError);
        Py_DECREF(value);
        return NULL;
    }
    Py_INCREF(PrivacyNativeClosePostCasError);
    if (
        PyModule_AddObject(
            value,
            "PrivacyNativeClosePostCasError",
            PrivacyNativeClosePostCasError
        ) < 0
    ) {
        Py_DECREF(PrivacyNativeClosePostCasError);
        Py_DECREF(PostCasReturnArgs);
        Py_DECREF(PostCasReturnException);
        Py_DECREF(PostCasTickArgs);
        Py_DECREF(PostCasTickException);
        Py_DECREF(value);
        return NULL;
    }
    Py_INCREF(&WordType);
    if (PyModule_AddObject(value, "NativeAuthorityWord", (PyObject *)&WordType) < 0) {
        Py_DECREF(&WordType);
        Py_DECREF(value);
        return NULL;
    }
    return value;
}
