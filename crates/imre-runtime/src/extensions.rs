//! Native modules rebuilt against Imre's Python.h. C retains opaque handles;
//! shared lists keep the same Imre allocation and checked calls may reenter.

mod api;
mod handles;
#[cfg(test)]
mod tests;

use crate::objects::exceptions::{imre_error_pending, imre_error_set, imre_error_take};
use crate::objects::imre_object_release;
use crate::{Error, Kind};
use handles::{Boxed, CallArg, Owned, argument_tuple, clear_argument_caches, release_arguments};
use smallvec::SmallVec;
use std::cell::{Cell, RefCell};
use std::collections::HashMap;
use std::ffi::{CStr, c_char, c_int, c_void};
use std::rc::Rc;

#[repr(transparent)]
#[derive(Clone, Copy, PartialEq, Eq)]
struct Py(*mut c_void);

impl Py {
    const NULL: Self = Self(std::ptr::null_mut());
}

type Init = unsafe extern "C" fn() -> Py;
type Method = unsafe extern "C" fn(Py, Py) -> Py;
type FastMethod = unsafe extern "C" fn(Py, *const Py, isize) -> Py;

#[derive(Clone, Copy)]
enum Convention {
    VarArgs(Method),
    FastCall(FastMethod),
}

/// One static descriptor per linked extension function, emitted with the stub.
#[repr(C)]
struct Export {
    init: Init,
    name: *const c_char,
    kinds: *const u8,
    argc: u32,
    returns: u32,
}

#[derive(Clone)]
struct Binding {
    module: Rc<Owned>,
    method: Convention,
}

/// Matches the declarations in the installed Python.h.
#[repr(C)]
struct MethodDef {
    name: *const c_char,
    function: Option<Method>,
    flags: c_int,
    doc: *const c_char,
}

#[repr(C)]
struct ModuleDef {
    base: c_int,
    name: *const c_char,
    doc: *const c_char,
    size: isize,
    methods: *const MethodDef,
    slots: *const c_void,
    traverse: *const c_void,
    clear: *const c_void,
    free: Option<unsafe extern "C" fn(*mut c_void)>,
}

#[cold]
fn extensions_error<T>(kind: Kind, message: impl Into<crate::Str>, sentinel: T) -> T {
    Error::new(kind, message).returning(sentinel)
}

#[derive(Default, Clone, Copy, PartialEq, Eq)]
enum Phase {
    #[default]
    Unscoped,
    Entered,
    Finalizing,
}

#[derive(Default)]
struct Registry {
    // None marks an initializer on the stack. No borrow may cross a C call.
    modules: RefCell<HashMap<usize, Option<Rc<Owned>>>>,
    bindings: RefCell<Vec<Published>>,
    phase: Cell<Phase>,
}

struct Published {
    cell: *mut *const Binding,
    _owner: Rc<Binding>,
}

thread_local! {
    static CURRENT: RefCell<Option<Rc<Registry>>> = const { RefCell::new(None) };
}

/// A checked entry borrows the enclosing interpreter when called reentrantly.
/// The entry that receives true must clear before returning. Generated TLS
/// cells remain live on this thread throughout that scope.
#[unsafe(no_mangle)]
extern "C" fn imre_extension_enter() -> bool {
    CURRENT.with_borrow_mut(|slot| {
        if slot.is_some() {
            return false;
        }
        let registry = Rc::<Registry>::default();
        registry.phase.set(Phase::Entered);
        *slot = Some(registry);
        true
    })
}

/// Pairs a transferred C result with the existing Imre exception channel.
unsafe fn checked_result(value: Py) -> Option<Owned> {
    let pending = imre_error_pending() != 0;
    if value == Py::NULL {
        if !pending {
            extensions_error(
                Kind::SystemError,
                "extension returned NULL without an exception",
                (),
            );
        }
        return None;
    }
    // SAFETY: non-null extension returns transfer one owned reference.
    let result = unsafe { Owned::take(value) };
    if pending {
        Error::new(
            Kind::SystemError,
            "extension returned a value with an exception set",
        )
        .with_pending_cause()
        .returning(None)
    } else {
        Some(result)
    }
}

fn registry() -> Rc<Registry> {
    CURRENT.with_borrow_mut(|slot| slot.get_or_insert_with(Rc::default).clone())
}

