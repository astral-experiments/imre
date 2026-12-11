//! Module precedence and built-in names shared by the native compiler and runtime.

/// Loopback addresses defined by the public socket module.
pub const SOCKET_LOOPBACK_HOSTS: &[(&str, &str)] =
    &[("_LOCALHOST", "127.0.0.1"), ("_LOCALHOST_V6", "::1")];

/// Functions recognized in the builtins namespace.
pub const BUILTIN_FUNCTIONS: &[&str] = &[
    "len",
    "hash",
    "reversed",
    "dir",
    "sorted",
    "min",
    "max",
    "ord",
    "chr",
    "bin",
    "hex",
    "oct",
    "divmod",
    "round",
    "callable",
    "id",
    "abs",
    "all",
    "any",
    "isinstance",
    "issubclass",
    "getattr",
    "globals",
    "locals",
    "vars",
    "setattr",
    "delattr",
    "hasattr",
    "open",
    "input",
    "print",
    "pow",
    "sum",
    "__import__",
    "repr",
    "ascii",
    "format",
    "compile",
    "exec",
    "eval",
    "iter",
    "next",
    "anext",
];

/// Class objects recognized in the builtins namespace.
pub const BUILTIN_TYPES: &[&str] = &[
    "bool",
    "bytearray",
    "bytes",
    "complex",
    "dict",
    "enumerate",
    "filter",
    "float",
    "frozenset",
    "int",
    "list",
    "map",
    "memoryview",
    "object",
    "property",
    "classmethod",
    "staticmethod",
    "range",
    "set",
    "slice",
    "str",
    "tuple",
    "type",
    "super",
    "zip",
];

/// Fixed, non-shadowable native modules exposed in sys.builtin_module_names.
/// Source modules and declarations with no native operations are excluded.
pub const BUILTIN_MODULES: &[&str] = &[
    "_collections",
    "_contextvars",
    "_locale",
    "builtins",
    "errno",
    "itertools",
    "math",
    #[cfg(unix)]
    "posix",
    "sys",
    "time",
];

/// These frozen registrations can yield to sys.path when frozen modules are disabled.
pub fn is_optional_frozen(name: &str) -> bool {
    matches!(name, "__hello__" | "runpy")
        || (name == "stat" && cfg!(any(target_os = "linux", target_os = "macos")))
}

/// Bootstrap modules remain frozen irrespective of the optional frozen-module setting.
pub fn is_frozen(name: &str, optional: impl FnOnce() -> bool) -> bool {
    matches!(name, "_frozen_importlib" | "_frozen_importlib_external")
        || (cfg!(unix) && name == "zipimport")
        || (is_optional_frozen(name) && optional())
}

/// Native packages have a package path and are resolved outside the built-in finder.
pub fn is_native_package(name: &str) -> bool {
    matches!(
        name,
        "collections" | "email" | "importlib" | "json" | "re" | "urllib"
    )
}

/// Native providers that are searched after the application path.
pub fn is_native_fallback(name: &str) -> bool {
    matches!(name, "inspect" | "typing")
        || cfg!(any(target_os = "linux", target_os = "macos")) && name == "termios"
}