unsafe fn module(registry: &Registry, init: Init) -> Option<Rc<Owned>> {
    if registry.phase.get() == Phase::Finalizing {
        return extensions_error(
            Kind::RuntimeError,
            "extension modules are shutting down",
            None,
        );
    }
    let key = init as usize;
    let cached = {
        let mut modules = registry.modules.borrow_mut();
        if let Some(state) = modules.get(&key) {
            Some(state.clone())
        } else {
            modules.insert(key, None);
            None
        }
    };
    if let Some(cached) = cached {
        return cached.or_else(|| {
            extensions_error(
                Kind::RuntimeError,
                "recursive extension initialization",
                None,
            )
        });
    }
    // SAFETY: the linker supplied this extension's PyInit symbol; no runtime
    // storage or module-cache borrow spans the call.
    let loaded = unsafe { checked_result(init()) }.and_then(|result| {
        // SAFETY: this owned result stays rooted during inspection.
        if matches!(unsafe { result.as_py().boxed() }, Some(Boxed::Module(_))) {
            Some(Rc::new(result))
        } else {
            extensions_error(
                Kind::SystemError,
                "extension initializer did not return a module",
                None,
            )
        }
    });
    if registry.phase.get() != Phase::Finalizing {
        let mut modules = registry.modules.borrow_mut();
        if let Some(module) = &loaded {
            modules.insert(key, Some(module.clone()));
        } else {
            modules.remove(&key);
        }
    }
    loaded
}

#[unsafe(no_mangle)]
unsafe extern "C" fn imre_extension_import(init: Init) {
    // SAFETY: generated imports pass a live extension initializer function.
    unsafe { module(&registry(), init) };
}

/// Free hooks may call Python.h. Preserve the pending program exception and
/// release module state before the compiler tears down globals and literals.
#[unsafe(no_mangle)]
extern "C" fn imre_extension_clear() {
    let Some(registry) = CURRENT.with_borrow(Clone::clone) else {
        return;
    };
    if registry.phase.replace(Phase::Finalizing) == Phase::Finalizing {
        return;
    }
    let bindings = registry.bindings.take();
    for binding in &bindings {
        // SAFETY: only the entered scope publishes cells. Clear them all
        // before releasing any owner, since a free hook may call any method.
        unsafe { binding.cell.write(std::ptr::null()) };
    }
    drop(bindings);
    let modules = registry.modules.take();
    drop(modules);
    clear_argument_caches();
    CURRENT.with_borrow_mut(Option::take);
}

unsafe fn free_module(free: unsafe extern "C" fn(*mut c_void), module: *mut c_void) {
    let pending = imre_error_take();
    // SAFETY: final owning reference; this module registered this hook.
    unsafe { free(module) };
    // SAFETY: take transfers one reference or null. Set acquires, and release
    // consumes the reference that kept the original error alive across free hooks.
    unsafe {
        imre_error_set(pending);
        imre_object_release(pending);
    }
}

// imre1 headers with inline accessors require this symbol at link time.
#[unsafe(no_mangle)]
unsafe extern "C" fn imre_py_module_create_v2(def: *const ModuleDef) -> Py {
    // SAFETY: both symbols take the same static C definition.
    unsafe { imre_py_module_create(def) }
}

#[unsafe(no_mangle)]
unsafe extern "C" fn imre_py_module_create(def: *const ModuleDef) -> Py {
    // SAFETY: Python.h requires a static PyModuleDef.
    let Some(definition) = (unsafe { def.as_ref() }) else {
        return extensions_error(Kind::SystemError, "missing PyModuleDef", Py::NULL);
    };
    if definition.size > 0
        || !definition.slots.is_null()
        || !definition.traverse.is_null()
        || !definition.clear.is_null()
    {
        return extensions_error(
            Kind::SystemError,
            "unsupported PyModuleDef slots or per-module state",
            Py::NULL,
        );
    }
    Owned::new(Boxed::Module(def)).into_py()
}

/// Looks up a C method in a module's sentinel-terminated table.
unsafe fn find_method(module: &Owned, name: &CStr) -> Option<Convention> {
    const METH_VARARGS: c_int = 1;
    const METH_FASTCALL: c_int = 0x80;
    // SAFETY: the module cache accepts only module objects with a live definition.
    let Some(Boxed::Module(def)) = (unsafe { module.as_py().boxed() }) else {
        unreachable!()
    };
    // SAFETY: nonempty method tables terminate with a null name, per Python.h.
    let mut entry = unsafe { (**def).methods };
    while let Some(method) = unsafe {
        // SAFETY: C promises the table entries and their names remain live.
        entry.as_ref()
    } {
        if method.name.is_null() {
            break;
        }
        // SAFETY: names in a valid PyMethodDef are NUL-terminated.
        if unsafe { CStr::from_ptr(method.name) } == name {
            return match (method.function, method.flags) {
                (Some(method), METH_VARARGS) => Some(Convention::VarArgs(method)),
                (Some(method), METH_FASTCALL) => {
                    // SAFETY: as in CPython, a FASTCALL entry casts the vector-taking
                    // function to PyCFunction for storage. Restore its original type.
                    Some(Convention::FastCall(unsafe {
                        std::mem::transmute::<Method, FastMethod>(method)
                    }))
                }
                _ => extensions_error(
                    Kind::SystemError,
                    format!(
                        "extension method '{}' (flags {:#x}) must be non-null and use METH_VARARGS or METH_FASTCALL",
                        name.to_string_lossy(),
                        method.flags
                    ),
                    None,
                ),
            };
        }
        // SAFETY: the current name was non-null and the array has a sentinel.
        entry = unsafe { entry.add(1) };
    }
    extensions_error(
        Kind::AttributeError,
        format!("extension has no method '{}'", name.to_string_lossy()),
        None,
    )
}

#[cold]
unsafe fn bind(export: &Export, cell: *mut *const Binding) -> Option<Binding> {
    let registry = registry();
    // SAFETY: compiler emits a linked initializer and a static NUL-terminated name.
    let module = unsafe { module(&registry, export.init) }?;
    // SAFETY: module owns the static method table. Its flags specify the C ABI.
    let method = unsafe { find_method(&module, CStr::from_ptr(export.name)) }?;
    let binding = Binding { module, method };
    // PyInit may have cleared this registry and bound the method in a new
    // one. An unscoped caller provides no cleanup point for its TLS cells.
    if registry.phase.get() == Phase::Entered {
        let owner = Rc::new(binding.clone());
        let address = Rc::as_ptr(&owner);
        registry.bindings.borrow_mut().push(Published {
            cell,
            _owner: owner,
        });
        // SAFETY: the caller supplied this export's writable TLS cell.
        unsafe { cell.write(address) };
    }
    Some(binding)
}

/// The compiler pairs each export with its own initially null, image-local
/// TLS cell. Only this runtime may populate it. It outlives the entered scope.
#[inline]
unsafe fn acquire_binding(export: &Export, cell: *mut *const Binding) -> Option<Binding> {
    // SAFETY: every populated cell borrows from Published. Clone roots the
    // module without callbacks before any call that could clear the registry.
    match unsafe { cell.read().as_ref() } {
        Some(binding) => Some(binding.clone()),
        // SAFETY: the export and cell satisfy this function's contract.
        None => unsafe { bind(export, cell) },
    }
}

/// Borrows exact native arguments and transfers an owned native result.
/// Export is static. Its tags describe the live words rooted by the caller.
/// The pairwise distinct word slots are scratch space for the argument vector.
#[unsafe(no_mangle)]
unsafe extern "C" fn imre_extension_invoke(
    export: &Export,
    cell: *mut *const Binding,
    words: *mut usize,
) -> usize {
    // SAFETY: the compiler supplied a matching descriptor and TLS cell.
    let Some(binding) = (unsafe { acquire_binding(export, cell) }) else {
        return 0;
    };
    let argc = export.argc as usize;
    let module = binding.module.as_py();
    let result = match binding.method {
        Convention::VarArgs(f) => {
            // SAFETY: the export describes all argc rooted native words.
            let Some(args) = (unsafe { argument_tuple(export.kinds, words, argc) }) else {
                return 0;
            };
            let tuple = Py(Rc::as_ptr(&args).cast_mut().cast());
            // SAFETY: method accepts borrowed module and tuple and transfers its result.
            let result = unsafe { f(module, tuple) };
            release_arguments(args);
            result
        }
        Convention::FastCall(f) => {
            let mut temps = SmallVec::<[Owned; 2]>::new();
            for index in 0..argc {
                // SAFETY: both arrays have argc entries and exactly matching types.
                let Some(value) =
                    (unsafe { CallArg::from_native(*export.kinds.add(index), *words.add(index)) })
                else {
                    return 0;
                };
                let py = match value {
                    CallArg::Borrowed(py) => py,
                    CallArg::Temporary(owner) => {
                        let py = owner.as_py();
                        temps.push(owner);
                        py
                    }
                };
                // SAFETY: the local word slot has pointer size and alignment.
                unsafe { words.add(index).cast::<Py>().write(py) };
            }
            // SAFETY: all slots now contain handles rooted by caller or temps.
            unsafe { f(module, words.cast(), argc as isize) }
        }
    };
    drop(binding);
    // SAFETY: both method conventions transfer one reference or return NULL.
    unsafe { checked_result(result) }
        .and_then(|value| value.into_native(export.returns))
        .unwrap_or(0)
}
